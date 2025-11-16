"""
Zone File Backend - Main CLI Entry Point

This is the command-line interface for the .com zone file processing system.

Usage:
    python main.py init-db
    python main.py load-base --zip <path> --date <YYYY-MM-DD>
    python main.py load-daily --zip <path> --date <YYYY-MM-DD>
    python main.py generate-test-file --path <path> --count <N>
    python main.py test-base
    python main.py test-daily
"""

import argparse
import sys
import logging
from pathlib import Path

# Import modules
from utils import setup_logging
from db import Database
from loader import load_base_snapshot
from diff import load_daily_snapshot
from test_utils import generate_test_zone_file, run_test_base, run_test_daily

logger = None  # Will be initialized in main()


def cmd_init_db(args):
    """Initialize database schema."""
    logger.info("Initializing database schema...")

    db = Database()
    try:
        db.connect()
        db.init_schema()
        logger.info("Database schema initialized successfully!")
        return 0
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        return 1
    finally:
        db.close()


def cmd_load_base(args):
    """Load base snapshot from ZIP file."""
    zip_path = Path(args.zip)

    if not zip_path.exists():
        logger.error(f"ZIP file not found: {zip_path}")
        return 1

    try:
        result = load_base_snapshot(zip_path, args.date)

        if result['status'] == 'success':
            logger.info("Base load completed successfully!")
            return 0
        elif result['status'] == 'skipped':
            logger.info("Base load skipped (already loaded)")
            return 0
        else:
            logger.error("Base load failed")
            return 1

    except Exception as e:
        logger.error(f"Base load failed with error: {e}")
        return 1


def cmd_load_daily(args):
    """Load daily snapshot and compute diff."""
    zip_path = Path(args.zip)

    if not zip_path.exists():
        logger.error(f"ZIP file not found: {zip_path}")
        return 1

    try:
        result = load_daily_snapshot(zip_path, args.date)

        if result['status'] == 'success':
            logger.info("Daily load completed successfully!")
            logger.info(f"Added: {result['domains_added']:,}")
            logger.info(f"Dropped: {result['domains_dropped']:,}")
            return 0
        elif result['status'] == 'skipped':
            logger.info("Daily load skipped (already loaded)")
            return 0
        else:
            logger.error("Daily load failed")
            return 1

    except Exception as e:
        logger.error(f"Daily load failed with error: {e}")
        return 1


def cmd_generate_test_file(args):
    """Generate a test zone file."""
    try:
        output_path = generate_test_zone_file(
            output_path=args.path,
            count=args.count,
            prefix=args.prefix
        )
        logger.info(f"Test file generated: {output_path}")
        return 0

    except Exception as e:
        logger.error(f"Failed to generate test file: {e}")
        return 1


def cmd_test_base(args):
    """Run test base load."""
    try:
        result = run_test_base()

        if result['status'] == 'success':
            logger.info("Test base load PASSED!")
            return 0
        else:
            logger.error("Test base load FAILED")
            return 1

    except Exception as e:
        logger.error(f"Test base load failed with error: {e}")
        return 1


def cmd_test_daily(args):
    """Run test daily diff."""
    try:
        result = run_test_daily()

        if result['status'] == 'success':
            logger.info("Test daily diff PASSED!")
            return 0
        else:
            logger.error("Test daily diff FAILED")
            return 1

    except Exception as e:
        logger.error(f"Test daily diff failed with error: {e}")
        return 1


def main():
    """Main entry point."""
    global logger

    # Set up argument parser
    parser = argparse.ArgumentParser(
        description='Zone File Backend - Process ICANN .com zone files',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Initialize database
  python main.py init-db

  # Load base snapshot
  python main.py load-base --zip /path/to/zone-2025-11-08.zip --date 2025-11-08

  # Load daily snapshot
  python main.py load-daily --zip /path/to/zone-2025-11-09.zip --date 2025-11-09

  # Generate test file
  python main.py generate-test-file --path test.zip --count 10000

  # Run tests
  python main.py test-base
  python main.py test-daily
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to execute')

    # init-db command
    parser_init = subparsers.add_parser('init-db', help='Initialize database schema')
    parser_init.set_defaults(func=cmd_init_db)

    # load-base command
    parser_base = subparsers.add_parser('load-base', help='Load base snapshot')
    parser_base.add_argument('--zip', required=True, help='Path to zone file ZIP')
    parser_base.add_argument('--date', required=True, help='Snapshot date (YYYY-MM-DD)')
    parser_base.set_defaults(func=cmd_load_base)

    # load-daily command
    parser_daily = subparsers.add_parser('load-daily', help='Load daily snapshot and compute diff')
    parser_daily.add_argument('--zip', required=True, help='Path to zone file ZIP')
    parser_daily.add_argument('--date', required=True, help='Snapshot date (YYYY-MM-DD)')
    parser_daily.set_defaults(func=cmd_load_daily)

    # generate-test-file command
    parser_gen = subparsers.add_parser('generate-test-file', help='Generate test zone file')
    parser_gen.add_argument('--path', required=True, help='Output file path')
    parser_gen.add_argument('--count', type=int, default=10000, help='Number of domains (default: 10000)')
    parser_gen.add_argument('--prefix', default='test', help='Domain prefix (default: test)')
    parser_gen.set_defaults(func=cmd_generate_test_file)

    # test-base command
    parser_test_base = subparsers.add_parser('test-base', help='Run test base load')
    parser_test_base.set_defaults(func=cmd_test_base)

    # test-daily command
    parser_test_daily = subparsers.add_parser('test-daily', help='Run test daily diff')
    parser_test_daily.set_defaults(func=cmd_test_daily)

    # Parse arguments
    args = parser.parse_args()

    # Show help if no command specified
    if not args.command:
        parser.print_help()
        return 1

    # Setup logging
    logger = setup_logging(log_file_prefix=f'zonefile_{args.command}')

    # Execute command
    try:
        return args.func(args)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
