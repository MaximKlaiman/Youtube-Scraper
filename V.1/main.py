import snowflake.connector
from helpers import *
import time
import random
from scraper import scrape_url

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import NoSuchElementException



def main():
    print("Youtube Scraper Started")

    try:
        conn = connect_to_snowflake()
        cur = conn.cursor()
        print("Connected to Snowflake")
    except Exception as e:
        logger.error(f"Could not connect to Snowflake: {e}")
        return

    try:
        urls = load_unscraped_urls(cur, config.MAX_BATCH_SIZE)

        scrape_count = 0
        driver = build_driver()

        for i, url in enumerate(urls, start=1):
            if i > 1 and i % config.RESTART_DRIVER_EVERY == 0:
                print("Restarting driver to avoid session degradation...")
                driver.quit()
                driver = build_driver()
            try:
                print("Scraping URL:", url)
                driver.get(url)
                time.sleep(2)  # Wait for page to load
                scrape_url(url, driver, cur)
            except Exception as scrape_err:
                print(f"Scrape failed for {url}: {scrape_err}")


            scrape_count += 1
            time.sleep(random.uniform(*config.SLEEP_BETWEEN_SCRAPES))

            if scrape_count % config.SLEEP_EVERY_N_SCRAPES == 0:
                cooldown = random.uniform(*config.SLEEP_COOLDOWN)
                print(f"Cooling down for {cooldown:.1f} seconds...")
                time.sleep(cooldown)

    except Exception as e:
        print(f"Critical error in main loop: {e}")





# ------------------------------------------------------------
# Entry point
# ------------------------------------------------------------

if __name__ == "__main__":
    main()
