# scraper.py

import time
import random
import json
import re
import urllib.parse
import pickle
import snowflake.connector

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


from helpers import *
import config

def scrape_url(url, driver, cur):
    title = None
    channel = None
    views = None
    verified = None
    runtime = None
    release_date = None
    all_data_scraped = False
    time.sleep(3)  # Wait for page to load

    #title---
    try:
        title = get_youtube_title(driver)
        print("Title:", title)

    except Exception as e:
        print(f"Error finding name {url}: {e}")

    #channel---
    try:
        channel = get_youtube_channel_name(driver)
        print("Channel:", channel)
    except Exception as e:
        print(f"Error finding channel {url}: {e}")

    #views---
    try:
        views = get_youtube_view_count(driver)
        print("Views:", views)
    except Exception as e:
        print(f"Error finding views {url}: {e}")

    #verified---
    try:
        #verified = driver.find_element(By.CLASS_NAME, "style-scope ytd-channel-name").is_displayed()
        
        verified = is_channel_verified(driver)
        print("Verified:", verified)
    except NoSuchElementException:
        verified = False
        print("Verified: False")
    except Exception as e:
        print(f"Error finding verified status {url}: {e}")

    #release date---
    try:
        release_date = get_youtube_publish_date(driver)
        print("Release Date:", release_date)
    except Exception as e:
        print(f"Error finding release date {url}: {e}")


    all_data_scraped = all(v is not None for v in [title, channel, views, verified, release_date])
    print("All data scraped:", all_data_scraped)

    insert_video(cur, url, title, channel, views, verified, release_date, all_data_scraped, runtime)
    









def get_youtube_title(driver, timeout=10):
    # Wait for the container with id="title"
    container = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.ID, "title"))
    )

    # Inside it, grab the yt-formatted-string
    title_el = container.find_element(By.TAG_NAME, "yt-formatted-string")

    # Prefer the attribute, fallback to inner text
    return (title_el.get_attribute("title") or title_el.text).strip()

def get_youtube_channel_name(driver, timeout=10):
    container = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.ID, "channel-name"))
    )
    el = container.find_element(By.ID, "text")
    return (el.get_attribute("title") or el.text).strip()

def get_youtube_view_count(driver, timeout=12, as_int=True):
    wait = WebDriverWait(driver, timeout)

    # 1) Anchor on the container
    container = wait.until(EC.presence_of_element_located((By.ID, "view-count")))

    # 2) First try the bold span you saw (fast & simple)
    try:
        bold = container.find_element(By.CSS_SELECTOR, "span[style-target='bold'], span.bold")
        txt = (bold.text or bold.get_attribute("textContent") or "").strip()
        if txt:
            return _parse_compact_number(txt) if as_int else txt
    except Exception:
        pass

    # 3) Fallback: use the container's visible innerText (works even when child custom elements have empty .text)
    try:
        txt = driver.execute_script("return arguments[0].innerText;", container)
        if txt:
            return _parse_compact_number(txt) if as_int else txt.strip()
    except Exception:
        pass

    # 4) Last resort: query globally (layouts vary)
    try:
        bold = driver.find_element(By.CSS_SELECTOR, "#view-count span[style-target='bold'], #info #count .view-count, #info #count span")
        txt = (bold.text or bold.get_attribute("textContent") or "").strip()
        if txt:
            return _parse_compact_number(txt) if as_int else txt
    except Exception:
        pass

    return None

def _parse_compact_number(s):
    # Accept "320K views", "1.2M", "3,456", etc. Return int or None
    if not s:
        return None
    # keep only first number token (handles "320K views")
    token = re.search(r'[\d,.]+(?:\s*[KMB])?', s, re.I)
    if not token:
        return None
    t = token.group(0).replace(',', '').strip().upper()
    mult = 1
    if t.endswith('K'):
        mult, t = 1_000, t[:-1]
    elif t.endswith('M'):
        mult, t = 1_000_000, t[:-1]
    elif t.endswith('B'):
        mult, t = 1_000_000_000, t[:-1]
    try:
        return int(float(t) * mult)
    except ValueError:
        return None

