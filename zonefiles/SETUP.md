# Zone File Backend - Setup Guide

Complete step-by-step instructions for setting up the Zone File Backend system on Windows 11.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Install PostgreSQL](#install-postgresql)
3. [Install Python Dependencies](#install-python-dependencies)
4. [Configure the Application](#configure-the-application)
5. [Initialize the Database](#initialize-the-database)
6. [Verify Installation](#verify-installation)
7. [Load Your First Snapshot](#load-your-first-snapshot)
8. [Troubleshooting](#troubleshooting)

---

## Prerequisites

Before you begin, ensure you have:

- **Windows 11** (64-bit)
- **Python 3.11 or higher** installed
  - Download from: https://www.python.org/downloads/
  - During installation, check "Add Python to PATH"
- **PostgreSQL 16** (or 14+)
  - Download from: https://www.postgresql.org/download/windows/
- **64 GB RAM and NVMe SSD** (recommended for best performance)
- **Zone files** from ICANN CZDS in `C:\Users\Papa\Desktop\ZoneFileZips`

---

## Install PostgreSQL

### Step 1: Download PostgreSQL

1. Go to https://www.postgresql.org/download/windows/
2. Download PostgreSQL 16 installer for Windows x86-64
3. Run the installer

### Step 2: Install PostgreSQL

1. Click "Next" through the welcome screens
2. Choose installation directory (default is fine: `C:\Program Files\PostgreSQL\16`)
3. Select components:
   - ✓ PostgreSQL Server
   - ✓ pgAdmin 4 (GUI tool)
   - ✓ Command Line Tools
   - ✓ Stack Builder (optional)
4. Choose data directory (default: `C:\Program Files\PostgreSQL\16\data`)
5. **Set a password for the postgres superuser** (remember this!)
6. Set port: **5432** (default)
7. Set locale: **Default locale**
8. Click "Next" and install

### Step 3: Verify PostgreSQL Installation

Open Command Prompt and test:

```cmd
psql --version
```

You should see: `psql (PostgreSQL) 16.x`

### Step 4: Create Database

1. Open **pgAdmin 4** (from Start Menu)
2. Connect to PostgreSQL (enter your password)
3. Right-click "Databases" → "Create" → "Database..."
4. Database name: **zonefiles**
5. Owner: **postgres**
6. Click "Save"

**Alternative: Command Line**

```cmd
psql -U postgres
```

Enter password, then:

```sql
CREATE DATABASE zonefiles;
\q
```

---

## Install Python Dependencies

### Step 1: Navigate to Project Directory

Open **Command Prompt** or **PowerShell**:

```cmd
cd C:\Users\Papa\Desktop\zonefiles
```

### Step 2: (Optional) Create Virtual Environment

Recommended to keep dependencies isolated:

```cmd
python -m venv venv
venv\Scripts\activate
```

You should see `(venv)` in your prompt.

### Step 3: Install Dependencies

```cmd
pip install -r requirements.txt
```

This installs:
- `psycopg2-binary` - PostgreSQL adapter
- `tqdm` - Progress bars
- `python-dotenv` - Environment configuration

### Step 4: Verify Installation

```cmd
python -c "import psycopg2; print('psycopg2 installed successfully')"
```

---

## Configure the Application

### Step 1: Create Configuration File

Copy the example configuration:

```cmd
copy .env.example .env
```

### Step 2: Edit `.env` File

Open `.env` in your favorite text editor (Notepad, VS Code, etc.):

```ini
# Database Configuration
DB_HOST=localhost
DB_PORT=5432
DB_NAME=zonefiles
DB_USER=postgres
DB_PASSWORD=YOUR_POSTGRES_PASSWORD_HERE

# Paths (Windows format)
ZONE_ZIP_PATH=C:\Users\Papa\Desktop\ZoneFileZips
OUTPUT_PATH=.\output
LOGS_PATH=.\logs

# Processing Configuration
BATCH_SIZE=10000
LOG_LEVEL=INFO
```

**Important**: Replace `YOUR_POSTGRES_PASSWORD_HERE` with the password you set during PostgreSQL installation.

### Step 3: Verify Paths

Make sure these directories exist:

```cmd
dir C:\Users\Papa\Desktop\ZoneFileZips
```

You should see your zone file ZIPs listed.

---

## Initialize the Database

### Step 1: Create Schema

Run the initialization command:

```cmd
python main.py init-db
```

Expected output:

```
INFO: Logging initialized. Log file: logs\zonefile_init-db_20250116_123456.log
INFO: Initializing database schema...
INFO: Creating com_domains table...
INFO: Creating domain_changes table...
INFO: Creating load_stats table...
INFO: Creating indexes for com_domains...
INFO: Creating indexes for domain_changes...
INFO: Creating indexes for load_stats...
INFO: Database schema initialized successfully!
INFO: Database schema initialized successfully!
```

### Step 2: Verify Tables Created

Using **pgAdmin 4**:

1. Expand **Databases** → **zonefiles** → **Schemas** → **public** → **Tables**
2. You should see:
   - `com_domains`
   - `domain_changes`
   - `load_stats`

**Alternative: Command Line**

```cmd
psql -U postgres -d zonefiles -c "\dt"
```

You should see all three tables listed.

---

## Verify Installation

### Step 1: Run Test Base Load

This creates synthetic data and tests the base load:

```cmd
python main.py test-base
```

Expected output:

```
INFO: Logging initialized...
INFO: ================================================================================
INFO: RUNNING TEST: BASE LOAD
INFO: ================================================================================
INFO: Generating test zone file with 10,000 domains...
INFO: ================================================================================
INFO: Starting BASE LOAD for snapshot date: 2025-01-01
...
INFO: BASE LOAD COMPLETED
INFO: Total domains loaded: 10,000
INFO: Duration: 2s
INFO: Throughput: 5,000 domains/sec
INFO: ================================================================================
```

### Step 2: Run Test Daily Load

This tests the diff computation:

```cmd
python main.py test-daily
```

Expected output:

```
INFO: ================================================================================
INFO: RUNNING TEST: DAILY DIFF
INFO: ================================================================================
INFO: Generating test zone file with changes:
INFO:   Base domains: 10,000
INFO:   Removed: 300
INFO:   Added: 500
INFO:   New total: 10,200
...
INFO: DAILY LOAD COMPLETED
INFO: Domains processed: 10,200
INFO: Added: 500 (expected: 500)
INFO: Dropped: 300 (expected: 300)
INFO:   ✓ Added count matches expected
INFO:   ✓ Dropped count matches expected
INFO: ================================================================================
```

If you see the checkmarks (✓), your installation is working correctly!

---

## Load Your First Snapshot

### Step 1: Identify Your Base File

Locate your earliest zone file, for example:

```
C:\Users\Papa\Desktop\ZoneFileZips\com-zone-2025-11-08.zip
```

### Step 2: Load Base Snapshot

```cmd
python main.py load-base --zip "C:\Users\Papa\Desktop\ZoneFileZips\com-zone-2025-11-08.zip" --date 2025-11-08
```

**Note**: Use quotes around the path if it contains spaces.

Expected output:

```
INFO: ================================================================================
INFO: Starting BASE LOAD for snapshot date: 2025-11-08
INFO: ZIP file: C:\Users\Papa\Desktop\ZoneFileZips\com-zone-2025-11-08.zip
INFO: ================================================================================
INFO: Streaming domains from ZIP (batch size: 10000)...
Loading domains: 100%|████████████| 160M/160M [15:30<00:00, 171K domains/s]
INFO: ================================================================================
INFO: BASE LOAD COMPLETED
INFO: Total domains loaded: 160,234,567
INFO: Duration: 15m 30s
INFO: Throughput: 172,123 domains/sec
INFO: ================================================================================
```

This may take 10-20 minutes depending on your hardware.

### Step 3: Load Next Day's Snapshot

```cmd
python main.py load-daily --zip "C:\Users\Papa\Desktop\ZoneFileZips\com-zone-2025-11-09.zip" --date 2025-11-09
```

Expected output:

```
INFO: ================================================================================
INFO: Starting DAILY LOAD for snapshot date: 2025-11-09
...
INFO: DAILY LOAD COMPLETED
INFO: Domains processed: 160,245,123
INFO: Added: 15,234
INFO: Dropped: 4,678
INFO: Current total: 160,244,889
INFO: Output files:
INFO:   - .\output\2025-11-09\2025-11-09_added.txt
INFO:   - .\output\2025-11-09\2025-11-09_dropped.txt
INFO: ================================================================================
```

### Step 4: View Results

Check the output files:

```cmd
type output\2025-11-09\2025-11-09_added.txt
```

Or open in your text editor.

---

## Querying Your Data

### Using pgAdmin 4

1. Open **pgAdmin 4**
2. Navigate to **zonefiles** database
3. Click **Tools** → **Query Tool**
4. Copy queries from `QUERIES.sql`
5. Execute with **F5** or the Execute button

### Example Queries

**How many domains do I have?**

```sql
SELECT COUNT(*) FROM com_domains;
```

**How many 5-letter domains?**

```sql
SELECT COUNT(*) FROM com_domains WHERE length = 5;
```

**What were yesterday's changes?**

```sql
SELECT
    SUM(CASE WHEN change_type = 1 THEN 1 ELSE 0 END) AS added,
    SUM(CASE WHEN change_type = 2 THEN 1 ELSE 0 END) AS dropped
FROM domain_changes
WHERE change_date = '2025-11-09';
```

See [QUERIES.sql](QUERIES.sql) for many more examples!

---

## Automating Daily Loads

### Option 1: Batch Script

Create `load_daily.bat`:

```batch
@echo off
REM Zone File Daily Loader

cd C:\Users\Papa\Desktop\zonefiles
call venv\Scripts\activate

REM Set today's date (format: YYYY-MM-DD)
for /f "tokens=1-3 delims=/" %%a in ('echo %date%') do (
    set TODAY=%%c-%%a-%%b
)

REM Load today's zone file
python main.py load-daily --zip "C:\Users\Papa\Desktop\ZoneFileZips\com-zone-%TODAY%.zip" --date %TODAY%

pause
```

### Option 2: Windows Task Scheduler

1. Open **Task Scheduler** (Start → search "Task Scheduler")
2. Click **Create Task**
3. Name: "Zone File Daily Load"
4. Trigger: Daily at 2:00 AM (or whenever you download files)
5. Action: **Start a program**
   - Program: `C:\Users\Papa\Desktop\zonefiles\venv\Scripts\python.exe`
   - Arguments: `main.py load-daily --zip "C:\Users\Papa\Desktop\ZoneFileZips\com-zone-$(date).zip" --date $(date)`
   - Start in: `C:\Users\Papa\Desktop\zonefiles`

---

## Troubleshooting

### "psycopg2.OperationalError: could not connect to server"

**Problem**: Can't connect to PostgreSQL

**Solutions**:
1. Verify PostgreSQL is running:
   - Open **Services** (Start → search "Services")
   - Find "postgresql-x64-16"
   - Status should be "Running"
   - If not, right-click → Start

2. Check credentials in `.env`:
   - Ensure `DB_PASSWORD` is correct
   - Try connecting with psql: `psql -U postgres -d zonefiles`

3. Check firewall:
   - PostgreSQL needs port 5432 open

### "FileNotFoundError: ZIP file not found"

**Problem**: Zone file ZIP not found

**Solutions**:
1. Check the path in the command
2. Use full path with quotes: `--zip "C:\Users\Papa\Desktop\ZoneFileZips\filename.zip"`
3. Verify file exists: `dir "C:\Users\Papa\Desktop\ZoneFileZips"`

### "Snapshot already loaded"

**Problem**: Trying to load a snapshot that's already in the database

**Solutions**:
1. This is normal behavior (system is idempotent)
2. Check `load_stats` table to see what's already loaded:
   ```sql
   SELECT * FROM load_stats ORDER BY snapshot_date DESC;
   ```
3. If you need to re-load, delete the entry:
   ```sql
   DELETE FROM load_stats WHERE snapshot_date = '2025-11-09';
   ```
   Then re-run the load command

### Performance Issues

**Problem**: Loading is very slow

**Solutions**:
1. Check disk I/O (use Task Manager)
2. Increase `BATCH_SIZE` in `.env` (try 20000)
3. Tune PostgreSQL:
   - Edit `C:\Program Files\PostgreSQL\16\data\postgresql.conf`
   - Increase `shared_buffers` to 4GB: `shared_buffers = 4GB`
   - Increase `work_mem` to 256MB: `work_mem = 256MB`
   - Restart PostgreSQL service

### Out of Disk Space

**Problem**: PostgreSQL database is growing too large

**Solutions**:
1. Check database size:
   ```sql
   SELECT pg_size_pretty(pg_database_size('zonefiles'));
   ```
2. Domain changes table can grow large - consider archiving old data
3. Use PostgreSQL table partitioning for `domain_changes` (advanced)

---

## Next Steps

1. **Automate Daily Loads**: Set up Task Scheduler to run daily
2. **Explore Queries**: Open `QUERIES.sql` and run example queries
3. **Analyze Patterns**: Look for trends in your domain portfolio
4. **Monitor Performance**: Check logs in `logs/` directory
5. **Backup Database**: Set up regular PostgreSQL backups

## Support

For issues or questions:
1. Check the logs in `logs/` directory
2. Review [README.md](README.md) for architecture details
3. Review [QUERIES.sql](QUERIES.sql) for query examples

## Advanced Configuration

### PostgreSQL Tuning for Large Datasets

Edit `postgresql.conf`:

```ini
# Memory Settings (adjust based on your 64GB RAM)
shared_buffers = 8GB
effective_cache_size = 48GB
maintenance_work_mem = 2GB
work_mem = 256MB

# Checkpoint Settings
checkpoint_completion_target = 0.9
wal_buffers = 16MB
min_wal_size = 1GB
max_wal_size = 4GB

# Parallel Query Settings
max_parallel_workers_per_gather = 4
max_parallel_workers = 8
max_worker_processes = 8
```

After editing, restart PostgreSQL:
- Open **Services**
- Right-click **postgresql-x64-16**
- Click **Restart**

### Enable Query Statistics

Useful for optimizing queries:

```sql
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;
```

Add to `postgresql.conf`:

```ini
shared_preload_libraries = 'pg_stat_statements'
pg_stat_statements.track = all
```

---

## Congratulations!

You now have a fully functional Zone File Backend system. Happy analyzing!
