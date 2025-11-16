"""
Daily diff computation for zone files.
Computes added and dropped domains between snapshots.
"""

import logging
import time
from pathlib import Path
from tqdm import tqdm
from config import Config
from db import Database
from loader import stream_domains_from_zip
from utils import extract_domain_info, format_duration, format_number, write_domain_list

logger = logging.getLogger(__name__)

# Change type constants
CHANGE_TYPE_ADDED = 1
CHANGE_TYPE_DROPPED = 2


def load_daily_snapshot(zip_path, snapshot_date):
    """
    Load daily snapshot and compute diff against current com_domains.

    Algorithm:
    1. Check if snapshot already loaded (idempotent)
    2. Create temporary table for today's domains
    3. Stream today's zone file into temp table
    4. Use SQL set operations to compute:
       - Added: domains in temp but not in com_domains
       - Dropped: domains in com_domains but not in temp
    5. Insert changes into domain_changes
    6. Update com_domains:
       - Insert added domains
       - Delete dropped domains
    7. Write added/dropped text files
    8. Record statistics

    Args:
        zip_path: Path to ZIP file
        snapshot_date: Date string (YYYY-MM-DD)

    Returns:
        Dictionary with statistics
    """
    logger.info("="*80)
    logger.info(f"Starting DAILY LOAD for snapshot date: {snapshot_date}")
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
            is_base=False,
            file_name=Path(zip_path).name
        )

        # Step 1: Create temporary table for today's snapshot
        logger.info("Creating temporary snapshot table...")
        db.create_temp_snapshot_table()

        # Step 2: Stream today's domains into temp table
        logger.info("Streaming today's domains into temporary table...")
        batch = []
        total_domains = 0
        batch_size = Config.BATCH_SIZE

        with tqdm(desc="Loading domains", unit=" domains") as pbar:
            for domain in stream_domains_from_zip(zip_path):
                # Extract domain metadata
                domain_info = extract_domain_info(domain)
                batch.append(domain_info)

                if len(batch) >= batch_size:
                    db.bulk_insert_temp_snapshot(batch)
                    total_domains += len(batch)
                    pbar.update(len(batch))
                    batch = []

            # Insert remaining batch
            if batch:
                db.bulk_insert_temp_snapshot(batch)
                total_domains += len(batch)
                pbar.update(len(batch))

        logger.info(f"Loaded {format_number(total_domains)} domains into temp table")

        # Step 3: Compute added domains (in temp but not in com_domains)
        logger.info("Computing added domains...")
        added_domains = db.get_added_domains()
        num_added = len(added_domains)
        logger.info(f"Found {format_number(num_added)} added domains")

        # Step 4: Compute dropped domains (in com_domains but not in temp)
        logger.info("Computing dropped domains...")
        dropped_domains = db.get_dropped_domains()
        num_dropped = len(dropped_domains)
        logger.info(f"Found {format_number(num_dropped)} dropped domains")

        # Step 5: Insert change records into domain_changes
        logger.info("Recording changes in domain_changes table...")

        # Prepare added changes
        added_changes = [
            (snapshot_date, domain, CHANGE_TYPE_ADDED, length, prefix1, prefix2)
            for domain, name_only, length, prefix1, prefix2 in added_domains
        ]

        # Prepare dropped changes
        dropped_changes = [
            (snapshot_date, domain, CHANGE_TYPE_DROPPED, length, prefix1, prefix2)
            for domain, name_only, length, prefix1, prefix2 in dropped_domains
        ]

        # Bulk insert changes
        db.bulk_insert_changes(added_changes + dropped_changes)

        # Step 6: Update com_domains
        logger.info("Updating com_domains table...")

        # Insert added domains
        if added_domains:
            logger.info(f"Inserting {format_number(num_added)} added domains...")
            db.bulk_insert_domains(added_domains, snapshot_date)

        # Delete dropped domains (keeping com_domains as "current only")
        if dropped_domains:
            logger.info(f"Deleting {format_number(num_dropped)} dropped domains...")
            dropped_domain_list = [domain for domain, _, _, _, _ in dropped_domains]
            db.delete_dropped_domains(dropped_domain_list)

        # Step 7: Write output files
        logger.info("Writing added/dropped domain files...")

        output_dir = Path(Config.OUTPUT_PATH) / snapshot_date
        output_dir.mkdir(parents=True, exist_ok=True)

        added_file = output_dir / f"{snapshot_date}_added.txt"
        dropped_file = output_dir / f"{snapshot_date}_dropped.txt"

        # Write added domains
        added_domain_list = [domain for domain, _, _, _, _ in added_domains]
        write_domain_list(added_file, added_domain_list)

        # Write dropped domains
        dropped_domain_list = [domain for domain, _, _, _, _ in dropped_domains]
        write_domain_list(dropped_file, dropped_domain_list)

        # Step 8: Calculate final statistics
        duration = time.time() - start_time
        final_count = db.get_domain_count()

        # Complete load run
        db.complete_load_run(
            run_id=run_id,
            domains_loaded=total_domains,
            domains_added=num_added,
            domains_dropped=num_dropped,
            duration_seconds=duration,
            status='success',
            notes=f'Daily snapshot processed successfully'
        )

        logger.info("="*80)
        logger.info("DAILY LOAD COMPLETED")
        logger.info(f"Domains processed: {format_number(total_domains)}")
        logger.info(f"Added: {format_number(num_added)}")
        logger.info(f"Dropped: {format_number(num_dropped)}")
        logger.info(f"Current total: {format_number(final_count)}")
        logger.info(f"Duration: {format_duration(duration)}")
        logger.info(f"Output files:")
        logger.info(f"  - {added_file}")
        logger.info(f"  - {dropped_file}")
        logger.info("="*80)

        return {
            'status': 'success',
            'run_id': run_id,
            'domains_loaded': total_domains,
            'domains_added': num_added,
            'domains_dropped': num_dropped,
            'current_total': final_count,
            'duration_seconds': duration,
            'snapshot_date': snapshot_date,
            'added_file': str(added_file),
            'dropped_file': str(dropped_file)
        }

    except Exception as e:
        logger.error(f"Daily load failed: {e}", exc_info=True)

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
