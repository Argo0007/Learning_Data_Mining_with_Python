# Zone File Backend

A high-performance backend engine for processing daily .com zone files from ICANN, storing domains in PostgreSQL, computing daily diffs (added/dropped domains), and supporting pattern/length queries.

## Overview

This system processes massive zone files (~160M domains, 4GB compressed, 25GB uncompressed) efficiently using streaming, batching, and optimized PostgreSQL indexing.

### Key Features

- **Base Load**: Initial snapshot of all .com domains
- **Daily Diff**: Compute added and dropped domains between snapshots
- **Efficient Processing**: Streaming from ZIP files, batched database writes
- **Pattern Queries**: Fast lookups by prefix, length, and combinations
- **Historical Tracking**: Complete change history in `domain_changes` table
- **Test Mode**: Built-in test data generation and validation
- **Comprehensive Logging**: Detailed logs of all operations
- **Idempotent**: Safe to re-run, prevents duplicate loads

## Architecture

### Database Schema

#### `com_domains` - Current Snapshot
Current set of registered .com domains.

| Column | Type | Description |
|--------|------|-------------|
| domain | TEXT (PK) | Full domain (e.g., example.com) |
| name_only | TEXT | Label without .com (e.g., example) |
| length | INT | Length of name_only |
| prefix1 | CHAR(1) | First character of name_only |
| prefix2 | CHAR(2) | First two characters of name_only |
| last_snapshot_date | DATE | Last snapshot where domain was observed |

**Indexes:**
- Primary key on `domain`
- `idx_com_domains_length` on `length`
- `idx_com_domains_prefix2_length` on `(prefix2, length)`
- `idx_com_domains_domain_prefix` on `domain` with `text_pattern_ops`

#### `domain_changes` - Historical Changes
Records of daily added and dropped domains.

| Column | Type | Description |
|--------|------|-------------|
| id | BIGSERIAL | Auto-increment ID |
| change_date | DATE | Date of change |
| domain | TEXT | Domain name |
| change_type | SMALLINT | 1 = added, 2 = dropped |
| length | INT | Length of name_only |
| prefix1 | CHAR(1) | First character |
| prefix2 | CHAR(2) | First two characters |

**Indexes:**
- `idx_changes_date_type` on `(change_date, change_type)`
- `idx_changes_domain` on `domain`
- `idx_changes_date_prefix2_length_type` on `(change_date, prefix2, length, change_type)`

#### `load_stats` - Run Metadata
Tracks all load operations for debugging and analytics.

| Column | Type | Description |
|--------|------|-------------|
| run_id | BIGSERIAL (PK) | Unique run identifier |
| run_date | TIMESTAMP | When the load was executed |
| snapshot_date | DATE | Date the zone file represents |
| is_base | BOOLEAN | True for base loads |
| file_name | TEXT | Name of processed file |
| domains_loaded | BIGINT | Total domains processed |
| domains_added | BIGINT | Domains added (NULL for base) |
| domains_dropped | BIGINT | Domains dropped (NULL for base) |
| duration_seconds | NUMERIC | Processing time |
| status | TEXT | 'success', 'failed', etc. |
| notes | TEXT | Additional information |

**Index:**
- `idx_load_stats_snapshot_date` on `snapshot_date`

### Processing Algorithm

#### Base Load (First Snapshot)
1. Check if snapshot already loaded (idempotent)
2. Stream zone file from ZIP
3. Parse and deduplicate domains
4. Extract metadata (name_only, length, prefixes)
5. Batch insert into `com_domains`
6. Record statistics in `load_stats`

#### Daily Load + Diff
1. Check if snapshot already loaded
2. Create temporary table for today's domains
3. Stream zone file into temp table
4. Compute added domains: `temp - com_domains`
5. Compute dropped domains: `com_domains - temp`
6. Insert changes into `domain_changes`
7. Update `com_domains`:
   - Insert added domains
   - Delete dropped domains (keeping `com_domains` as "current only")
8. Write text files: `YYYY-MM-DD_added.txt`, `YYYY-MM-DD_dropped.txt`
9. Record statistics

### Performance Characteristics

- **Throughput**: ~50K-100K domains/sec (depends on hardware)
- **Memory**: Constant memory usage via streaming
- **Disk I/O**: Optimized with batched writes and COPY operations
- **Index Usage**: All queries use indexes for sub-second performance

## Project Structure

```
zonefiles/
├── main.py              # CLI entry point
├── db.py                # Database operations and schema
├── loader.py            # Base load logic
├── diff.py              # Daily diff computation
├── utils.py             # Helper functions
├── test_utils.py        # Test data generation
├── config.py            # Configuration management
├── requirements.txt     # Python dependencies
├── .env.example         # Example configuration
├── README.md            # This file
├── SETUP.md             # Detailed setup instructions
├── QUERIES.sql          # Example SQL queries
├── logs/                # Log files
└── output/              # Added/dropped domain lists
    └── YYYY-MM-DD/
        ├── YYYY-MM-DD_added.txt
        └── YYYY-MM-DD_dropped.txt
```

