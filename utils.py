# filename: utils.py (or add to main_app.py)
import sys
import os

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        # Adjust base path if necessary based on where utils.py is relative to data files
        base_path = sys._MEIPASS
    except Exception:
        # _MEIPASS not set, running in normal Python environment
        # Get the directory of the currently running script (main_app.py if placed there)
        base_path = os.path.abspath(".") # Assumes running from project root

    return os.path.join(base_path, relative_path)