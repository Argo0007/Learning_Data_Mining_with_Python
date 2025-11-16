# GUI Design Document

## Overview

The Zone File Monitoring System GUI is built with **PySide6** (Qt for Python) and follows modern desktop application design principles with:

- Responsive, non-blocking UI using worker threads
- Real-time progress tracking and system monitoring
- Clean separation of concerns (UI / Business Logic / Data)
- Comprehensive logging and history tracking

## Architecture

### Component Hierarchy

```
QApplication
└── MainWindow (QMainWindow)
    ├── Central Widget (QWidget)
    │   ├── Left Panel (QVBoxLayout)
    │   │   ├── Tab Widget (QTabWidget)
    │   │   │   ├── Main Tab (Production operations)
    │   │   │   │   ├── File Selection Group
    │   │   │   │   ├── Mode Selection Group
    │   │   │   │   ├── Date Selection Group
    │   │   │   │   └── Start Button
    │   │   │   └── Test Tab (Test operations)
    │   │   │       ├── Test Description
    │   │   │       ├── Test Base Button
    │   │   │       └── Test Daily Button
    │   │   ├── Progress Group
    │   │   │   ├── Progress Bar
    │   │   │   ├── Progress Label (% + ETA)
    │   │   │   └── Counters Grid
    │   │   └── Log Group
    │   │       └── Log View (QTextEdit)
    │   └── Right Panel (ResourceMonitor widget)
    │       ├── Title Label
    │       ├── RAM Label
    │       ├── CPU Label
    │       ├── Disk Read Label
    │       └── Disk Write Label
    └── Status Bar

Background Workers:
├── LoadWorker (QThread) - for base/daily/test operations
└── QTimers in ResourceMonitor - for periodic updates
```

### Threading Model

**Main Thread (GUI)**:
- Handles all UI updates and user interactions
- Responds to signals from worker threads
- Never performs blocking I/O or heavy computation

**LoadWorker Thread**:
- Executes long-running zone file processing
- Emits signals for:
  - `progress_changed(dict)`: Progress updates
  - `log_message(str)`: Log entries
  - `finished(bool)`: Completion status
- Can be stopped gracefully via `stop()` method

**Timer-based Updates**:
- Resource metrics: Every 2 seconds
- History CSV write: Every 5 minutes
- Both run on main thread (fast operations)

### Signal/Slot Connections

```python
# Worker → MainWindow
worker.progress_changed → window.update_progress
worker.log_message → window.append_log
worker.finished → window.processing_finished

# UI Controls → Actions
start_button.clicked → window.start_processing
browse_button.clicked → window.browse_file
test_base_button.clicked → window.run_test_base
test_daily_button.clicked → window.run_test_daily

# Timers → ResourceMonitor
metrics_timer.timeout → monitor.update_metrics
history_timer.timeout → monitor.write_history
```

## Layout Design

### Main Window (1200x800 pixels)

**Left Panel (75% width)**:
- Primary controls and feedback
- Vertically stacked sections
- Scrollable log view at bottom

**Right Panel (25% width)**:
- System resource monitoring
- Always visible
- Updates independently

### Color Scheme & Style

