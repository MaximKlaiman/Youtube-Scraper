import snowflake.connector
import config

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from webdriver_manager.chrome import ChromeDriverManager
from selenium.common.exceptions import NoSuchElementException

def load_unscraped_urls(cur, limit=500):
    """Fetch unscraped Youtube watch URLs from cleaned table."""
    cur.execute(f"""
        SELECT URL
        FROM {config.CLEANED_URL_TABLE}
        WHERE URL NOT IN (SELECT URL FROM {config.ENRICHED_TABLE})
        LIMIT {limit};
    """)
    return [row[0] for row in cur.fetchall()]

def prevent_sleep_mac():
    """Prevent Mac from sleeping using 'caffeinate'."""
    try:
        proc = subprocess.Popen(["caffeinate"])
        logger.info("Sleep prevention activated on macOS.")
        return proc
    except Exception as e:
        logger.warning(f"Failed to prevent sleep on macOS: {e}")
        return None

def prevent_sleep_windows():
    """Keep screen awake on Windows during long-running script."""
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000002)
        logger.info("Screen sleep prevention activated on Windows.")
    except Exception as e:
        logger.warning(f"Failed to prevent sleep on Windows: {e}")

def connect_to_snowflake():
    return snowflake.connector.connect(
        user=config.SNOWFLAKE_USER,
        password=config.SNOWFLAKE_PASSWORD,
        account=config.SNOWFLAKE_ACCOUNT,
        warehouse=config.SNOWFLAKE_WAREHOUSE,
        database=config.SNOWFLAKE_DATABASE,
        schema=config.SNOWFLAKE_SCHEMA,
        role=config.SNOWFLAKE_ROLE
    )

def setup_driver():
    options = Options()
    options.add_argument('--disable-blink-features=AutomationControlled')
    service = Service("/usr/local/bin/chromedriver")
    driver = webdriver.Chrome(service=service, options=options)
    return driver


def insert_video(cur, url, title, channel, views, verified, release_datem, all_data_scraped, runtime=None):
    if all_data_scraped:
        cur.execute(
            f"""
            INSERT INTO {config.ENRICHED_TABLE} (
                URL, TITLE, CHANNEL, VERIFIED, RUN_TIME, VIEWS, RELEASED, ALL_DATA_SCRAPED
            )
            SELECT %s, %s, %s, %s, %s, %s, %s, %s
            WHERE NOT EXISTS (
                SELECT 1 FROM {config.ENRICHED_TABLE} WHERE URL = %s
            );
            """,
            (
                url, title, channel, verified, runtime, views, release_datem, all_data_scraped, url
            ),
        )

def build_driver():
    opts = Options()
    opts.add_argument("--headless=new")                # headless mode
    opts.add_argument("--window-size=1920,1080") 
    opts.add_argument("--mute-audio")
    opts.add_argument("--disable-blink-features=AutomationControlled")
    opts.add_argument("--disable-infobars")
    opts.add_argument("--start-maximized")

    # Selenium Manager auto-resolves chromedriver (Selenium 4.6+)
    driver = webdriver.Chrome(options=opts)
    return driver