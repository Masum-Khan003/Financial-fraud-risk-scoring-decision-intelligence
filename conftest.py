# conftest.py — root level, adds project to Python path
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))
