"""Zone file loader with progress tracking and callbacks."""
import zipfile
import os
import time
from datetime import datetime, date
from typing import Optional, Callable, Dict
from pathlib import Path
import config
import db


class ProgressTracker:
    """Track progress and calculate ETA for zone file processing."""

    def __init__(self, total_bytes: int):
        self.total_bytes = total_bytes
        self.bytes_processed = 0
        self.lines_processed = 0
        self.unique_domains = 0
        self.start_time = time.time()
        self.last_update_time = self.start_time
        self.speed_samples = []  # For smoothing ETA calculations

    def update(self, bytes_delta: int, lines_delta: int = 0, unique_delta: int = 0):
        """Update progress counters."""
        self.bytes_processed += bytes_delta
        self.lines_processed += lines_delta
        self.unique_domains += unique_delta
        self.last_update_time = time.time()

    def get_progress_percent(self) -> int:
        """Get progress as percentage (0-100)."""
        if self.total_bytes == 0:
            return 0
        return min(100, int((self.bytes_processed / self.total_bytes) * 100))

    def get_eta_seconds(self) -> int:
        """
        Calculate estimated time remaining in seconds.
        Uses smoothed speed calculation.
        """
        elapsed = time.time() - self.start_time
        if elapsed < 1 or self.bytes_processed == 0:
            return 0

        # Calculate current speed (bytes per second)
        speed = self.bytes_processed / elapsed

        # Add to samples and keep last 10
        self.speed_samples.append(speed)
        if len(self.speed_samples) > 10:
            self.speed_samples.pop(0)

        # Use average speed for smoother ETA
        avg_speed = sum(self.speed_samples) / len(self.speed_samples)

        if avg_speed == 0:
            return 0

        remaining_bytes = self.total_bytes - self.bytes_processed
        eta = int(remaining_bytes / avg_speed)

        return max(0, eta)

    def get_stats(self) -> Dict:
        """Get current statistics."""
        elapsed = time.time() - self.start_time
        return {
            'percent': self.get_progress_percent(),
            'eta_seconds': self.get_eta_seconds(),
            'lines_processed': self.lines_processed,
            'unique_domains': self.unique_domains,
            'bytes_processed': self.bytes_processed,
            'total_bytes': self.total_bytes,
            'elapsed_seconds': int(elapsed)
        }


def format_time(seconds: int) -> str:
    """Format seconds into human-readable time (e.g., '2h 15m')."""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"


