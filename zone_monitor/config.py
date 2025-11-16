"""Configuration management for zone monitor application."""
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / '.env')

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': int(os.getenv('DB_PORT', 5432)),
    'database': os.getenv('DB_NAME', 'zone_monitor'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', ''),
}

# Directory configuration
INPUT_DIR = Path(os.getenv('INPUT_DIR', BASE_DIR / 'input'))
OUTPUT_DIR = Path(os.getenv('OUTPUT_DIR', BASE_DIR / 'output'))
LOGS_DIR = Path(os.getenv('LOGS_DIR', BASE_DIR / 'logs'))

# Ensure directories exist
INPUT_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Processing settings
BATCH_SIZE = int(os.getenv('BATCH_SIZE', 10000))

# Logging files
OPERATIONS_LOG = LOGS_DIR / 'operations.log'
RESOURCE_HISTORY_CSV = LOGS_DIR / 'resource_history.csv'
