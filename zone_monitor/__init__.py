"""
Zone File Monitoring System

A comprehensive desktop application for monitoring and analyzing .com zone file
changes with PostgreSQL backend and PySide6 GUI.

Modules:
    - config: Configuration management
    - db: Database operations
    - loader: Zone file processing
    - test_utils: Test data generation
    - main: CLI interface
    - gui: PySide6 desktop application
"""

__version__ = '1.0.0'
__author__ = 'Zone Monitor Team'

# Make key components easily importable
from . import config
from . import db
from . import loader
from . import test_utils
