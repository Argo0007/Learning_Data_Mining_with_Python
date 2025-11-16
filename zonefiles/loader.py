"""
Zone file loader for base snapshots.
Streams zone files from ZIP archives and loads into database.
"""

import logging
import zipfile
import time
from pathlib import Path
from tqdm import tqdm
from config import Config
from db import Database
from utils import parse_domain_from_zone_line, extract_domain_info, format_duration, format_number

logger = logging.getLogger(__name__)


def stream_domains_from_zip(zip_path):
    """
    Stream and parse domains from a ZIP file containing a zone file.

    This function:
    1. Opens the ZIP file
    2. Finds the zone file inside (assumes first .txt or largest file)
    3. Streams lines from the zone file
    4. Parses and yields unique domains

    Args:
        zip_path: Path to ZIP file containing zone file

    Yields:
        Domain strings (normalized, lowercase, .com only)
    """
    zip_path = Path(zip_path)

    if not zip_path.exists():
        raise FileNotFoundError(f"ZIP file not found: {zip_path}")

    logger.info(f"Opening ZIP file: {zip_path}")

    with zipfile.ZipFile(zip_path, 'r') as zf:
        # Get list of files in ZIP
        file_list = zf.namelist()

        if not file_list:
            raise ValueError(f"ZIP file is empty: {zip_path}")

        # Find the zone file (usually the largest file, or first .txt file)
        zone_file = None

        # Try to find .txt file first
        txt_files = [f for f in file_list if f.endswith('.txt')]
        if txt_files:
            zone_file = txt_files[0]
        else:
            # Use the largest file
            zone_file = max(file_list, key=lambda f: zf.getinfo(f).file_size)

        logger.info(f"Processing zone file: {zone_file} from ZIP")

        # Track unique domains (deduplicate within file)
        seen_domains = set()
        line_count = 0

        # Stream the file line by line
        with zf.open(zone_file, 'r') as f:
            for line_bytes in f:
                line_count += 1

                try:
                    line = line_bytes.decode('utf-8', errors='ignore')
                except:
                    continue

                domain = parse_domain_from_zone_line(line)

                if domain and domain not in seen_domains:
                    seen_domains.add(domain)
                    yield domain

                # Log progress every million lines
                if line_count % 1_000_000 == 0:
                    logger.info(f"Processed {format_number(line_count)} lines, "
                              f"found {format_number(len(seen_domains))} unique domains")

        logger.info(f"Completed processing: {format_number(line_count)} total lines, "
                   f"{format_number(len(seen_domains))} unique domains")


def load_base_snapshot(zip_path, snapshot_date):
    """
    Load base snapshot from a zone file ZIP.

    This is the initial "mother snapshot" that populates com_domains.

    Algorithm:
    1. Check if snapshot already loaded (idempotent)
    2. Stream domains from ZIP
    3. Extract domain metadata (name_only, length, prefixes)
    4. Batch insert into com_domains
    5. Record statistics in load_stats

    Args:
        zip_path: Path to ZIP file
        snapshot_date: Date string (YYYY-MM-DD)

    Returns:
        Dictionary with statistics
    """
    logger.info("="*80)
    logger.info(f"Starting BASE LOAD for snapshot date: {snapshot_date}")
    logger.info(f"ZIP file: {zip_path}")
    logger.info("="*80)

    db = Database()
    db.connect()

    try:
        # Check if already loaded
        if db.check_snapshot_loaded(snapshot_date):
            logger.warning(f"Snapshot {snapshot_date} already loaded. Skipping.")
            return {
                'status': 'skipped',
                'reason': 'already_loaded'
            }

        # Start timing
        start_time = time.time()

        # Start load run
        run_id = db.start_load_run(
            snapshot_date=snapshot_date,
            is_base=True,
            file_name=Path(zip_path).name
        )

        # Stream and batch process domains
        batch = []
        total_domains = 0
        batch_size = Config.BATCH_SIZE

        logger.info(f"Streaming domains from ZIP (batch size: {batch_size})...")

        with tqdm(desc="Loading domains", unit=" domains") as pbar:
            for domain in stream_domains_from_zip(zip_path):
                # Extract domain metadata
                domain_info = extract_domain_info(domain)
                batch.append(domain_info)

                if len(batch) >= batch_size:
                    # Insert batch
                    db.bulk_insert_domains(batch, snapshot_date)
                    total_domains += len(batch)
                    pbar.update(len(batch))
                    batch = []

            # Insert remaining batch
            if batch:
                db.bulk_insert_domains(batch, snapshot_date)
                total_domains += len(batch)
                pbar.update(len(batch))

        # Calculate duration
        duration = time.time() - start_time

        # Get final count from database
        final_count = db.get_domain_count()

        # Complete load run
        db.complete_load_run(
            run_id=run_id,
            domains_loaded=final_count,
            domains_added=final_count,
            domains_dropped=0,
            duration_seconds=duration,
            status='success',
            notes=f'Base snapshot loaded successfully'
        )

        logger.info("="*80)
        logger.info("BASE LOAD COMPLETED")
        logger.info(f"Total domains loaded: {format_number(final_count)}")
        logger.info(f"Duration: {format_duration(duration)}")
        logger.info(f"Throughput: {format_number(int(final_count / duration))} domains/sec")
        logger.info("="*80)

        return {
            'status': 'success',
            'run_id': run_id,
            'domains_loaded': final_count,
            'duration_seconds': duration,
            'snapshot_date': snapshot_date
        }

    except Exception as e:
        logger.error(f"Base load failed: {e}", exc_info=True)

        # Mark run as failed if we have run_id
        try:
            if 'run_id' in locals():
                db.complete_load_run(
                    run_id=run_id,
                    status='failed',
                    notes=str(e)
                )
        except:
            pass

        raise

    finally:
        db.close()