- **Theme**: Fusion (Qt's modern cross-platform style)
- **Progress Bar**: Default blue with gradient
- **Buttons**: Standard height (40px for main actions)
- **Fonts**:
  - Default system font for most text
  - Bold for group titles and section headers
- **Spacing**: Consistent margins and padding using Qt layouts

## Detailed Component Descriptions

### 1. File Selection Group (QGroupBox)

**Purpose**: Choose zone file for processing

**Components**:
- `QLineEdit` (read-only): Display selected file path
- `QPushButton` ("Browse..."): Open file dialog

**Features**:
- Auto-detects date from filename (regex: `\d{4}-\d{2}-\d{2}`)
- Supports .zip files
- Remembers last directory (via QFileDialog)

**Layout**: Horizontal (stretch input, fixed button)

### 2. Mode Selection Group (QGroupBox)

**Purpose**: Choose between base load and daily diff

**Components**:
- `QRadioButton` ("Base Load (Mother Snapshot)")
- `QRadioButton` ("Daily Load + Diff")
- `QButtonGroup` (logical grouping)

**Default**: Base Load selected

**Layout**: Vertical

### 3. Date Selection Group (QGroupBox)

**Purpose**: Set snapshot date

**Components**:
- `QLabel` ("Date:")
- `QDateEdit`: Calendar-based date picker
  - Format: `yyyy-MM-dd`
  - Default: Today
  - Calendar popup enabled

**Features**:
- Auto-updated when filename contains date
- Manual override always possible

**Layout**: Horizontal

### 4. Tab Widget (QTabWidget)

**Purpose**: Separate production and test workflows

**Tabs**:
1. **Main**: Real zone file processing
2. **Test (10K)**: Quick validation with fake data

**Rationale**: Keeps test operations out of the way but easily accessible

### 5. Progress Group (QGroupBox)

**Purpose**: Real-time processing feedback

**Components**:
- `QProgressBar`: 0-100% visual indicator
- `QLabel`: "Progress: X% | ETA: ~Xm Ys"
- Counters Grid (QGridLayout, 2x2):
  - Lines read
  - Unique domains
  - Domains inserted
  - Changes (added/dropped)

**Update Frequency**:
- Every ~5000 lines processed
- Or every 1 second (whichever comes first)

**ETA Calculation**:
- Smoothed using rolling 10-sample average
- Based on bytes processed vs. total file size
- Formatted as "Xh Ym", "Ym Xs", or "Xs"

### 6. Operational Log Group (QGroupBox)

**Purpose**: Chronicle of all operations

**Components**:
- `QTextEdit` (read-only, multi-line)
- Auto-scroll to bottom on new messages
- Minimum height: 200 pixels

**Features**:
- Timestamped messages (YYYY-MM-DD HH:MM:SS)
- Mirrored to `logs/operations.log`
- Includes:
  - Start/completion messages
  - File info (size, name)
  - Progress milestones
  - Indexing estimates vs. actuals
  - Error messages with tracebacks

**Sample Output**:
```
2025-11-08 12:03:15: Base load started for com-zone-2025-11-08.zip
2025-11-08 12:03:15: File size: 2.45 GB
2025-11-08 12:05:20: Parsing complete: 10,000,000 unique domains from 10,500,000 lines
2025-11-08 12:35:10: Indexing plan: estimated 15 min, expected size ~12.0 GB
2025-11-08 12:35:11: Indexing complete: actual 0 min, final index size 1.20 GB
2025-11-08 12:35:11: Base load completed: 10,000,000 domains in 31m 56s
```

### 7. ResourceMonitor Widget

**Purpose**: Live system metrics and history tracking

**Components** (all QLabel):
- Title: "System Resources" (bold)
- RAM: "RAM: X.X GB / Y.Y GB"
- CPU: "CPU: XX.X%"
- Disk Read: "Disk Read: XX.XX MB/s"
- Disk Write: "Disk Write: XX.XX MB/s"

**Update Logic** (every 2 seconds):

```python
# RAM
ram = psutil.virtual_memory()
ram_used_gb = ram.used / (1024**3)
ram_total_gb = ram.total / (1024**3)

# CPU
cpu_percent = psutil.cpu_percent(interval=0.1)

# Disk I/O (delta calculation)
current = psutil.disk_io_counters()
bytes_read_delta = current.read_bytes - previous.read_bytes
time_delta = current_time - previous_time
read_mb_s = (bytes_read_delta / time_delta) / (1024**2)
```

**Rolling Averages**:
- Uses `collections.deque(maxlen=300)` for 5-minute window
- Samples every 2 seconds → 300 samples = 10 minutes
- Written to CSV every 5 minutes

**CSV Format** (`logs/resource_history.csv`):
```csv
Timestamp,Run Context,Avg CPU %,Avg RAM GB,Total RAM GB,Avg Disk Read MB/s,Avg Disk Write MB/s
2025-11-08 12:05:00,base_2025-11-08,45.23,22.50,64.00,120.45,80.32
```

**Run Context**:
- `"idle"`: No processing
- `"base_YYYY-MM-DD"`: During base load
- `"daily_YYYY-MM-DD"`: During daily diff
- `"test_base"`: During test base
- `"test_daily"`: During test daily

### 8. Test Tab

**Purpose**: Quick validation without large files

**Components**:
- `QLabel`: Description
- `QPushButton` ("Run TEST BASE"): Generate + process 10K domains
- `QPushButton` ("Run TEST DAILY"): Generate + diff 10K domains

**Workflow**:
1. Generate fake zone file (~10,000 domains)
2. Compress to ZIP
3. Run base/daily load using same worker mechanism
4. Output to `output/test/` directory

**Benefits**:
- Fast feedback (seconds vs. minutes/hours)
- No external dependencies (generates data)
- Tests full pipeline (generation → parsing → DB → diff → output)

## User Interactions

### Starting a Base Load

1. User clicks "Browse..." → File dialog opens
2. User selects .zip file → Path shown in input field
3. Date auto-detects from filename → Date picker updates
4. User ensures "Base Load" is selected
5. User clicks "Start Processing"
6. GUI:
   - Disables all start buttons
   - Resets progress bar to 0%
   - Clears counters
   - Sets status bar to "Running base load..."
7. Worker thread starts:
   - Emits progress updates → GUI updates bar/labels
   - Emits log messages → GUI appends to log view
   - Completes → GUI re-enables buttons, shows success/error dialog

### Monitoring Progress

- **Progress Bar**: Visual 0-100% indicator
- **Percent + ETA**: Numeric feedback with time estimate
- **Counters**: Detailed statistics (lines, unique domains, etc.)
- **Log View**: Human-readable chronicle
- **System Resources**: Real-time CPU/RAM/Disk usage

### Closing During Processing

1. User clicks window close (X)
2. GUI detects running worker
3. Confirmation dialog: "Processing is still running. Are you sure?"
4. If YES:
   - Worker receives `stop()` signal
   - GUI waits up to 3 seconds for graceful shutdown
   - Window closes
5. If NO:
   - Window stays open
   - Processing continues

## Error Handling

### Database Connection Failure

**On Startup** (`gui.py` main):
```python
try:
    db.init_db()
except Exception as e:
    QMessageBox.critical(None, "Database Error", f"Failed to initialize database:\n{e}")
    return 1
```
- Prevents GUI from opening if DB unavailable
- Shows user-friendly error message
- Exits gracefully

### Processing Errors

**In Worker Thread**:
```python
try:
    success = loader.run_base_load(...)
except Exception as e:
    self._emit_log(f"ERROR: {e}")
    self._emit_log(traceback.format_exc())
    self.finished.emit(False)
```
- Catches all exceptions
- Logs full traceback to operational log
- Emits `finished(False)` → GUI shows error dialog

**In GUI**:
```python
def processing_finished(self, success: bool):
    if success:
        QMessageBox.information(self, "Success", "Processing completed successfully!")
    else:
        QMessageBox.warning(self, "Error", "Processing failed. Check the log for details.")
```

### Invalid File Selection

**Before Starting**:
```python
if not file_path:
    QMessageBox.warning(self, "Error", "Please select a zone file first.")
    return

if not Path(file_path).exists():
    QMessageBox.warning(self, "Error", f"File not found: {file_path}")
    return
```
- Validates before starting worker
- Prevents wasted resources on invalid inputs

## Performance Considerations

### UI Responsiveness

- **All I/O in worker threads**: Main thread never blocks
- **Batched updates**: Progress signals limited to ~1 Hz
- **Efficient text append**: QTextEdit handles large logs well
- **Layout managers**: Qt handles resizing automatically

### Memory Usage

- **Streaming approach**: Zone files read line-by-line (not loaded entirely)
- **Deduplication**: Using Python `set` (hash-based, efficient)
- **Batch inserts**: Configurable batch size (default 10,000)
- **Resource samples**: Fixed-size deque (300 samples max)

### Database Efficiency

- **Bulk operations**: `execute_values` for multi-row inserts
- **Indexes**: Pre-created on domain, active status, dates
- **Single connection**: One connection per worker (no pooling needed)
- **ON CONFLICT**: Handles duplicates in single query

## Accessibility

- **Keyboard Navigation**: All controls accessible via Tab
- **Clear Labels**: All inputs have descriptive labels
- **Status Feedback**: Multiple forms (bar, text, counters, log)
- **Error Messages**: User-friendly dialogs, not just console output

## Future Enhancements

Potential improvements not in current version:

1. **Pause/Resume**: Allow pausing long operations
2. **Multi-file Queue**: Process multiple files sequentially
3. **Charts**: Visualize domain growth over time (matplotlib integration)
4. **Database Viewer**: Browse domains directly in GUI
5. **Export**: Export diff results in different formats (JSON, CSV)
6. **Themes**: Dark mode toggle
7. **Settings Panel**: Edit config values without .env file
8. **Network Mode**: Connect to remote PostgreSQL servers
9. **Notifications**: Desktop notifications on completion
10. **Progress History**: Track and display past load times/stats

## Testing the GUI

### Manual Testing Checklist

- [ ] File selection dialog opens and closes
- [ ] Date auto-detects from filename
- [ ] Mode selection toggles correctly
- [ ] Start button disables during processing
- [ ] Progress bar updates smoothly
- [ ] ETA calculation shows reasonable values
- [ ] Counters increment correctly
- [ ] Log messages appear in real-time
- [ ] System resources update every 2 seconds
- [ ] Resource history CSV created after 5 minutes
- [ ] Operations log file mirrors GUI log
- [ ] Test mode generates and processes files
- [ ] Success/error dialogs appear on completion
- [ ] Close confirmation works during processing
- [ ] Window resizes properly
- [ ] All text is readable (no truncation)

### Automated Testing (Future)

Could add pytest tests for:
- Worker signal emissions
- Progress calculations (ProgressTracker)
- Resource metric parsing
- CSV/log file writing
- Mock database operations

## Conclusion

The GUI design prioritizes:

1. **User Experience**: Clear, responsive, informative
2. **Reliability**: Robust error handling, graceful shutdowns
3. **Performance**: Non-blocking, efficient resource usage
4. **Maintainability**: Clean separation of concerns, extensible architecture

The modular design allows easy addition of features without major refactoring. The worker-based threading ensures the GUI remains responsive even during heavy processing, providing a professional desktop application experience.
