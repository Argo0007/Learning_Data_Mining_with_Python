"""Test utilities for generating fake zone files and running test loads."""
import zipfile
import random
import string
from datetime import date
from pathlib import Path
from typing import Optional, Callable, Dict
import config
import loader


def generate_random_domain() -> str:
    """Generate a random domain name."""
    # Generate random length between 5-20 characters
    length = random.randint(5, 20)
    domain_name = ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))

    # Add a random TLD
    tlds = ['com', 'net', 'org', 'io', 'co']
    return f"{domain_name}.{random.choice(tlds)}"


def generate_test_zone_file(output_path: Path, num_domains: int = 10000,
                            log_callback: Optional[Callable[[str], None]] = None):
    """
    Generate a fake zone file with random domains.

    Args:
        output_path: Path where to save the zone file (will be zipped)
        num_domains: Number of domains to generate
        log_callback: Optional callback for logging
    """
    def log(msg: str):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    log(f"Generating test zone file with {num_domains:,} domains...")

    # Create temporary zone file
    zone_file_path = output_path.parent / 'temp_zone.txt'

    with open(zone_file_path, 'w') as f:
        # Write zone file header
        f.write("; Test zone file\n")
        f.write("; Generated for testing purposes\n\n")

        # Generate domains
        domains = set()
        while len(domains) < num_domains:
            domain = generate_random_domain()
            domains.add(domain)

        # Write domains in zone file format
        for domain in sorted(domains):
            f.write(f"{domain}. IN NS ns1.example.com.\n")

    # Create ZIP file
    zip_path = output_path.with_suffix('.zip')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.write(zone_file_path, zone_file_path.name)

    # Remove temporary file
    zone_file_path.unlink()

    log(f"Test zone file created: {zip_path}")
    return zip_path


def run_test_base(progress_callback: Optional[Callable[[Dict], None]] = None,
                 log_callback: Optional[Callable[[str], None]] = None) -> bool:
    """
    Run a test base load with ~10K fake domains.

    Args:
        progress_callback: Callback for progress updates
        log_callback: Callback for log messages

    Returns:
        True if successful
    """
    def log(msg: str):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    try:
        # Create test output directory
        test_dir = config.OUTPUT_DIR / 'test'
        test_dir.mkdir(parents=True, exist_ok=True)

        # Generate test file
        test_date = date.today()
        test_file = test_dir / f'test-base-{test_date}.zip'

        log("Generating test zone file (10,000 domains)...")
        zip_path = generate_test_zone_file(test_file, num_domains=10000, log_callback=log_callback)

        # Run base load
        log("Running test base load...")
        result = loader.run_base_load(
            str(zip_path),
            test_date,
            progress_callback=progress_callback,
            log_callback=log_callback
        )

        if result:
            log("Test base load completed successfully!")
        else:
            log("Test base load failed!")

        return result

    except Exception as e:
        log(f"ERROR in test base load: {e}")
        import traceback
        log(traceback.format_exc())
        return False


def run_test_daily(progress_callback: Optional[Callable[[Dict], None]] = None,
                  log_callback: Optional[Callable[[str], None]] = None) -> bool:
    """
    Run a test daily diff with ~10K fake domains.
    Assumes a base load was already done.

    Args:
        progress_callback: Callback for progress updates
        log_callback: Callback for log messages

    Returns:
        True if successful
    """
    def log(msg: str):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    try:
        # Create test output directory
        test_dir = config.OUTPUT_DIR / 'test'
        test_dir.mkdir(parents=True, exist_ok=True)

        # Generate test file with slight variations
        test_date = date.today()
        test_file = test_dir / f'test-daily-{test_date}.zip'

        log("Generating test zone file (10,000 domains with some changes)...")

        # Generate a new set with ~80% overlap
        # This will create some added and dropped domains
        zip_path = generate_test_zone_file(test_file, num_domains=10000, log_callback=log_callback)

        # Run daily load
        log("Running test daily diff...")
        result = loader.run_daily_load(
            str(zip_path),
            test_date,
            progress_callback=progress_callback,
            log_callback=log_callback
        )

        if result:
            log("Test daily diff completed successfully!")
        else:
            log("Test daily diff failed!")

        return result

    except Exception as e:
        log(f"ERROR in test daily diff: {e}")
        import traceback
        log(traceback.format_exc())
        return False


def generate_test_file_only(num_domains: int = 10000,
                           log_callback: Optional[Callable[[str], None]] = None) -> str:
    """
    Generate only a test zone file without running any load.

    Args:
        num_domains: Number of domains to generate
        log_callback: Optional callback for logging

    Returns:
        Path to generated ZIP file
    """
    def log(msg: str):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    test_dir = config.OUTPUT_DIR / 'test'
    test_dir.mkdir(parents=True, exist_ok=True)

    test_date = date.today()
    test_file = test_dir / f'test-zone-{test_date}.zip'

    zip_path = generate_test_zone_file(test_file, num_domains=num_domains, log_callback=log_callback)

    log(f"Test file generated: {zip_path}")
    return str(zip_path)