def is_channel_verified(driver):
    # Wait for DOM hydration as needed, then:
    badges = driver.find_elements(By.CSS_SELECTOR, 'ytd-badge-supported-renderer:not([hidden])')
    for b in badges:
        # class-based
        if b.find_elements(By.CSS_SELECTOR, '.badge.badge-style-type-verified, .badge.badge-style-type-verified-artist'):
            return True
        # aria-based
        if b.find_elements(By.CSS_SELECTOR, '[aria-label*="Verified"]'):
            return True
    return False

# release date---

from datetime import datetime, timedelta
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def get_youtube_publish_date(driver, timeout=12, as_date=True):
    """
    Returns an absolute publish date:
      - ISO (YYYY-MM-DD) if as_date=True
      - Raw string otherwise
    Strategy: ytInitialPlayerResponse JSON -> tooltip -> #info line.
    """
    wait = WebDriverWait(driver, timeout)

    # 0) JSON (best, stable ISO date)
    try:
        dt = driver.execute_script("""
            const w = window;
            const mf = w?.ytInitialPlayerResponse?.microformat?.playerMicroformatRenderer;
            return mf?.publishDate || mf?.uploadDate || null;
        """)
        if dt:
            return _norm_date(dt, as_date)
    except Exception:
        pass

    # 1) Tooltip (often has absolute "Aug 28, 2025")
    try:
        tip = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "tp-yt-paper-tooltip #tooltip")))
        ttxt = (tip.text or tip.get_attribute("textContent") or "").strip()
        if ttxt:
            # Pattern: "<views> • Aug 28, 2025 • ..."
            for part in (p.strip() for p in ttxt.split("•")):
                if _looks_abs_date(part) or _looks_relative(part):
                    return _norm_date(part, as_date)
    except Exception:
        pass

    # 2) UI info line (may be relative like "3 days ago")
    try:
        info = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "ytd-watch-info-text #info")))
        # Try bold tokens first (YouTube often bolds the key bits)
        bolds = info.find_elements(By.CSS_SELECTOR, "span[style-target='bold'], span.bold")
        tokens = " ".join((b.text or b.get_attribute("textContent") or "").strip() for b in bolds).strip()
        txt = tokens or (info.text or info.get_attribute("textContent") or "").strip()
        if txt:
            # Prefer absolute month form in the line; else relative
            m = re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}\b', txt)
            if m:
                return _norm_date(m.group(0), as_date)
            m = re.search(r'\b(\d+)\s+(minute|minutes|hour|hours|day|days|week|weeks)\s+ago\b', txt, re.I)
            if m:
                return _norm_date(m.group(0), as_date)
    except Exception:
        pass

    return None


# ---------- helpers ----------

def _norm_date(s: str, as_date: bool) -> str | None:
    """Normalize ISO / 'Aug 28, 2025' / '3 days ago' -> YYYY-MM-DD (or raw)."""
    if not s:
        return None
    if not as_date:
        return s.strip()

    s = s.strip()

    # ISO-like from JSON: "2025-08-28" or "2025-08-28T00:00:00Z"
    try:
        return datetime.fromisoformat(s.replace('Z', '+00:00')).date().isoformat()
    except Exception:
        pass

    # "Aug 28, 2025"
    try:
        return datetime.strptime(s, "%b %d, %Y").date().isoformat()
    except Exception:
        pass

    # Relative: "3 days ago", "2 hours ago", "1 week ago"
    m = re.fullmatch(r'(\d+)\s+(minute|minutes|hour|hours|day|days|week|weeks)\s+ago', s, re.I)
    if m:
        n = int(m.group(1)); unit = m.group(2).lower()
        now = datetime.now()
        if unit.startswith("minute"): dt = now - timedelta(minutes=n)
        elif unit.startswith("hour"):  dt = now - timedelta(hours=n)
        elif unit.startswith("day"):   dt = now - timedelta(days=n)
        else:                          dt = now - timedelta(weeks=n)
        return dt.date().isoformat()

    return None

def _looks_abs_date(s: str) -> bool:
    return bool(re.search(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}\b', s))

def _looks_relative(s: str) -> bool:
    return bool(re.search(r'\b\d+\s+(minute|minutes|hour|hours|day|days|week|weeks)\s+ago\b', s, re.I))
