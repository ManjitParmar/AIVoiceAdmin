#!/usr/bin/env python3
"""
Script to create database tables
"""
import sys
import os

# Add the parent directory to the path so we can import our app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import create_tables
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    """Create database tables"""
    try:
        logger.info(f"Creating tables for database: {settings.mysql_database}")
        create_tables()
        logger.info("Database tables created successfully!")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
