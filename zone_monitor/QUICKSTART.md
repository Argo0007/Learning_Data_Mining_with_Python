# Quick Start Guide

Get up and running with the Zone File Monitoring System in 5 minutes.

## Prerequisites

- Python 3.8+
- PostgreSQL 12+
- 2GB+ RAM (for small test files)

## Installation Steps

### 1. Install PostgreSQL

**Ubuntu/Debian:**
```bash
sudo apt-get update
sudo apt-get install postgresql postgresql-contrib
sudo systemctl start postgresql
```

**macOS:**
```bash
brew install postgresql
brew services start postgresql
```

**Windows:**
Download from https://www.postgresql.org/download/windows/

### 2. Create Database

```bash
# Access PostgreSQL
sudo -u postgres psql

# In PostgreSQL prompt:
CREATE DATABASE zone_monitor;
CREATE USER zone_user WITH PASSWORD 'zone_pass123';
GRANT ALL PRIVILEGES ON DATABASE zone_monitor TO zone_user;
\q
```

### 3. Setup Python Environment

```bash
cd zone_monitor

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 4. Configure Application

```bash
# Copy example config
cp .env.example .env

# Edit configuration
nano .env  # Or use your preferred editor
```

Update `.env`:
```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=zone_monitor
DB_USER=zone_user
DB_PASSWORD=zone_pass123

INPUT_DIR=./input
OUTPUT_DIR=./output
LOGS_DIR=./logs

BATCH_SIZE=10000
```

### 5. Initialize Database

```bash
python main.py init-db
```

Expected output:
```
Initializing database...
Creating database schema...
Creating indexes...
Database schema initialized successfully
Database initialized successfully!
```

### 6. Run GUI

```bash
python gui.py
```

The GUI window should open!

## First Test Run

### Option 1: Test Mode (Easiest)

1. In the GUI, switch to the **Test (10K)** tab
2. Click **"Run TEST BASE (10K domains)"**
3. Watch the progress bar and log
4. After completion, click **"Run TEST DAILY (10K domains)"**
5. Check `output/test/` for result files

### Option 2: Real Zone File

1. Download a .com zone file (or use your own .zip file)
2. In the GUI **Main** tab:
   - Click **"Browse..."** and select your .zip file
   - Date should auto-detect from filename
   - Select **"Base Load (Mother Snapshot)"**
   - Click **"Start Processing"**
3. Monitor progress:
   - Progress bar with ETA
   - Lines read, unique domains
   - System resources (RAM, CPU, Disk I/O)
   - Operational log
4. After base load completes, run a daily diff:
   - Select a newer zone file
   - Choose **"Daily Load + Diff"**
   - Click **"Start Processing"**
5. Check results in `output/YYYY-MM-DD_added.txt` and `output/YYYY-MM-DD_dropped.txt`

## CLI Alternative

If you prefer command-line:

```bash
# Test with generated data
python main.py test-base
python main.py test-daily

# Real zone files
python main.py load-base /path/to/com-zone-2025-11-08.zip --date 2025-11-08
python main.py load-daily /path/to/com-zone-2025-11-09.zip --date 2025-11-09
```

## Verify Installation

Check these files were created:
```
logs/
├── operations.log         ✓ Operational history
└── resource_history.csv   ✓ System metrics (after 5 min)

output/
├── test/                  ✓ Test results (if you ran test mode)
└── YYYY-MM-DD_*.txt       ✓ Daily diff results
```

## GUI Layout Overview

```
┌─────────────────────────────────────────────────┬──────────────────┐
│ MAIN TAB                                        │ SYSTEM RESOURCES │
│ ┌─────────────────────────────────────────┐    │                  │
│ │ Zone File Selection                     │    │ RAM: X GB / Y GB │
│ │ [Browse...]                             │    │ CPU: XX%         │
│ └─────────────────────────────────────────┘    │ Disk Read: XX MB/s│
│                                                 │ Disk Write: XX MB/s│
│ ┌─────────────────────────────────────────┐    │                  │
│ │ Processing Mode                         │    │                  │
│ │ ○ Base Load (Mother Snapshot)           │    │                  │
│ │ ○ Daily Load + Diff                     │    │                  │
│ └─────────────────────────────────────────┘    │                  │
│                                                 │                  │
│ ┌─────────────────────────────────────────┐    │                  │
│ │ Snapshot Date: [2025-11-08]            │    │                  │
│ └─────────────────────────────────────────┘    │                  │
│                                                 │                  │
│ [ Start Processing ]                            │                  │
│                                                 │                  │
│ ┌─────────────────────────────────────────┐    │                  │
│ │ Progress                                │    │                  │
│ │ [████████░░░░░░░░░░░] 40%              │    │                  │
│ │ Progress: 40% | ETA: ~15m              │    │                  │
│ │ Lines: 5,000,000 | Unique: 4,800,000   │    │                  │
│ └─────────────────────────────────────────┘    │                  │
│                                                 │                  │
│ ┌─────────────────────────────────────────┐    │                  │
│ │ Operational Log                         │    │                  │
│ │ 12:03:15: Base load started...          │    │                  │
│ │ 12:03:15: File size: 2.45 GB            │    │                  │
│ │ 12:05:20: Parsing complete...           │    │                  │
│ └─────────────────────────────────────────┘    │                  │
└─────────────────────────────────────────────────┴──────────────────┘
```

## Common Issues

**"Could not connect to database"**
- Check PostgreSQL is running: `sudo systemctl status postgresql`
- Verify credentials in `.env`

**"No module named 'PySide6'"**
- Install dependencies: `pip install -r requirements.txt`
- Activate virtual environment if using one

**GUI window too small**
- Resize window by dragging edges
- Default size: 1200x800 pixels

## Next Steps

- Read full [README.md](README.md) for detailed documentation
- Check `logs/operations.log` for processing history
- Review `logs/resource_history.csv` for performance metrics
- Explore database using `psql -U zone_user -d zone_monitor`

## Getting Help

- Check logs in `logs/` directory
- Review error messages in GUI operational log
- Ensure PostgreSQL and Python dependencies are properly installed
- Test with small test mode before processing large files

Happy monitoring! 🚀
