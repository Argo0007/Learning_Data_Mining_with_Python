"""
Database operations for Zone File Backend.
Handles connection, schema creation, and data access.
"""

import logging
import psycopg2
from psycopg2 import sql, extras
from contextlib import contextmanager
from config import Config

logger = logging.getLogger(__name__)


# Schema SQL Statements

CREATE_COM_DOMAINS_TABLE = """
CREATE TABLE IF NOT EXISTS com_domains (
    domain TEXT PRIMARY KEY,
    name_only TEXT NOT NULL,
    length INT NOT NULL,
    prefix1 CHAR(1),
    prefix2 CHAR(2),
    last_snapshot_date DATE NOT NULL
);
"""

CREATE_COM_DOMAINS_INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_com_domains_length
        ON com_domains (length);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_com_domains_prefix2_length
        ON com_domains (prefix2, length);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_com_domains_domain_prefix
        ON com_domains (domain text_pattern_ops);
    """
]

CREATE_DOMAIN_CHANGES_TABLE = """
CREATE TABLE IF NOT EXISTS domain_changes (
    id BIGSERIAL,
    change_date DATE NOT NULL,
    domain TEXT NOT NULL,
    change_type SMALLINT NOT NULL,  -- 1 = added, 2 = dropped
    length INT NOT NULL,
    prefix1 CHAR(1),
    prefix2 CHAR(2)
);
"""

CREATE_DOMAIN_CHANGES_INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_changes_date_type
        ON domain_changes (change_date, change_type);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_changes_domain
        ON domain_changes (domain);
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_changes_date_prefix2_length_type
        ON domain_changes (change_date, prefix2, length, change_type);
    """
]

CREATE_LOAD_STATS_TABLE = """
CREATE TABLE IF NOT EXISTS load_stats (
    run_id BIGSERIAL PRIMARY KEY,
    run_date TIMESTAMP NOT NULL DEFAULT now(),
    snapshot_date DATE NOT NULL,
    is_base BOOLEAN NOT NULL,
    file_name TEXT NOT NULL,
    domains_loaded BIGINT,
    domains_added BIGINT,
    domains_dropped BIGINT,
    duration_seconds NUMERIC,
    status TEXT,
    notes TEXT
);
"""

CREATE_LOAD_STATS_INDEXES = [
    """
    CREATE INDEX IF NOT EXISTS idx_load_stats_snapshot_date
        ON load_stats (snapshot_date);
    """
]

CREATE_TEMP_CURRENT_SNAPSHOT = """
CREATE TEMPORARY TABLE IF NOT EXISTS temp_current_snapshot (
    domain TEXT PRIMARY KEY,
    name_only TEXT NOT NULL,
    length INT NOT NULL,
    prefix1 CHAR(1),
    prefix2 CHAR(2)
) ON COMMIT DROP;
"""


