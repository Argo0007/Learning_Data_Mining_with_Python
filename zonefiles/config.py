"""
Configuration management for Zone File Backend.
Loads settings from environment variables and .env file.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""

    # Database settings
    DB_HOST = os.getenv('DB_HOST', 'localhost')
    DB_PORT = int(os.getenv('DB_PORT', '5432'))
    DB_NAME = os.getenv('DB_NAME', 'zonefiles')
    DB_USER = os.getenv('DB_USER', 'postgres')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')

    # Paths
    ZONE_ZIP_PATH = os.getenv('ZONE_ZIP_PATH', r'C:\Users\Papa\Desktop\ZoneFileZips')
    OUTPUT_PATH = os.getenv('OUTPUT_PATH', './output')
    LOGS_PATH = os.getenv('LOGS_PATH', './logs')

    # Processing configuration
    BATCH_SIZE = int(os.getenv('BATCH_SIZE', '10000'))
    LOG_LEVEL = os.getenv('LOG_LEVEL', 'INFO')

    @classmethod
    def get_db_connection_string(cls):
        """Get PostgreSQL connection string."""
        return f"host={cls.DB_HOST} port={cls.DB_PORT} dbname={cls.DB_NAME} user={cls.DB_USER} password={cls.DB_PASSWORD}"

    @classmethod
    def ensure_directories(cls):
        """Ensure output and log directories exist."""
        Path(cls.OUTPUT_PATH).mkdir(parents=True, exist_ok=True)
        Path(cls.LOGS_PATH).mkdir(parents=True, exist_ok=True)
