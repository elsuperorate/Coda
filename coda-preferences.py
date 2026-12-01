#!/usr/bin/python3
"""C → Preferences: Coda's window (Folders / Agent / General), on Folders."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coda_app

if __name__ == '__main__':
    coda_app.main('folders')
