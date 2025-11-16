"""
Test utilities for Zone File Backend.
Generates fake zone files and runs test scenarios.
"""

import logging
import zipfile
import tempfile
import random
from pathlib import Path
from loader import load_base_snapshot
from diff import load_daily_snapshot

logger = logging.getLogger(__name__)


def generate_test_zone_file(output_path, count=10000, prefix="test"):
    """
    Generate a fake zone file with specified number of domains.

    Format mimics real zone files:
        test00001.com.    IN  NS  ns1.example.com.
        test00002.com.    IN  NS  ns2.example.com.

    Args:
        output_path: Path to output file (can be .txt or .zip)
        count: Number of domain entries to generate
        prefix: Prefix for generated domains (default "test")

    Returns:
        Path to created file
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(f"Generating test zone file with {count:,} domains...")

    # Create temp file for zone data
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt', encoding='utf-8') as tmp_file:
        tmp_path = Path(tmp_file.name)

        # Generate domains
        for i in range(1, count + 1):
            domain = f"{prefix}{i:05d}.com."
            ns = f"ns{random.randint(1, 4)}.example.com."
            tmp_file.write(f"{domain}\tIN\tNS\t{ns}\n")

            # Add some variety - occasional A records
            if i % 10 == 0:
                ip = f"192.0.2.{random.randint(1, 255)}"
                tmp_file.write(f"{domain}\tIN\tA\t{ip}\n")

        logger.info(f"Generated zone file: {tmp_path}")

    # If output should be ZIP, create ZIP
    if output_path.suffix.lower() == '.zip':
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(tmp_path, arcname=f"zone_{count}.txt")
        tmp_path.unlink()  # Delete temp file
        logger.info(f"Created ZIP file: {output_path}")
    else:
        # Move temp file to output path
        tmp_path.rename(output_path)
        logger.info(f"Created zone file: {output_path}")

    return output_path


def generate_test_zone_file_with_changes(base_domains, output_path,
                                         num_to_add=500, num_to_remove=300):
    """
    Generate a test zone file based on base domains with some additions and removals.

    Args:
        base_domains: Set or list of base domain names (without .com)
        output_path: Path to output file
        num_to_add: Number of new domains to add
        num_to_remove: Number of domains to remove from base

    Returns:
        Tuple: (output_path, added_set, removed_set)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    base_set = set(base_domains) if not isinstance(base_domains, set) else base_domains

    # Randomly remove some domains
    if num_to_remove > 0 and len(base_set) > num_to_remove:
        removed_set = set(random.sample(list(base_set), num_to_remove))
        remaining_set = base_set - removed_set
    else:
        removed_set = set()
        remaining_set = base_set

    # Add new domains
    added_set = set()
    counter = max([int(d.replace('test', '')) for d in base_set if d.startswith('test')], default=0) + 1

    for i in range(num_to_add):
        added_set.add(f"test{counter:05d}")
        counter += 1

    # Combine to create new snapshot
    new_domains = remaining_set | added_set

    logger.info(f"Generating test zone file with changes:")
    logger.info(f"  Base domains: {len(base_set):,}")
    logger.info(f"  Removed: {len(removed_set):,}")
    logger.info(f"  Added: {len(added_set):,}")
    logger.info(f"  New total: {len(new_domains):,}")

    # Create temp file for zone data
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.txt', encoding='utf-8') as tmp_file:
        tmp_path = Path(tmp_file.name)

        # Write all domains
        for domain_name in sorted(new_domains):
            domain = f"{domain_name}.com."
            ns = f"ns{random.randint(1, 4)}.example.com."
            tmp_file.write(f"{domain}\tIN\tNS\t{ns}\n")

    # If output should be ZIP, create ZIP
    if output_path.suffix.lower() == '.zip':
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(tmp_path, arcname=f"zone_day2.txt")
        tmp_path.unlink()
        logger.info(f"Created ZIP file: {output_path}")
    else:
        tmp_path.rename(output_path)
        logger.info(f"Created zone file: {output_path}")

    return output_path, added_set, removed_set


def run_test_base():
    """
    Run a test of the base load functionality.

    Creates a small test zone file and loads it as base snapshot.
    """
    logger.info("="*80)
    logger.info("RUNNING TEST: BASE LOAD")
    logger.info("="*80)

    # Generate test file
    test_dir = Path("./test_data")
    test_dir.mkdir(exist_ok=True)

    test_zip = test_dir / "test_base.zip"
    generate_test_zone_file(test_zip, count=10000, prefix="test")

    # Load base snapshot
    result = load_base_snapshot(test_zip, snapshot_date="2025-01-01")

    # Print results
    logger.info("\n" + "="*80)
    logger.info("TEST BASE LOAD RESULTS:")
    logger.info(f"  Status: {result['status']}")
    if result['status'] == 'success':
        logger.info(f"  Run ID: {result['run_id']}")
        logger.info(f"  Domains loaded: {result['domains_loaded']:,}")
        logger.info(f"  Duration: {result['duration_seconds']:.2f} seconds")
    logger.info("="*80)

    return result


def run_test_daily():
    """
    Run a test of the daily diff functionality.

    Requires that test-base has been run first.
    Creates a second test file with some changes and computes diff.
    """
    logger.info("="*80)
    logger.info("RUNNING TEST: DAILY DIFF")
    logger.info("="*80)

    test_dir = Path("./test_data")
    test_dir.mkdir(exist_ok=True)

    # Generate base domains list (test00001 through test10000)
    base_domains = [f"test{i:05d}" for i in range(1, 10001)]

    # Generate day 2 file with changes
    test_zip_day2 = test_dir / "test_daily.zip"
    _, added_expected, removed_expected = generate_test_zone_file_with_changes(
        base_domains=base_domains,
        output_path=test_zip_day2,
        num_to_add=500,
        num_to_remove=300
    )

    # Load daily snapshot
    result = load_daily_snapshot(test_zip_day2, snapshot_date="2025-01-02")

    # Print results
    logger.info("\n" + "="*80)
    logger.info("TEST DAILY DIFF RESULTS:")
    logger.info(f"  Status: {result['status']}")
    if result['status'] == 'success':
        logger.info(f"  Run ID: {result['run_id']}")
        logger.info(f"  Domains processed: {result['domains_loaded']:,}")
        logger.info(f"  Added: {result['domains_added']:,} (expected: {len(added_expected)})")
        logger.info(f"  Dropped: {result['domains_dropped']:,} (expected: {len(removed_expected)})")
        logger.info(f"  Current total: {result['current_total']:,}")
        logger.info(f"  Duration: {result['duration_seconds']:.2f} seconds")
        logger.info(f"  Output files:")
        logger.info(f"    - {result['added_file']}")
        logger.info(f"    - {result['dropped_file']}")

        # Verify counts match expectations
        if result['domains_added'] == len(added_expected):
            logger.info("  ✓ Added count matches expected")
        else:
            logger.warning(f"  ✗ Added count mismatch! Expected {len(added_expected)}, got {result['domains_added']}")

        if result['domains_dropped'] == len(removed_expected):
            logger.info("  ✓ Dropped count matches expected")
        else:
            logger.warning(f"  ✗ Dropped count mismatch! Expected {len(removed_expected)}, got {result['domains_dropped']}")

    logger.info("="*80)

    return result
