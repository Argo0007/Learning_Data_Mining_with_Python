# Zone File Monitoring System

A modern desktop GUI application for monitoring and analyzing .com zone file changes with PostgreSQL backend, built with PySide6.

## Features

### Backend Engine
- **PostgreSQL Database**: Efficient storage and indexing of millions of domains
- **Base Load**: Build the "mother snapshot" from initial zone file
- **Daily Diff**: Compute added/dropped domains against base snapshot
- **Batch Processing**: Optimized bulk inserts with configurable batch sizes
- **Progress Tracking**: Real-time progress with ETA calculations
- **Test Mode**: Generate and process ~10K domain test files for validation

### Desktop GUI (PySide6)
- **Modern Interface**: Clean, responsive UI with Fusion style
- **File Selection**: Browse and auto-detect snapshot dates from filenames
- **Mode Controls**: Easy switching between base load and daily diff operations
- **Live Progress**: Progress bar with ETA, line counts, and domain statistics
- **Background Processing**: Non-blocking worker threads prevent UI freezing
- **System Monitoring**: Real-time CPU, RAM, and disk I/O metrics
- **Resource History**: 5-minute rolling averages saved to CSV
- **Operational Log**: Scrollable log view with file mirroring
- **Test Operations**: Built-in test mode with 10K fake domains

## Architecture

### Project Structure

```
zone_monitor/
├── config.py           # Configuration management
├── db.py              # PostgreSQL schema and operations
├── loader.py          # Zone file processing with callbacks
├── test_utils.py      # Test data generation
├── main.py            # CLI interface
├── gui.py             # PySide6 GUI application
├── .env.example       # Example configuration
├── requirements.txt   # Python dependencies
├── logs/
│   ├── operations.log         # Operational history
│   └── resource_history.csv   # System resource metrics
└── output/
    ├── YYYY-MM-DD_added.txt   # Daily added domains
    ├── YYYY-MM-DD_dropped.txt # Daily dropped domains
    └── test/                   # Test outputs

```

### Database Schema

**com_domains**: Stores all unique .com domains
- `id`: Primary key
- `domain`: Unique domain name (indexed)
- `first_seen`: First snapshot date
- `last_seen`: Most recent snapshot date
- `is_active`: Current status (indexed)
- `created_at`: Timestamp

**domain_changes**: Tracks daily changes
- `id`: Primary key
- `snapshot_date`: Date of change (indexed)
- `domain`: Domain name
- `change_type`: 'added' or 'dropped' (indexed)
- `created_at`: Timestamp

**load_stats**: Processing metadata
- `id`: Primary key
- `snapshot_date`: Snapshot date (indexed)
- `load_type`: 'base', 'daily', 'test_base', or 'test_daily'
- `domains_processed`: Total domains in snapshot
- `domains_added`: New domains (daily only)
- `domains_dropped`: Removed domains (daily only)
- `processing_time_seconds`: Execution time
- `file_size_bytes`: Input file size
- `started_at`, `completed_at`: Timestamps
- `status`: 'running', 'completed', or 'failed'

### GUI Components

**MainWindow**
- Tab-based interface (Main / Test)
- File selection with browse dialog
- Mode selection (Base / Daily)
- Date picker with auto-detection
- Progress tracking panel
- Operational log view

**LoadWorker** (QThread)
- Background execution of load operations
- Progress signals (percent, ETA, counters)
- Log message signals
- Completion signals with success status

**ResourceMonitor** (QWidget)
- Live system metrics (every 2 seconds)
- 5-minute rolling averages
- CSV history writer (every 5 minutes)
- Run context tracking (idle / base_YYYY-MM-DD / daily_YYYY-MM-DD)

## Installation

### 1. Install PostgreSQL

```bash
# Ubuntu/Debian
sudo apt-get install postgresql postgresql-contrib

# macOS
brew install postgresql

# Start PostgreSQL service
sudo systemctl start postgresql  # Linux
brew services start postgresql   # macOS
```

### 2. Create Database

```bash
sudo -u postgres psql
CREATE DATABASE zone_monitor;
CREATE USER your_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE zone_monitor TO your_user;
\q
```

### 3. Install Python Dependencies

```bash
cd zone_monitor
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
cp .env.example .env
# Edit .env with your database credentials
nano .env
```

