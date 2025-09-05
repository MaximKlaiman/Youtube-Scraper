# config.py

import os
from dotenv import load_dotenv

# Load variables from .env file
load_dotenv()


# Snowflake credentials (loaded from .env)
SNOWFLAKE_USER = os.getenv("SNOWFLAKE_USER")
SNOWFLAKE_PASSWORD = os.getenv("SNOWFLAKE_PASSWORD")
SNOWFLAKE_ACCOUNT = os.getenv("SNOWFLAKE_ACCOUNT")
SNOWFLAKE_WAREHOUSE = os.getenv("SNOWFLAKE_WAREHOUSE")
SNOWFLAKE_DATABASE = os.getenv("SNOWFLAKE_DATABASE")
SNOWFLAKE_SCHEMA = os.getenv("SNOWFLAKE_SCHEMA")
SNOWFLAKE_ROLE = os.getenv("SNOWFLAKE_ROLE")
print("Loaded Snowflake user:", SNOWFLAKE_USER)
# Tables
CLEANED_URL_TABLE = "YOUTUBE_CLICKSTREAM_DEDUPED"
ENRICHED_TABLE = "YOUTUBE_URL_MAP"
#FAILURE_TABLE = "NETFLIX_URL_FAILURES"
#LOG_TABLE = "SCRAPER_LOGS"

# Batch and loop config
MAX_BATCH_SIZE = 500
RESTART_DRIVER_EVERY = 10
SLEEP_BETWEEN_SCRAPES = (7, 12)   # seconds (min, max)
SLEEP_EVERY_N_SCRAPES = 15
SLEEP_COOLDOWN = (180, 300)       # seconds (3�5 mins)

# Logging
LOG_FILE_PATH = "scraper.log"
LOG_LEVEL = "INFO"
