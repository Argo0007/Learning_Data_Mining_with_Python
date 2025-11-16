"""
Modern PySide6 GUI for Zone File Monitoring System.

Features:
- File selection with mode controls (base/daily)
- Progress tracking with ETA
- Background worker threads
- System resource monitoring (CPU, RAM, Disk I/O)
- Operational log view
- 5-minute resource history tracking
"""
import sys
import os
import re
import csv
import time
from datetime import datetime, date
from pathlib import Path
from collections import deque
from typing import Optional, Dict

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QTextEdit, QProgressBar,
    QFileDialog, QRadioButton, QButtonGroup, QDateEdit, QTabWidget,
    QGroupBox, QGridLayout, QStatusBar, QMessageBox
)
from PySide6.QtCore import QThread, Signal, QTimer, QDate, Slot
from PySide6.QtGui import QFont

import psutil

import config
import db
import loader
import test_utils


# ============================================================================
# Worker Thread for Background Processing
# ============================================================================

class LoadWorker(QThread):
    """Worker thread for running base/daily/test loads in background."""

    # Signals
    progress_changed = Signal(dict)  # Emits progress stats
    log_message = Signal(str)  # Emits log messages
    finished = Signal(bool)  # Emits success status

    def __init__(self, mode: str, zip_path: str = None, snapshot_date: date = None):
        """
        Initialize worker.

        Args:
            mode: 'base', 'daily', 'test_base', or 'test_daily'
            zip_path: Path to ZIP file (for base/daily modes)
            snapshot_date: Date of snapshot (for base/daily modes)
        """
        super().__init__()
        self.mode = mode
        self.zip_path = zip_path
        self.snapshot_date = snapshot_date
        self._is_running = True

    def run(self):
        """Execute the load operation."""
        try:
            if self.mode == 'base':
                success = loader.run_base_load(
                    self.zip_path,
                    self.snapshot_date,
                    progress_callback=self._emit_progress,
                    log_callback=self._emit_log
                )
            elif self.mode == 'daily':
                success = loader.run_daily_load(
                    self.zip_path,
                    self.snapshot_date,
                    progress_callback=self._emit_progress,
                    log_callback=self._emit_log
                )
            elif self.mode == 'test_base':
                success = test_utils.run_test_base(
                    progress_callback=self._emit_progress,
                    log_callback=self._emit_log
                )
            elif self.mode == 'test_daily':
                success = test_utils.run_test_daily(
                    progress_callback=self._emit_progress,
                    log_callback=self._emit_log
                )
            else:
                success = False

            self.finished.emit(success)

        except Exception as e:
            self._emit_log(f"ERROR: Worker thread failed: {e}")
            import traceback
            self._emit_log(traceback.format_exc())
            self.finished.emit(False)

    def _emit_progress(self, stats: Dict):
        """Emit progress signal."""
        if self._is_running:
            self.progress_changed.emit(stats)

    def _emit_log(self, message: str):
        """Emit log message signal."""
        if self._is_running:
            self.log_message.emit(message)

    def stop(self):
        """Stop the worker (graceful)."""
        self._is_running = False


# ============================================================================
# System Resource Monitor
# ============================================================================