Example `.env`:
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=zone_monitor
DB_USER=your_user
DB_PASSWORD=your_password

INPUT_DIR=./input
OUTPUT_DIR=./output
LOGS_DIR=./logs

BATCH_SIZE=10000
```

### 5. Initialize Database Schema

```bash
python main.py init-db
```

## Usage

### GUI Application (Recommended)

```bash
python gui.py
```

**Main Tab - Production Workflow:**

1. **Select Zone File**: Click "Browse..." and select your .zip file
   - Date will auto-detect from filename (e.g., `com-zone-2025-11-08.zip`)
   - Manually adjust date if needed

2. **Choose Mode**:
   - **Base Load**: For your first/mother snapshot
   - **Daily Load**: For subsequent snapshots (computes diff)

3. **Start Processing**: Click "Start Processing"
   - Watch progress bar with ETA
   - Monitor counters (lines read, unique domains, etc.)
   - View operational log in real-time
   - Check system resources (CPU, RAM, Disk I/O)

4. **Review Results**:
   - Daily diffs output to `output/YYYY-MM-DD_added.txt` and `output/YYYY-MM-DD_dropped.txt`
   - Check `logs/operations.log` for detailed history
   - Review `logs/resource_history.csv` for performance metrics

**Test Tab - Validation:**

1. **Run TEST BASE**: Generate and process 10K fake domains as base snapshot
2. **Run TEST DAILY**: Generate and process 10K fake domains as daily diff
3. Results saved to `output/test/`

### CLI Interface

```bash
# Initialize database
python main.py init-db

# Base load (mother snapshot)
python main.py load-base /path/to/com-zone-2025-11-08.zip --date 2025-11-08

# Daily load + diff
python main.py load-daily /path/to/com-zone-2025-11-09.zip --date 2025-11-09

# Generate test file (10K domains)
python main.py generate-test-file --num-domains 10000

# Run test base load
python main.py test-base

