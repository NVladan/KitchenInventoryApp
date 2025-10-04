# filename: settings_manager.py
import json
import os
import sys

# --- Define default settings ---
DEFAULT_SETTINGS = {
    'low_stock_threshold': 1.0,
    # --- VVV ADD THIS LINE VVV ---
    'default_pdf_export_path': "",
    # --- ^^^ END ADDED LINE ^^^ ---
    # Add other settings here later if needed
    # 'default_unit_index': 0,
}

# --- Determine settings file path ---
# Store settings file next to the executable/script
# Use resource_path logic if you have it defined elsewhere, otherwise use this simple approach
if getattr(sys, 'frozen', False):
    # Running as bundled executable (PyInstaller)
    application_path = os.path.dirname(sys.executable)
else:
    # Running as a normal script
    application_path = os.path.dirname(os.path.abspath(__file__))

SETTINGS_FILE = os.path.join(application_path, 'settings.json')

# --- Variable to hold loaded settings ---
_current_settings = {}

def load_settings():
    """Loads settings from the JSON file, applying defaults if file/key is missing."""
    global _current_settings
    print(f"DEBUG SETTINGS: Attempting to load settings from: {SETTINGS_FILE}")
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                loaded_settings = json.load(f)
                # Merge loaded settings with defaults (defaults provide missing keys)
                _current_settings = {**DEFAULT_SETTINGS, **loaded_settings} # Loaded overrides defaults
                print(f"DEBUG SETTINGS: Settings loaded: {_current_settings}")
        else:
            print("DEBUG SETTINGS: Settings file not found. Using default settings.")
            _current_settings = DEFAULT_SETTINGS.copy()
            # Optionally save defaults on first run
            # save_settings(_current_settings)
    except (json.JSONDecodeError, IOError, Exception) as e:
        print(f"ERROR SETTINGS: Failed to load settings file: {e}. Using default settings.")
        _current_settings = DEFAULT_SETTINGS.copy()

def save_settings(settings_dict):
    """Saves the provided settings dictionary to the JSON file."""
    global _current_settings
    print(f"DEBUG SETTINGS: Attempting to save settings to: {SETTINGS_FILE}")
    try:
        with open(SETTINGS_FILE, 'w', encoding='utf-8') as f:
            json.dump(settings_dict, f, indent=4) # Use indent for readability
        _current_settings = settings_dict # Update the in-memory copy
        print(f"DEBUG SETTINGS: Settings saved: {_current_settings}")
        return True
    except (IOError, Exception) as e:
        print(f"ERROR SETTINGS: Failed to save settings file: {e}")
        return False

def get_setting(key, default_value=None):
    """Retrieves a specific setting value, returning a default if not found."""
    # Ensure settings are loaded if they haven't been yet
    if not _current_settings:
        load_settings()
    # Return the value from the loaded settings, or the provided default
    return _current_settings.get(key, default_value)

def get_all_settings():
    """Returns a copy of the current settings dictionary."""
    if not _current_settings:
        load_settings()
    return _current_settings.copy()

# --- Load settings initially when the module is imported ---
# load_settings() # Or call this explicitly at app start in main_app.py