class ResourceMonitor(QWidget):
    """Widget for displaying system resource usage."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

        # Resource tracking
        self.last_disk_io = psutil.disk_io_counters()
        self.last_disk_time = time.time()

        # 5-minute rolling averages
        self.cpu_samples = deque(maxlen=300)  # 5 min at 1 sec intervals
        self.ram_samples = deque(maxlen=300)
        self.disk_read_samples = deque(maxlen=300)
        self.disk_write_samples = deque(maxlen=300)

        # Current run context
        self.current_run_label = "idle"

        # Start update timer (every 2 seconds)
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_metrics)
        self.timer.start(2000)

        # Start 5-minute history writer (every 5 minutes)
        self.history_timer = QTimer()
        self.history_timer.timeout.connect(self.write_history)
        self.history_timer.start(5 * 60 * 1000)  # 5 minutes

        # Initialize CSV file
        self._init_history_csv()

    def init_ui(self):
        """Initialize UI components."""
        layout = QVBoxLayout()

        # Title
        title = QLabel("System Resources")
        title_font = QFont()
        title_font.setBold(True)
        title.setFont(title_font)
        layout.addWidget(title)

        # Metrics labels
        self.ram_label = QLabel("RAM: --")
        self.cpu_label = QLabel("CPU: --")
        self.disk_read_label = QLabel("Disk Read: --")
        self.disk_write_label = QLabel("Disk Write: --")

        layout.addWidget(self.ram_label)
        layout.addWidget(self.cpu_label)
        layout.addWidget(self.disk_read_label)
        layout.addWidget(self.disk_write_label)

        layout.addStretch()
        self.setLayout(layout)

    def update_metrics(self):
        """Update resource metrics."""
        # RAM
        ram = psutil.virtual_memory()
        ram_used_gb = ram.used / (1024**3)
        ram_total_gb = ram.total / (1024**3)
        self.ram_label.setText(f"RAM: {ram_used_gb:.1f} GB / {ram_total_gb:.1f} GB")
        self.ram_samples.append(ram_used_gb)

        # CPU
        cpu_percent = psutil.cpu_percent(interval=0.1)
        self.cpu_label.setText(f"CPU: {cpu_percent:.1f}%")
        self.cpu_samples.append(cpu_percent)

        # Disk I/O
        try:
            current_disk_io = psutil.disk_io_counters()
            current_time = time.time()

            time_delta = current_time - self.last_disk_time

            if time_delta > 0 and self.last_disk_io:
                read_bytes = current_disk_io.read_bytes - self.last_disk_io.read_bytes
                write_bytes = current_disk_io.write_bytes - self.last_disk_io.write_bytes

                read_mb_s = (read_bytes / time_delta) / (1024**2)
                write_mb_s = (write_bytes / time_delta) / (1024**2)

                self.disk_read_label.setText(f"Disk Read: {read_mb_s:.2f} MB/s")
                self.disk_write_label.setText(f"Disk Write: {write_mb_s:.2f} MB/s")

                self.disk_read_samples.append(read_mb_s)
                self.disk_write_samples.append(write_mb_s)

            self.last_disk_io = current_disk_io
            self.last_disk_time = current_time

        except Exception as e:
            self.disk_read_label.setText("Disk Read: N/A")
            self.disk_write_label.setText("Disk Write: N/A")

    def set_run_context(self, label: str):
        """Set current run context for history tracking."""
        self.current_run_label = label

    def _init_history_csv(self):
        """Initialize resource history CSV file."""
        csv_path = config.RESOURCE_HISTORY_CSV

        # Create header if file doesn't exist
        if not csv_path.exists():
            with open(csv_path, 'w', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([
                    'Timestamp',
                    'Run Context',
                    'Avg CPU %',
                    'Avg RAM GB',
                    'Total RAM GB',
                    'Avg Disk Read MB/s',
                    'Avg Disk Write MB/s'
                ])

    def write_history(self):
        """Write 5-minute average to CSV."""
        if not self.cpu_samples:
            return

        # Calculate averages
        avg_cpu = sum(self.cpu_samples) / len(self.cpu_samples)
        avg_ram = sum(self.ram_samples) / len(self.ram_samples)
        avg_disk_read = sum(self.disk_read_samples) / len(self.disk_read_samples) if self.disk_read_samples else 0
        avg_disk_write = sum(self.disk_write_samples) / len(self.disk_write_samples) if self.disk_write_samples else 0

        total_ram = psutil.virtual_memory().total / (1024**3)

        # Write to CSV
        csv_path = config.RESOURCE_HISTORY_CSV
        with open(csv_path, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                self.current_run_label,
                f"{avg_cpu:.2f}",
                f"{avg_ram:.2f}",
                f"{total_ram:.2f}",
                f"{avg_disk_read:.2f}",
                f"{avg_disk_write:.2f}"
            ])


# ============================================================================
# Main Window
# ============================================================================

class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.worker = None
        self.init_ui()

        # Initialize operational log file
        self._init_operations_log()

    def init_ui(self):
        """Initialize UI components."""
        self.setWindowTitle("Zone File Monitoring System")
        self.setGeometry(100, 100, 1200, 800)

        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # Main layout
        main_layout = QHBoxLayout()

        # Left panel (controls + progress + log)
        left_panel = QVBoxLayout()

        # Tab widget for Main and Test modes
        self.tab_widget = QTabWidget()

        # Main tab
        main_tab = QWidget()
        main_tab_layout = QVBoxLayout()

        # File selection group
        file_group = self._create_file_selection_group()
        main_tab_layout.addWidget(file_group)

        # Mode selection group
        mode_group = self._create_mode_selection_group()
        main_tab_layout.addWidget(mode_group)

        # Date selection group
        date_group = self._create_date_selection_group()
        main_tab_layout.addWidget(date_group)

        # Start button
        self.start_button = QPushButton("Start Processing")
        self.start_button.clicked.connect(self.start_processing)
        self.start_button.setMinimumHeight(40)
        main_tab_layout.addWidget(self.start_button)

        main_tab_layout.addStretch()
        main_tab.setLayout(main_tab_layout)

        # Test tab
        test_tab = self._create_test_tab()

        self.tab_widget.addTab(main_tab, "Main")
        self.tab_widget.addTab(test_tab, "Test (10K)")

        left_panel.addWidget(self.tab_widget)

        # Progress section
        progress_group = self._create_progress_group()
        left_panel.addWidget(progress_group)

        # Log view
        log_group = self._create_log_group()
        left_panel.addWidget(log_group)

        main_layout.addLayout(left_panel, stretch=3)

        # Right panel (resource monitor)
        self.resource_monitor = ResourceMonitor()
        main_layout.addWidget(self.resource_monitor, stretch=1)

        central_widget.setLayout(main_layout)

        # Status bar
        self.statusBar().showMessage("Ready")

    def _create_file_selection_group(self):
        """Create file selection group."""
        group = QGroupBox("Zone File Selection")
        layout = QHBoxLayout()

        self.file_path_input = QLineEdit()
        self.file_path_input.setPlaceholderText("Select a ZIP file...")
        self.file_path_input.setReadOnly(True)
        self.file_path_input.textChanged.connect(self._auto_detect_date)

        browse_button = QPushButton("Browse...")
        browse_button.clicked.connect(self.browse_file)

        layout.addWidget(self.file_path_input)
        layout.addWidget(browse_button)

        group.setLayout(layout)
        return group

    def _create_mode_selection_group(self):
        """Create mode selection group."""
        group = QGroupBox("Processing Mode")
        layout = QVBoxLayout()

        self.mode_group = QButtonGroup()

        self.base_radio = QRadioButton("Base Load (Mother Snapshot)")
        self.daily_radio = QRadioButton("Daily Load + Diff")

        self.mode_group.addButton(self.base_radio, 0)
        self.mode_group.addButton(self.daily_radio, 1)

        self.base_radio.setChecked(True)

        layout.addWidget(self.base_radio)
        layout.addWidget(self.daily_radio)

        group.setLayout(layout)
        return group

    def _create_date_selection_group(self):
        """Create date selection group."""
        group = QGroupBox("Snapshot Date")
        layout = QHBoxLayout()

        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setDisplayFormat("yyyy-MM-dd")

        layout.addWidget(QLabel("Date:"))
        layout.addWidget(self.date_edit)

        group.setLayout(layout)
        return group

    def _create_test_tab(self):
        """Create test tab for 10K test operations."""
        tab = QWidget()
        layout = QVBoxLayout()

        label = QLabel("Run test operations with ~10,000 fake domains")
        layout.addWidget(label)

        self.test_base_button = QPushButton("Run TEST BASE (10K domains)")
        self.test_base_button.clicked.connect(self.run_test_base)
        self.test_base_button.setMinimumHeight(40)

        self.test_daily_button = QPushButton("Run TEST DAILY (10K domains)")
        self.test_daily_button.clicked.connect(self.run_test_daily)
        self.test_daily_button.setMinimumHeight(40)

        layout.addWidget(self.test_base_button)
        layout.addWidget(self.test_daily_button)
        layout.addStretch()

        tab.setLayout(layout)
        return tab

    def _create_progress_group(self):
        """Create progress tracking group."""
        group = QGroupBox("Progress")
        layout = QVBoxLayout()

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        # Progress label (percent + ETA)
        self.progress_label = QLabel("Progress: 0% | ETA: --")
        layout.addWidget(self.progress_label)

        # Counters grid
        counters_layout = QGridLayout()

        self.lines_label = QLabel("Lines read: 0")
        self.unique_label = QLabel("Unique domains: 0")
        self.inserted_label = QLabel("Domains inserted: 0")
        self.changes_label = QLabel("Changes: --")

        counters_layout.addWidget(self.lines_label, 0, 0)
        counters_layout.addWidget(self.unique_label, 0, 1)
        counters_layout.addWidget(self.inserted_label, 1, 0)
        counters_layout.addWidget(self.changes_label, 1, 1)

        layout.addLayout(counters_layout)

        group.setLayout(layout)
        return group

    def _create_log_group(self):
        """Create operational log group."""
        group = QGroupBox("Operational Log")
        layout = QVBoxLayout()

        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMinimumHeight(200)

        layout.addWidget(self.log_view)

        group.setLayout(layout)
        return group

    def browse_file(self):
        """Open file browser to select ZIP file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Zone File",
            str(config.INPUT_DIR),
            "ZIP Files (*.zip);;All Files (*)"
        )

        if file_path:
            self.file_path_input.setText(file_path)

    def _auto_detect_date(self):
        """Auto-detect date from filename."""
        file_path = self.file_path_input.text()
        if not file_path:
            return

        # Try to extract date in YYYY-MM-DD format from filename
        filename = os.path.basename(file_path)
        match = re.search(r'(\d{4})-(\d{2})-(\d{2})', filename)

        if match:
            year, month, day = match.groups()
            detected_date = QDate(int(year), int(month), int(day))
            self.date_edit.setDate(detected_date)

    def start_processing(self):
        """Start base or daily processing."""
        # Validate inputs
        file_path = self.file_path_input.text()
        if not file_path:
            QMessageBox.warning(self, "Error", "Please select a zone file first.")
            return

        if not Path(file_path).exists():
            QMessageBox.warning(self, "Error", f"File not found: {file_path}")
            return

        # Get mode
        if self.base_radio.isChecked():
            mode = 'base'
        else:
            mode = 'daily'

        # Get date
        q_date = self.date_edit.date()
        snapshot_date = date(q_date.year(), q_date.month(), q_date.day())

        # Set run context
        context_label = f"{mode}_{snapshot_date}"
        self.resource_monitor.set_run_context(context_label)

        # Disable controls
        self._set_controls_enabled(False)

        # Reset progress
        self.progress_bar.setValue(0)
        self.progress_label.setText("Progress: 0% | ETA: --")
        self.lines_label.setText("Lines read: 0")
        self.unique_label.setText("Unique domains: 0")

        # Start worker
        self.worker = LoadWorker(mode, file_path, snapshot_date)
        self.worker.progress_changed.connect(self.update_progress)
        self.worker.log_message.connect(self.append_log)
        self.worker.finished.connect(self.processing_finished)
        self.worker.start()

        self.statusBar().showMessage(f"Running {mode} load...")

    def run_test_base(self):
        """Run test base load."""
        self.resource_monitor.set_run_context("test_base")
        self._set_controls_enabled(False)

        self.worker = LoadWorker('test_base')
        self.worker.progress_changed.connect(self.update_progress)
        self.worker.log_message.connect(self.append_log)
        self.worker.finished.connect(self.processing_finished)
        self.worker.start()

        self.statusBar().showMessage("Running test base load...")

    def run_test_daily(self):
        """Run test daily diff."""
        self.resource_monitor.set_run_context("test_daily")
        self._set_controls_enabled(False)

        self.worker = LoadWorker('test_daily')
        self.worker.progress_changed.connect(self.update_progress)
        self.worker.log_message.connect(self.append_log)
        self.worker.finished.connect(self.processing_finished)
        self.worker.start()

        self.statusBar().showMessage("Running test daily diff...")

    @Slot(dict)
    def update_progress(self, stats: Dict):
        """Update progress display."""
        percent = stats.get('percent', 0)
        eta_seconds = stats.get('eta_seconds', 0)
        lines = stats.get('lines_processed', 0)
        unique = stats.get('unique_domains', 0)

        # Update progress bar
        self.progress_bar.setValue(percent)

        # Update ETA label
        if eta_seconds > 0:
            if eta_seconds < 60:
                eta_str = f"{eta_seconds}s"
            elif eta_seconds < 3600:
                eta_str = f"{eta_seconds // 60}m {eta_seconds % 60}s"
            else:
                hours = eta_seconds // 3600
                minutes = (eta_seconds % 3600) // 60
                eta_str = f"{hours}h {minutes}m"
        else:
            eta_str = "calculating..."

        self.progress_label.setText(f"Progress: {percent}% | ETA: ~{eta_str}")

        # Update counters
        self.lines_label.setText(f"Lines read: {lines:,}")
        self.unique_label.setText(f"Unique domains: {unique:,}")

        # Show stage if available
        stage = stats.get('stage')
        if stage:
            self.statusBar().showMessage(stage)

    @Slot(str)
    def append_log(self, message: str):
        """Append message to log view and file."""
        # Append to GUI
        self.log_view.append(message)

        # Scroll to bottom
        cursor = self.log_view.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.log_view.setTextCursor(cursor)

        # Write to file
        self._write_to_operations_log(message)

    @Slot(bool)
    def processing_finished(self, success: bool):
        """Handle processing completion."""
        self._set_controls_enabled(True)
        self.resource_monitor.set_run_context("idle")

        if success:
            self.statusBar().showMessage("Processing completed successfully!")
            QMessageBox.information(self, "Success", "Processing completed successfully!")
        else:
            self.statusBar().showMessage("Processing failed!")
            QMessageBox.warning(self, "Error", "Processing failed. Check the log for details.")

        self.worker = None

    def _set_controls_enabled(self, enabled: bool):
        """Enable or disable controls."""
        self.start_button.setEnabled(enabled)
        self.test_base_button.setEnabled(enabled)
        self.test_daily_button.setEnabled(enabled)

    def _init_operations_log(self):
        """Initialize operations log file."""
        log_path = config.OPERATIONS_LOG
        if not log_path.exists():
            log_path.parent.mkdir(parents=True, exist_ok=True)
            with open(log_path, 'w') as f:
                f.write(f"=== Zone Monitoring Operations Log ===\n")
                f.write(f"Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

    def _write_to_operations_log(self, message: str):
        """Write message to operations log file."""
        log_path = config.OPERATIONS_LOG
        with open(log_path, 'a') as f:
            f.write(f"{message}\n")

    def closeEvent(self, event):
        """Handle window close event."""
        if self.worker and self.worker.isRunning():
            reply = QMessageBox.question(
                self,
                "Confirm Exit",
                "Processing is still running. Are you sure you want to exit?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if reply == QMessageBox.StandardButton.Yes:
                self.worker.stop()
                self.worker.wait(3000)
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Main application entry point."""
    app = QApplication(sys.argv)

    # Set application style
    app.setStyle('Fusion')

    # Initialize database if needed
    try:
        db.init_db()
    except Exception as e:
        QMessageBox.critical(
            None,
            "Database Error",
            f"Failed to initialize database:\n{e}\n\nPlease check your database configuration."
        )
        return 1

    # Create and show main window
    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
