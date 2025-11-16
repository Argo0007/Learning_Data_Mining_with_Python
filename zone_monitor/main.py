"""CLI interface for zone monitoring system."""
import argparse
import sys
from datetime import datetime, date
from pathlib import Path
import db
import loader
import test_utils


def init_database():
    """Initialize database schema."""
    print("Initializing database...")
    db.init_db(log_callback=print)
    print("Database initialized successfully!")


def load_base(args):
    """Run base load command."""
    zip_path = args.file
    snapshot_date = datetime.strptime(args.date, '%Y-%m-%d').date() if args.date else date.today()

    if not Path(zip_path).exists():
        print(f"ERROR: File not found: {zip_path}")
        return 1

    print(f"Starting base load for {snapshot_date}...")

    def progress_callback(stats):
        """Print progress updates."""
        percent = stats['percent']
        eta = stats.get('eta_seconds', 0)
        lines = stats.get('lines_processed', 0)
        unique = stats.get('unique_domains', 0)

        eta_str = f"{eta//60}m {eta%60}s" if eta > 0 else "calculating..."
        print(f"Progress: {percent}% | ETA: {eta_str} | Lines: {lines:,} | Unique: {unique:,}")

    success = loader.run_base_load(
        zip_path,
        snapshot_date,
        progress_callback=progress_callback,
        log_callback=print
    )

    return 0 if success else 1


def load_daily(args):
    """Run daily diff command."""
    zip_path = args.file
    snapshot_date = datetime.strptime(args.date, '%Y-%m-%d').date() if args.date else date.today()

    if not Path(zip_path).exists():
        print(f"ERROR: File not found: {zip_path}")
        return 1

    print(f"Starting daily diff for {snapshot_date}...")

    def progress_callback(stats):
        """Print progress updates."""
        percent = stats['percent']
        eta = stats.get('eta_seconds', 0)
        lines = stats.get('lines_processed', 0)
        unique = stats.get('unique_domains', 0)

        eta_str = f"{eta//60}m {eta%60}s" if eta > 0 else "calculating..."
        print(f"Progress: {percent}% | ETA: {eta_str} | Lines: {lines:,} | Unique: {unique:,}")

    success = loader.run_daily_load(
        zip_path,
        snapshot_date,
        progress_callback=progress_callback,
        log_callback=print
    )

    return 0 if success else 1


def generate_test(args):
    """Generate test zone file."""
    num_domains = args.num_domains

    print(f"Generating test zone file with {num_domains:,} domains...")
    zip_path = test_utils.generate_test_file_only(
        num_domains=num_domains,
        log_callback=print
    )

    print(f"Test file created: {zip_path}")
    return 0


def test_base_cmd(args):
    """Run test base load."""
    print("Running test base load...")

    def progress_callback(stats):
        """Print progress updates."""
        percent = stats['percent']
        lines = stats.get('lines_processed', 0)
        unique = stats.get('unique_domains', 0)
        print(f"Progress: {percent}% | Lines: {lines:,} | Unique: {unique:,}")

    success = test_utils.run_test_base(
        progress_callback=progress_callback,
        log_callback=print
    )

    return 0 if success else 1


def test_daily_cmd(args):
    """Run test daily diff."""
    print("Running test daily diff...")

    def progress_callback(stats):
        """Print progress updates."""
        percent = stats['percent']
        lines = stats.get('lines_processed', 0)
        unique = stats.get('unique_domains', 0)
        print(f"Progress: {percent}% | Lines: {lines:,} | Unique: {unique:,}")

    success = test_utils.run_test_daily(
        progress_callback=progress_callback,
        log_callback=print
    )

    return 0 if success else 1


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Zone File Monitoring System',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    subparsers = parser.add_subparsers(dest='command', help='Available commands')

    # Init database command
    parser_init = subparsers.add_parser('init-db', help='Initialize database schema')
    parser_init.set_defaults(func=lambda args: (init_database(), 0)[1])

    # Load base command
    parser_base = subparsers.add_parser('load-base', help='Load base snapshot (mother)')
    parser_base.add_argument('file', help='Path to zone file (ZIP)')
    parser_base.add_argument('--date', help='Snapshot date (YYYY-MM-DD)', default=None)
    parser_base.set_defaults(func=load_base)

    # Load daily command
    parser_daily = subparsers.add_parser('load-daily', help='Load daily snapshot and compute diff')
    parser_daily.add_argument('file', help='Path to zone file (ZIP)')
    parser_daily.add_argument('--date', help='Snapshot date (YYYY-MM-DD)', default=None)
    parser_daily.set_defaults(func=load_daily)

    # Generate test file
    parser_gen = subparsers.add_parser('generate-test-file', help='Generate test zone file')
    parser_gen.add_argument('--num-domains', type=int, default=10000, help='Number of domains')
    parser_gen.set_defaults(func=generate_test)

    # Test base
    parser_test_base = subparsers.add_parser('test-base', help='Run test base load (10K domains)')
    parser_test_base.set_defaults(func=test_base_cmd)

    # Test daily
    parser_test_daily = subparsers.add_parser('test-daily', help='Run test daily diff (10K domains)')
    parser_test_daily.set_defaults(func=test_daily_cmd)

    # Parse arguments
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Execute command
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
