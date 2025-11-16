"""Database operations for zone monitoring system."""
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime
from typing import Optional, Callable
import config


def get_connection():
    """Create and return a database connection."""
    return psycopg2.connect(**config.DB_CONFIG)


def init_db(log_callback: Optional[Callable[[str], None]] = None):
    """
    Initialize database schema.

    Creates tables:
    - com_domains: stores all unique .com domains
    - domain_changes: tracks added/dropped domains per snapshot
    - load_stats: metadata about each load operation

    Args:
        log_callback: Optional callback for logging messages
    """
    def log(msg: str):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)

    conn = get_connection()
    cur = conn.cursor()

    try:
        log("Creating database schema...")

        # Main domains table
        cur.execute("""
            CREATE TABLE IF NOT EXISTS com_domains (
                id SERIAL PRIMARY KEY,
                domain VARCHAR(255) UNIQUE NOT NULL,
                first_seen DATE NOT NULL,
                last_seen DATE NOT NULL,
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Domain changes tracking
        cur.execute("""
            CREATE TABLE IF NOT EXISTS domain_changes (
                id SERIAL PRIMARY KEY,
                snapshot_date DATE NOT NULL,
                domain VARCHAR(255) NOT NULL,
                change_type VARCHAR(10) NOT NULL CHECK (change_type IN ('added', 'dropped')),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Load statistics
        cur.execute("""
            CREATE TABLE IF NOT EXISTS load_stats (
                id SERIAL PRIMARY KEY,
                snapshot_date DATE NOT NULL,
                load_type VARCHAR(20) NOT NULL CHECK (load_type IN ('base', 'daily', 'test_base', 'test_daily')),
                domains_processed INTEGER,
                domains_added INTEGER,
                domains_dropped INTEGER,
                processing_time_seconds INTEGER,
                file_size_bytes BIGINT,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                status VARCHAR(20) DEFAULT 'running' CHECK (status IN ('running', 'completed', 'failed'))
            )
        """)

        # Create indexes
        log("Creating indexes...")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_domain ON com_domains(domain)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_domain_active ON com_domains(is_active)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_changes_date ON domain_changes(snapshot_date)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_changes_type ON domain_changes(change_type)")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_stats_date ON load_stats(snapshot_date)")

        conn.commit()
        log("Database schema initialized successfully")

    except Exception as e:
        conn.rollback()
        log(f"Error initializing database: {e}")
        raise
    finally:
        cur.close()
        conn.close()


def insert_domains_batch(conn, domains: list, snapshot_date, batch_callback: Optional[Callable[[int], None]] = None):
    """
    Insert a batch of domains into the database.

    Args:
        conn: Database connection
        domains: List of domain names
        snapshot_date: Date of the snapshot
        batch_callback: Optional callback called after each batch with count of domains inserted

    Returns:
        Number of domains inserted
    """
    cur = conn.cursor()
    inserted = 0

    # Prepare data for bulk insert
    data = [
        (domain, snapshot_date, snapshot_date)
        for domain in domains
    ]

    try:
        # Use execute_values for efficient bulk insert with ON CONFLICT
        execute_values(
            cur,
            """
            INSERT INTO com_domains (domain, first_seen, last_seen)
            VALUES %s
            ON CONFLICT (domain) DO UPDATE
            SET last_seen = EXCLUDED.last_seen,
                is_active = TRUE
            """,
            data,
            page_size=config.BATCH_SIZE
        )

        inserted = len(domains)
        conn.commit()

        if batch_callback:
            batch_callback(inserted)

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cur.close()

    return inserted


def get_active_domains(conn):
    """Get all currently active domain names."""
    cur = conn.cursor()
    cur.execute("SELECT domain FROM com_domains WHERE is_active = TRUE")
    domains = {row[0] for row in cur.fetchall()}
    cur.close()
    return domains


def mark_dropped_domains(conn, domains: list, snapshot_date):
    """Mark domains as inactive (dropped)."""
    cur = conn.cursor()
    try:
        execute_values(
            cur,
            """
            UPDATE com_domains
            SET is_active = FALSE
            WHERE domain IN %s
            """,
            [(domain,) for domain in domains]
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cur.close()


def insert_domain_changes(conn, changes: list, change_type: str, snapshot_date):
    """
    Insert domain changes (added or dropped).

    Args:
        conn: Database connection
        changes: List of domain names
        change_type: 'added' or 'dropped'
        snapshot_date: Date of the snapshot
    """
    if not changes:
        return

    cur = conn.cursor()
    data = [(snapshot_date, domain, change_type) for domain in changes]

    try:
        execute_values(
            cur,
            """
            INSERT INTO domain_changes (snapshot_date, domain, change_type)
            VALUES %s
            """,
            data,
            page_size=config.BATCH_SIZE
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        cur.close()


def create_load_stat(conn, snapshot_date, load_type: str):
    """
    Create a new load stat record and return its ID.

    Args:
        conn: Database connection
        snapshot_date: Date of the snapshot
        load_type: 'base', 'daily', 'test_base', or 'test_daily'

    Returns:
        ID of the created record
    """
    cur = conn.cursor()
    try:
        cur.execute("""
            INSERT INTO load_stats (snapshot_date, load_type, started_at)
            VALUES (%s, %s, %s)
            RETURNING id
        """, (snapshot_date, load_type, datetime.now()))
        stat_id = cur.fetchone()[0]
        conn.commit()
        return stat_id
    finally:
        cur.close()


def update_load_stat(conn, stat_id: int, **kwargs):
    """
    Update a load stat record.

    Args:
        conn: Database connection
        stat_id: ID of the stat record
        **kwargs: Fields to update (domains_processed, domains_added, etc.)
    """
    if not kwargs:
        return

    # Build UPDATE query dynamically
    set_clauses = []
    values = []

    for key, value in kwargs.items():
        set_clauses.append(f"{key} = %s")
        values.append(value)

    values.append(stat_id)

    cur = conn.cursor()
    try:
        query = f"UPDATE load_stats SET {', '.join(set_clauses)} WHERE id = %s"
        cur.execute(query, values)
        conn.commit()
    finally:
        cur.close()


def get_domain_count(conn, active_only: bool = True):
    """Get count of domains in database."""
    cur = conn.cursor()
    if active_only:
        cur.execute("SELECT COUNT(*) FROM com_domains WHERE is_active = TRUE")
    else:
        cur.execute("SELECT COUNT(*) FROM com_domains")
    count = cur.fetchone()[0]
    cur.close()
    return count


def estimate_index_size(conn, table_name: str = 'com_domains'):
    """
    Estimate index size for a table.

    Returns:
        Estimated size in bytes
    """
    cur = conn.cursor()
    try:
        cur.execute(f"""
            SELECT pg_total_relation_size('{table_name}')
        """)
        size = cur.fetchone()[0]
        return size
    except:
        # Return estimate if actual query fails
        return 0
    finally:
        cur.close()