# Run test daily diff
python main.py test-daily
```

## How It Works

### Base Load Process

1. **Extract**: Unzip zone file
2. **Parse**: Read zone file line-by-line
   - Format: `domain.com. IN NS ns1.example.com.`
   - Extract domain name, normalize to lowercase
3. **Deduplicate**: Build set of unique domains
4. **Insert**: Batch insert to `com_domains` table
   - Use `ON CONFLICT` to handle duplicates
   - Mark `is_active = TRUE`
5. **Index**: PostgreSQL automatically maintains indexes
6. **Log**: Record statistics to `load_stats` table

### Daily Diff Process

1. **Load Base**: Retrieve all active domains from database
2. **Parse New**: Extract domains from new zone file
3. **Calculate Diff**:
   - Added = New domains - Existing domains
   - Dropped = Existing domains - New domains
4. **Update Database**:
   - Insert new domains
   - Mark dropped domains as `is_active = FALSE`
   - Record changes in `domain_changes` table
5. **Output Files**: Write `YYYY-MM-DD_added.txt` and `YYYY-MM-DD_dropped.txt`
6. **Log**: Update statistics

### Progress Tracking

**ProgressTracker** class:
- Tracks bytes processed vs. total file size
- Maintains rolling speed samples (last 10)
- Calculates smoothed ETA using average speed
- Reports percent, ETA, line counts, unique domains

**GUI Updates**:
- Worker emits `progress_changed` signal every ~5000 lines or 1 second
- MainWindow updates progress bar, labels, and counters
- ETA formatted as "Xh Ym" or "Ym Xs" or "Xs"

### System Monitoring

**Live Metrics** (updated every 2 seconds):
- RAM: `psutil.virtual_memory()` → used/total GB
- CPU: `psutil.cpu_percent()` → percentage
- Disk I/O: `psutil.disk_io_counters()` → MB/s read/write (delta calculation)

**5-Minute History** (written every 5 minutes to CSV):
```csv
Timestamp,Run Context,Avg CPU %,Avg RAM GB,Total RAM GB,Avg Disk Read MB/s,Avg Disk Write MB/s
2025-11-08 12:05:00,base_2025-11-08,45.23,22.50,64.00,120.45,80.32
2025-11-08 12:10:00,base_2025-11-08,48.67,23.10,64.00,115.20,75.80
...
```

### Operational Logging

**Chronicle Format**:
```
2025-11-08 12:03:15: Base load started for com-zone-2025-11-08.zip
2025-11-08 12:03:15: File size: 2.45 GB
2025-11-08 12:03:15: Extracting zone.txt...
2025-11-08 12:03:16: Starting zone file parsing...
2025-11-08 12:05:20: Parsing complete: 10,000,000 unique domains from 10,500,000 lines
2025-11-08 12:05:20: Deduplication complete: 10,000,000 unique domains
2025-11-08 12:05:20: Inserting domains into database...
2025-11-08 12:20:45: Inserted 5,000,000 domains so far...
2025-11-08 12:35:10: Estimating index size and time...
2025-11-08 12:35:10: Indexing plan: estimated 15 min, expected size ~12.0 GB
2025-11-08 12:35:11: Indexing complete: actual 0 min, final index size 1.20 GB
2025-11-08 12:35:11: Base load completed: 10,000,000 domains in 31m 56s
```

Messages are:
- Displayed in GUI log view (auto-scrolling)
- Written to `logs/operations.log`
- Include timestamps in `YYYY-MM-DD HH:MM:SS` format

## Performance

**Expected Processing**:
- ~1-5 million lines/minute (depends on hardware)
- RAM usage scales with unique domain count
- Disk I/O is bottleneck during bulk inserts

**Optimizations**:
- Batch inserts (configurable `BATCH_SIZE`)
- Connection pooling (single connection per operation)
- `execute_values` for efficient bulk operations
- B-tree indexes on frequently queried columns

**Monitoring**:
- Watch `logs/resource_history.csv` for patterns
- Compare estimated vs. actual indexing times
- Track processing_time_seconds in `load_stats` table

## Troubleshooting

### Database Connection Errors

```
ERROR: could not connect to server
```

**Solutions**:
- Check PostgreSQL is running: `sudo systemctl status postgresql`
- Verify `.env` credentials match database
- Test connection: `psql -U your_user -d zone_monitor -h localhost`

### GUI Doesn't Start

```
ModuleNotFoundError: No module named 'PySide6'
```

**Solutions**:
- Install dependencies: `pip install -r requirements.txt`
- Use virtual environment: `python -m venv venv && source venv/bin/activate`

### Processing Hangs/Freezes

- GUI uses background threads, should never freeze
- Check `logs/operations.log` for error messages
- Monitor system resources (may be I/O bound)
- Try test mode first: smaller dataset for validation

### Memory Issues

```
MemoryError: Unable to allocate array
```

**Solutions**:
- Reduce `BATCH_SIZE` in `.env`
- Process in smaller chunks
- Close other applications
- Consider streaming approach for very large files (>10GB)

## Development

### Backend Callbacks

Functions in `loader.py` accept optional callbacks:

```python
def run_base_load(
    zip_path: str,
    snapshot_date: date,
    progress_callback: Optional[Callable[[Dict], None]] = None,
    log_callback: Optional[Callable[[str], None]] = None
) -> bool:
```

**progress_callback** receives dict with:
- `percent`: 0-100
- `eta_seconds`: Estimated time remaining
- `lines_processed`: Total lines read
- `unique_domains`: Unique domains found
- `bytes_processed`, `total_bytes`: For tracking
- `stage`: Optional current stage description

**log_callback** receives formatted string messages

### Extending the GUI

**Add new tabs**:
```python
new_tab = QWidget()
# ... configure new_tab ...
self.tab_widget.addTab(new_tab, "Tab Name")
```

**Add new metrics**:
```python
# In ResourceMonitor.update_metrics()
new_metric = get_new_metric()
self.new_metric_label.setText(f"Metric: {new_metric}")
```

**Custom worker operations**:
```python
class CustomWorker(QThread):
    progress_changed = Signal(dict)
    log_message = Signal(str)
    finished = Signal(bool)

    def run(self):
        # Your custom logic here
        self.progress_changed.emit({'percent': 50})
        self.log_message.emit("Custom message")
        self.finished.emit(True)
```

## License

This project is released under the MIT License.

## Support

For issues, questions, or contributions, please check the repository documentation or contact the maintainer.