class Database:
    """Database connection and operations manager."""

    def __init__(self, connection_string=None):
        """
        Initialize database connection.

        Args:
            connection_string: PostgreSQL connection string (uses Config if not provided)
        """
        self.connection_string = connection_string or Config.get_db_connection_string()
        self.conn = None

    def connect(self):
        """Establish database connection."""
        try:
            self.conn = psycopg2.connect(self.connection_string)
            self.conn.autocommit = False  # Use explicit transactions
            logger.info("Database connection established")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")

    @contextmanager
    def get_cursor(self):
        """Context manager for database cursor."""
        if not self.conn:
            self.connect()
        cursor = self.conn.cursor()
        try:
            yield cursor
        finally:
            cursor.close()

    def init_schema(self):
        """
        Create all tables and indexes.
        This is idempotent - safe to run multiple times.
        """
        logger.info("Initializing database schema...")

        with self.get_cursor() as cur:
            # Create tables
            logger.info("Creating com_domains table...")
            cur.execute(CREATE_COM_DOMAINS_TABLE)

            logger.info("Creating domain_changes table...")
            cur.execute(CREATE_DOMAIN_CHANGES_TABLE)

            logger.info("Creating load_stats table...")
            cur.execute(CREATE_LOAD_STATS_TABLE)

            # Create indexes for com_domains
            logger.info("Creating indexes for com_domains...")
            for idx_sql in CREATE_COM_DOMAINS_INDEXES:
                cur.execute(idx_sql)

            # Create indexes for domain_changes
            logger.info("Creating indexes for domain_changes...")
            for idx_sql in CREATE_DOMAIN_CHANGES_INDEXES:
                cur.execute(idx_sql)

            # Create indexes for load_stats
            logger.info("Creating indexes for load_stats...")
            for idx_sql in CREATE_LOAD_STATS_INDEXES:
                cur.execute(idx_sql)

            self.conn.commit()
            logger.info("Database schema initialized successfully")

    def check_snapshot_loaded(self, snapshot_date):
        """
        Check if a snapshot has already been loaded.

        Args:
            snapshot_date: Date string (YYYY-MM-DD)

        Returns:
            True if snapshot already loaded, False otherwise
        """
        with self.get_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM load_stats WHERE snapshot_date = %s AND status = 'success'",
                (snapshot_date,)
            )
            count = cur.fetchone()[0]
            return count > 0

    def start_load_run(self, snapshot_date, is_base, file_name):
        """
        Create a new load_stats entry and return the run_id.

        Args:
            snapshot_date: Date string (YYYY-MM-DD)
            is_base: Boolean, True for base load
            file_name: Name of the zone file being processed

        Returns:
            run_id: The ID of the created run
        """
        with self.get_cursor() as cur:
            cur.execute(
                """
                INSERT INTO load_stats (snapshot_date, is_base, file_name, status, run_date)
                VALUES (%s, %s, %s, 'running', NOW())
                RETURNING run_id
                """,
                (snapshot_date, is_base, file_name)
            )
            run_id = cur.fetchone()[0]
            self.conn.commit()
            logger.info(f"Started load run {run_id} for snapshot {snapshot_date}")
            return run_id

    def complete_load_run(self, run_id, domains_loaded=None, domains_added=None,
                         domains_dropped=None, duration_seconds=None, status='success', notes=None):
        """
        Update load_stats entry with completion information.

        Args:
            run_id: The run_id to update
            domains_loaded: Total domains processed
            domains_added: Number of domains added
            domains_dropped: Number of domains dropped
            duration_seconds: Time taken in seconds
            status: 'success' or 'failed'
            notes: Optional notes
        """
        with self.get_cursor() as cur:
            cur.execute(
                """
                UPDATE load_stats
                SET domains_loaded = %s,
                    domains_added = %s,
                    domains_dropped = %s,
                    duration_seconds = %s,
                    status = %s,
                    notes = %s
                WHERE run_id = %s
                """,
                (domains_loaded, domains_added, domains_dropped, duration_seconds, status, notes, run_id)
            )
            self.conn.commit()
            logger.info(f"Completed load run {run_id} with status: {status}")

    def bulk_insert_domains(self, domains_data, snapshot_date):
        """
        Bulk insert domains into com_domains using COPY.

        Args:
            domains_data: List of tuples (domain, name_only, length, prefix1, prefix2)
            snapshot_date: Date string for last_snapshot_date
        """
        if not domains_data:
            return

        logger.info(f"Bulk inserting {len(domains_data)} domains...")

        with self.get_cursor() as cur:
            # Prepare data with snapshot_date
            data_with_date = [
                (domain, name_only, length, prefix1, prefix2, snapshot_date)
                for domain, name_only, length, prefix1, prefix2 in domains_data
            ]

            # Use execute_values for efficient bulk insert
            extras.execute_values(
                cur,
                """
                INSERT INTO com_domains (domain, name_only, length, prefix1, prefix2, last_snapshot_date)
                VALUES %s
                ON CONFLICT (domain) DO UPDATE
                SET last_snapshot_date = EXCLUDED.last_snapshot_date
                """,
                data_with_date,
                page_size=1000
            )

            self.conn.commit()
            logger.info(f"Successfully inserted {len(domains_data)} domains")

    def bulk_insert_changes(self, changes_data):
        """
        Bulk insert domain changes.

        Args:
            changes_data: List of tuples (change_date, domain, change_type, length, prefix1, prefix2)
        """
        if not changes_data:
            return

        logger.info(f"Bulk inserting {len(changes_data)} change records...")

        with self.get_cursor() as cur:
            extras.execute_values(
                cur,
                """
                INSERT INTO domain_changes (change_date, domain, change_type, length, prefix1, prefix2)
                VALUES %s
                """,
                changes_data,
                page_size=1000
            )

            self.conn.commit()
            logger.info(f"Successfully inserted {len(changes_data)} change records")

    def create_temp_snapshot_table(self):
        """Create temporary table for current snapshot processing."""
        with self.get_cursor() as cur:
            cur.execute(CREATE_TEMP_CURRENT_SNAPSHOT)
            self.conn.commit()
            logger.debug("Created temporary snapshot table")

    def bulk_insert_temp_snapshot(self, domains_data):
        """
        Bulk insert into temporary snapshot table.

        Args:
            domains_data: List of tuples (domain, name_only, length, prefix1, prefix2)
        """
        if not domains_data:
            return

        logger.info(f"Inserting {len(domains_data)} domains into temp table...")

        with self.get_cursor() as cur:
            extras.execute_values(
                cur,
                """
                INSERT INTO temp_current_snapshot (domain, name_only, length, prefix1, prefix2)
                VALUES %s
                ON CONFLICT (domain) DO NOTHING
                """,
                domains_data,
                page_size=1000
            )

            self.conn.commit()

    def get_added_domains(self):
        """
        Get domains that are in temp_current_snapshot but not in com_domains.

        Returns:
            List of tuples (domain, name_only, length, prefix1, prefix2)
        """
        with self.get_cursor() as cur:
            cur.execute(
                """
                SELECT t.domain, t.name_only, t.length, t.prefix1, t.prefix2
                FROM temp_current_snapshot t
                LEFT JOIN com_domains c ON t.domain = c.domain
                WHERE c.domain IS NULL
                """
            )
            results = cur.fetchall()
            logger.info(f"Found {len(results)} added domains")
            return results

    def get_dropped_domains(self):
        """
        Get domains that are in com_domains but not in temp_current_snapshot.

        Returns:
            List of tuples (domain, name_only, length, prefix1, prefix2)
        """
        with self.get_cursor() as cur:
            cur.execute(
                """
                SELECT c.domain, c.name_only, c.length, c.prefix1, c.prefix2
                FROM com_domains c
                LEFT JOIN temp_current_snapshot t ON c.domain = t.domain
                WHERE t.domain IS NULL
                """
            )
            results = cur.fetchall()
            logger.info(f"Found {len(results)} dropped domains")
            return results

    def delete_dropped_domains(self, domains):
        """
        Delete dropped domains from com_domains.

        Args:
            domains: List of domain strings
        """
        if not domains:
            return

        logger.info(f"Deleting {len(domains)} dropped domains from com_domains...")

        with self.get_cursor() as cur:
            cur.execute(
                "DELETE FROM com_domains WHERE domain = ANY(%s)",
                (domains,)
            )
            self.conn.commit()
            logger.info(f"Deleted {len(domains)} domains")

    def get_domain_count(self):
        """Get total count of domains in com_domains."""
        with self.get_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM com_domains")
            return cur.fetchone()[0]
