"""
Utility functions for Zone File Backend.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime
from config import Config


def setup_logging(log_file_prefix='zonefile'):
    """
    Configure logging to console and file.

    Args:
        log_file_prefix: Prefix for log file name

    Returns:
        Configured logger instance
    """
    Config.ensure_directories()

    # Create log file name with timestamp
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_file = Path(Config.LOGS_PATH) / f"{log_file_prefix}_{timestamp}.log"

    # Configure logging
    log_level = getattr(logging, Config.LOG_LEVEL.upper(), logging.INFO)

    # Create formatters
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_formatter = logging.Formatter(
        '%(levelname)s: %(message)s'
    )

    # Root logger configuration
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Remove existing handlers
    root_logger.handlers.clear()

    # File handler
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(log_level)
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    root_logger.info(f"Logging initialized. Log file: {log_file}")

    return root_logger


def parse_domain_from_zone_line(line):
    """
    Extract and normalize domain from a zone file line.

    Zone file format example:
        example.com.    IN  NS  ns1.example.com.
        test.com.       IN  A   192.0.2.1

    We only care about the first token (the domain name).

    Args:
        line: Line from zone file

    Returns:
        Normalized domain string (lowercase, no trailing dot) or None if invalid
    """
    line = line.strip()

    # Skip empty lines and comments
    if not line or line.startswith(';') or line.startswith('#'):
        return None

    # Extract first token
    parts = line.split()
    if not parts:
        return None

    domain = parts[0].lower()

    # Remove trailing dot
    if domain.endswith('.'):
        domain = domain[:-1]

    # Only accept .com domains
    if not domain.endswith('.com'):
        return None

    # Basic validation: must have at least one character before .com
    if len(domain) <= 4:  # ".com" is 4 characters
        return None

    return domain


def extract_domain_info(domain):
    """
    Extract metadata from a domain.

    Args:
        domain: Full domain (e.g., 'example.com')

    Returns:
        Tuple: (domain, name_only, length, prefix1, prefix2)
    """
    # Remove .com suffix to get name_only
    if domain.endswith('.com'):
        name_only = domain[:-4]
    else:
        name_only = domain

    length = len(name_only)

    # Extract prefixes
    prefix1 = name_only[0] if length >= 1 else None
    prefix2 = name_only[:2] if length >= 2 else None

    return (domain, name_only, length, prefix1, prefix2)


def format_duration(seconds):
    """
    Format duration in seconds to human-readable string.

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted string (e.g., "2h 15m 30s")
    """
    if seconds is None:
        return "N/A"

    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)

    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0:
        parts.append(f"{minutes}m")
    if secs > 0 or not parts:
        parts.append(f"{secs}s")

    return " ".join(parts)


def format_number(num):
    """
    Format number with thousands separator.

    Args:
        num: Integer number

    Returns:
        Formatted string (e.g., "1,234,567")
    """
    if num is None:
        return "N/A"
    return f"{num:,}"


def write_domain_list(file_path, domains):
    """
    Write list of domains to a text file (one per line).

    Args:
        file_path: Path to output file
        domains: List of domain strings
    """
    file_path = Path(file_path)
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, 'w', encoding='utf-8') as f:
        for domain in sorted(domains):
            f.write(f"{domain}\n")

    logging.info(f"Wrote {len(domains)} domains to {file_path}")
