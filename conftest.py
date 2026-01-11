"""
pytest configuration for django-pixbin.

Usage:
    make test
    DJANGO_SETTINGS_MODULE=test_settings pytest django_pixbin/tests.py::ClientTests -v
"""

import os
import sys

# Add the python SDK to path before Django loads
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../python"))