## Quick Start

See [SETUP.md](SETUP.md) for detailed installation instructions.

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure database
cp .env.example .env
# Edit .env with your PostgreSQL credentials

# 3. Initialize database
python main.py init-db

# 4. Load base snapshot
python main.py load-base --zip /path/to/zone-2025-11-08.zip --date 2025-11-08

# 5. Load daily snapshot
python main.py load-daily --zip /path/to/zone-2025-11-09.zip --date 2025-11-09
```

## CLI Commands

### `init-db`
Initialize database schema (tables and indexes).

```bash
python main.py init-db
```

### `load-base`
Load initial base snapshot.

```bash
python main.py load-base --zip <path-to-zip> --date <YYYY-MM-DD>
```

### `load-daily`
Load daily snapshot and compute diff.

```bash
python main.py load-daily --zip <path-to-zip> --date <YYYY-MM-DD>
```

### `generate-test-file`
Generate fake zone file for testing.

```bash
python main.py generate-test-file --path test.zip --count 10000
```

### `test-base`
Run base load test with synthetic data.

```bash
python main.py test-base
```

### `test-daily`
Run daily diff test with synthetic data.

```bash
python main.py test-daily
```

## Example Queries

See [QUERIES.sql](QUERIES.sql) for comprehensive examples.

```sql
-- How many domains start with "ab"?
SELECT COUNT(*) FROM com_domains WHERE prefix2 = 'ab';

-- How many 5-letter domains?
SELECT COUNT(*) FROM com_domains WHERE length = 5;

-- Daily added domains with "ai" prefix, length 5-8
SELECT COUNT(*) FROM domain_changes
WHERE change_date = '2025-11-12'
  AND change_type = 1
  AND prefix2 = 'ai'
  AND length BETWEEN 5 AND 8;
```

## Configuration

Configure via `.env` file:

```ini
# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=zonefiles
DB_USER=postgres
DB_PASSWORD=your_password

# Paths
ZONE_ZIP_PATH=C:\Users\Papa\Desktop\ZoneFileZips
OUTPUT_PATH=./output
LOGS_PATH=./logs

# Processing
BATCH_SIZE=10000
LOG_LEVEL=INFO
```

## Output Files

Each daily run produces two text files:

- `output/YYYY-MM-DD/YYYY-MM-DD_added.txt` - One domain per line, sorted
- `output/YYYY-MM-DD/YYYY-MM-DD_dropped.txt` - One domain per line, sorted

## Logging

Logs are written to:
- Console: INFO level, concise format
- File: `logs/zonefile_<command>_<timestamp>.log` - detailed format

## Testing

The system includes built-in test mode:

1. **Generate test data**: Creates synthetic zone files
2. **Test base load**: Verifies base load with 10K domains
3. **Test daily diff**: Verifies diff computation with known changes

```bash
# Run complete test suite
python main.py test-base
python main.py test-daily
```

Expected output shows domain counts, timing, and verification that changes match expectations.

## Design Decisions

### Why delete dropped domains from com_domains?
We keep `com_domains` as a "current snapshot only" table for:
- Simpler queries (no need to filter by date)
- Better performance (smaller table, more cache-friendly)
- Historical data is preserved in `domain_changes`

### Why use SMALLINT for change_type?
- 1 = added, 2 = dropped
- Smaller storage than TEXT
- Faster comparisons and joins
- Easy to extend (3 = modified, etc.)

### Why stream from ZIP?
- No need to extract 25GB files to disk
- Saves disk space and I/O
- Python's zipfile module handles decompression efficiently

### Why batch inserts?
- Balance between memory and database round-trips
- 10K batch size is a good sweet spot
- Can be tuned via `BATCH_SIZE` config

## Troubleshooting

### "Database connection failed"
- Check PostgreSQL is running
- Verify credentials in `.env`
- Test connection: `psql -h localhost -U postgres -d zonefiles`

### "Snapshot already loaded"
- System is idempotent by design
- Check `load_stats` table to see previous runs
- Delete row from `load_stats` if you need to re-run

### Slow performance
- Ensure indexes are created (`init-db`)
- Check `BATCH_SIZE` (try 5000-20000)
- Monitor disk I/O (SSD recommended)
- Check PostgreSQL configuration (shared_buffers, work_mem)

### Out of memory
- System uses streaming - shouldn't happen
- Check for unclosed database connections
- Reduce `BATCH_SIZE`

## Future Enhancements

Potential additions for future versions:
- Parallel processing of multiple files
- Incremental backup/restore
- Web-based GUI (separate project)
- Real-time monitoring dashboard
- Machine learning pattern detection
- Domain valuation scoring
- Automated daily downloads from CZDS

## License

This project is designed for personal domain investment research.

## Author

Created for domain investment portfolio analysis.