def format_bytes(bytes_val: int) -> str:
    """Format bytes into human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes_val < 1024.0:
            return f"{bytes_val:.2f} {unit}"
        bytes_val /= 1024.0
    return f"{bytes_val:.2f} PB"


def parse_zone_file(file_obj, tracker: ProgressTracker,
                     progress_callback: Optional[Callable[[Dict], None]] = None,
                     log_callback: Optional[Callable[[str], None]] = None):
    """
    Parse zone file and extract unique domains.

    Args:
        file_obj: File-like object to read from
        tracker: ProgressTracker instance
        progress_callback: Called periodically with progress stats
        log_callback: Called for log messages

    Returns:
        Set of unique domain names
    """
    domains = set()
    lines_in_batch = 0
    bytes_in_batch = 0
    last_callback_time = time.time()

    def log(msg: str):
        if log_callback:
            log_callback(msg)

    log("Starting zone file parsing...")

    for line in file_obj:
        line_bytes = len(line)
        bytes_in_batch += line_bytes
        lines_in_batch += 1

        # Parse domain from zone file format
        # Typical format: "domain.com. IN NS ..."
        line_str = line.decode('utf-8', errors='ignore').strip()
        if line_str and not line_str.startswith(';'):
            parts = line_str.split()
            if parts:
                domain = parts[0].rstrip('.')
                if domain and '.' in domain:
                    domains.add(domain.lower())

        # Update progress every 5000 lines or 1 second
        if lines_in_batch >= 5000 or (time.time() - last_callback_time) > 1.0:
            tracker.update(
                bytes_delta=bytes_in_batch,
                lines_delta=lines_in_batch,
                unique_delta=len(domains) - tracker.unique_domains
            )

            if progress_callback:
                stats = tracker.get_stats()
                progress_callback(stats)

            bytes_in_batch = 0
            lines_in_batch = 0
            last_callback_time = time.time()

    # Final update
    if bytes_in_batch > 0 or lines_in_batch > 0:
        tracker.update(
            bytes_delta=bytes_in_batch,
            lines_delta=lines_in_batch,
            unique_delta=len(domains) - tracker.unique_domains
        )
        if progress_callback:
            progress_callback(tracker.get_stats())

    log(f"Parsing complete: {len(domains)} unique domains from {tracker.lines_processed:,} lines")
    return domains


def run_base_load(zip_path: str, snapshot_date: date,
                  progress_callback: Optional[Callable[[Dict], None]] = None,
                  log_callback: Optional[Callable[[str], None]] = None) -> bool:
    """
    Perform base load (mother snapshot) from zone file.

    Args:
        zip_path: Path to ZIP file containing zone data
        snapshot_date: Date of this snapshot
        progress_callback: Callback for progress updates (receives dict with stats)
        log_callback: Callback for log messages (receives str)

    Returns:
        True if successful, False otherwise
    """
    def log(msg: str):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        formatted_msg = f"{timestamp}: {msg}"
        if log_callback:
            log_callback(formatted_msg)
        else:
            print(formatted_msg)

    log(f"Base load started for {os.path.basename(zip_path)}")
    start_time = time.time()

    try:
        # Get file size
        file_size = os.path.getsize(zip_path)
        log(f"File size: {format_bytes(file_size)}")

        # Create database connection
        conn = db.get_connection()
        stat_id = db.create_load_stat(conn, snapshot_date, 'base')

        # Extract and process zone file
        with zipfile.ZipFile(zip_path, 'r') as zf:
            # Assume first file in ZIP is the zone file
            zone_file_name = zf.namelist()[0]
            log(f"Extracting {zone_file_name}...")

            with zf.open(zone_file_name) as zone_file:
                # Get uncompressed size for progress tracking
                info = zf.getinfo(zone_file_name)
                total_bytes = info.file_size

                tracker = ProgressTracker(total_bytes)

                # Parse domains
                log("Parsing zone file...")
                domains = parse_zone_file(zone_file, tracker, progress_callback, log_callback)

        log(f"Deduplication complete: {len(domains):,} unique domains")

        # Insert into database
        log("Inserting domains into database...")
        domains_list = list(domains)
        batch_size = config.BATCH_SIZE
        inserted_count = 0

        for i in range(0, len(domains_list), batch_size):
            batch = domains_list[i:i + batch_size]
            count = db.insert_domains_batch(conn, batch, snapshot_date)
            inserted_count += count

            # Update progress - scale insert progress from 80% to 100%
            insert_progress = (i + len(batch)) / len(domains_list)
            overall_progress = 80 + int(insert_progress * 20)

            if progress_callback:
                progress_callback({
                    'percent': overall_progress,
                    'eta_seconds': 0,
                    'lines_processed': tracker.lines_processed,
                    'unique_domains': len(domains),
                    'bytes_processed': tracker.total_bytes,
                    'total_bytes': tracker.total_bytes,
                    'elapsed_seconds': int(time.time() - start_time),
                    'stage': f'Inserting batch {i//batch_size + 1}/{(len(domains_list) + batch_size - 1)//batch_size}'
                })

            if (i // batch_size) % 10 == 0:
                log(f"Inserted {inserted_count:,} domains so far...")

        # Estimate indexing
        log("Estimating index size and time...")
        estimated_index_time_min = max(1, len(domains) // 1000000)  # Rough estimate
        estimated_index_size_gb = len(domains) * 100 / (1024**3)  # Rough estimate

        log(f"Indexing plan: estimated {estimated_index_time_min} min, expected size ~{estimated_index_size_gb:.1f} GB")

        index_start = time.time()
        # Indexes are created automatically via db.init_db(), just measure existing size
        actual_index_size = db.estimate_index_size(conn)
        index_time = int(time.time() - index_start)

        log(f"Indexing complete: actual {index_time//60} min, final index size {format_bytes(actual_index_size)}")

        # Update stats
        total_time = int(time.time() - start_time)
        db.update_load_stat(
            conn,
            stat_id,
            domains_processed=len(domains),
            domains_added=inserted_count,
            domains_dropped=0,
            processing_time_seconds=total_time,
            file_size_bytes=file_size,
            completed_at=datetime.now(),
            status='completed'
        )

        conn.close()

        log(f"Base load completed: {len(domains):,} domains in {format_time(total_time)}")
        return True

    except Exception as e:
        log(f"ERROR: Base load failed: {e}")
        import traceback
        log(traceback.format_exc())
        return False


def run_daily_load(zip_path: str, snapshot_date: date,
                   progress_callback: Optional[Callable[[Dict], None]] = None,
                   log_callback: Optional[Callable[[str], None]] = None) -> bool:
    """
    Perform daily load and diff against existing data.

    Args:
        zip_path: Path to ZIP file containing zone data
        snapshot_date: Date of this snapshot
        progress_callback: Callback for progress updates
        log_callback: Callback for log messages

    Returns:
        True if successful, False otherwise
    """
    def log(msg: str):
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        formatted_msg = f"{timestamp}: {msg}"
        if log_callback:
            log_callback(formatted_msg)
        else:
            print(formatted_msg)

    log(f"Daily diff started for {os.path.basename(zip_path)}")
    start_time = time.time()

    try:
        # Get file size
        file_size = os.path.getsize(zip_path)
        log(f"File size: {format_bytes(file_size)}")

        # Create database connection
        conn = db.get_connection()
        stat_id = db.create_load_stat(conn, snapshot_date, 'daily')

        # Get existing domains
        log("Loading existing domains from database...")
        existing_domains = db.get_active_domains(conn)
        log(f"Found {len(existing_domains):,} existing active domains")

        # Parse new zone file
        with zipfile.ZipFile(zip_path, 'r') as zf:
            zone_file_name = zf.namelist()[0]
            log(f"Extracting {zone_file_name}...")

            with zf.open(zone_file_name) as zone_file:
                info = zf.getinfo(zone_file_name)
                total_bytes = info.file_size

                tracker = ProgressTracker(total_bytes)

                log("Parsing zone file...")
                new_domains = parse_zone_file(zone_file, tracker, progress_callback, log_callback)

        # Calculate diff
        log("Calculating differences...")
        added = new_domains - existing_domains
        dropped = existing_domains - new_domains

        log(f"Changes detected: {len(added):,} added, {len(dropped):,} dropped")

        # Insert new domains
        if added:
            log(f"Inserting {len(added):,} new domains...")
            added_list = list(added)
            batch_size = config.BATCH_SIZE

            for i in range(0, len(added_list), batch_size):
                batch = added_list[i:i + batch_size]
                db.insert_domains_batch(conn, batch, snapshot_date)

        # Mark dropped domains
        if dropped:
            log(f"Marking {len(dropped):,} domains as dropped...")
            db.mark_dropped_domains(conn, list(dropped), snapshot_date)

        # Record changes
        log("Recording domain changes...")
        db.insert_domain_changes(conn, list(added), 'added', snapshot_date)
        db.insert_domain_changes(conn, list(dropped), 'dropped', snapshot_date)

        # Write output files
        output_dir = config.OUTPUT_DIR
        date_str = snapshot_date.strftime('%Y-%m-%d')

        added_file = output_dir / f"{date_str}_added.txt"
        dropped_file = output_dir / f"{date_str}_dropped.txt"

        log(f"Writing {added_file.name}...")
        with open(added_file, 'w') as f:
            for domain in sorted(added):
                f.write(f"{domain}\n")

        log(f"Writing {dropped_file.name}...")
        with open(dropped_file, 'w') as f:
            for domain in sorted(dropped):
                f.write(f"{domain}\n")

        # Update stats
        total_time = int(time.time() - start_time)
        db.update_load_stat(
            conn,
            stat_id,
            domains_processed=len(new_domains),
            domains_added=len(added),
            domains_dropped=len(dropped),
            processing_time_seconds=total_time,
            file_size_bytes=file_size,
            completed_at=datetime.now(),
            status='completed'
        )

        conn.close()

        log(f"Daily diff completed: {len(added):,} added, {len(dropped):,} dropped in {format_time(total_time)}")
        return True

    except Exception as e:
        log(f"ERROR: Daily diff failed: {e}")
        import traceback
        log(traceback.format_exc())
        return False
