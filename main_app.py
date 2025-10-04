# filename: main_app.py

import sys
import sqlite3
import os
import traceback # Import traceback
import shutil # <--- Ensure this is imported
from datetime import date # <--- Ensure this is imported

# platform might be needed if you use _open_file_externally in main, but likely not needed here
# import platform

# --- PyQt6 Imports ---
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget, QMessageBox, QStatusBar,
    QMenuBar, QDialog
)
from PyQt6.QtGui import QIcon, QAction, QScreen
from PyQt6.QtCore import pyqtSlot, QLocale

# --- Local UI Imports ---
try:
    from ui.supplies_tab import SuppliesTab
    from ui.meals_tab import MealsTab
    from ui.reports_tab import ReportsTab
    from ui.dialogs import SettingsDialog
except ImportError as e:
     print(f"CRITICAL ERROR: Could not import UI modules: {e}")
     app_temp = QApplication.instance();
     if not app_temp: app_temp = QApplication(sys.argv)
     QMessageBox.critical(None, "Fatalna Greška", f"Nije moguće učitati UI module:\n{e}\n\nAplikacija se ne može pokrenuti.")
     sys.exit(1)

# --- Import Database and Settings Manager ---
try:
    import database_manager
    import settings_manager
except ImportError as e:
    print(f"CRITICAL ERROR: database_manager.py or settings_manager.py not found: {e}")
    app_temp = QApplication.instance();
    if not app_temp: app_temp = QApplication(sys.argv)
    QMessageBox.critical(None, "Fatalna Greška", f"database_manager.py ili settings_manager.py nije pronađen.\nAplikacija se ne može pokrenuti.")
    sys.exit(1)


# =============================================================================
# == Main Application Window Class
# =============================================================================
class MainWindow(QMainWindow):
    """Main application window holding the tabbed interface."""

    def __init__(self):
        """Initializes the main window, tabs, status bar, and signal connections."""
        super().__init__()

        # --- Window Setup ---
        self.setWindowTitle("Evidencija Kuhinje")
        self.resize(950, 650)

        # --- Status Bar ---
        self.statusBar().showMessage("Spremno.")

        # --- Create Menu Bar ---
        self._create_menu_bar()

        # --- Main Tab Widget ---
        self.tabs = QTabWidget()
        self.tabs.setToolTip("Prebacujte između sekcija Zalihe, Obroci i Izvještaji")
        self.setCentralWidget(self.tabs)

        # --- Create Tab Widgets ---
        try:
            self.supplies_tab_widget = SuppliesTab()
            self.meals_tab_widget = MealsTab()
            self.reports_tab_widget = ReportsTab()
        except Exception as e:
            print(f"CRITICAL ERROR: Failed to instantiate tab widgets: {e}")
            QMessageBox.critical(self, "Fatalna Greška UI", f"Nije moguće kreirati tabove:\n{e}")
            sys.exit(1)


        # --- Add Tabs ---
        self.tabs.addTab(self.supplies_tab_widget, "🛒 Zalihe")
        self.tabs.addTab(self.meals_tab_widget, "🍲 Obroci")
        self.tabs.addTab(self.reports_tab_widget, "📊 Izvještaji")

        # --- Connect Signals ---
        self._connect_tab_signals()

        # --- Center Window on Screen ---
        self._center_window()


    def _center_window(self):
        """Centers the main window on the primary screen."""
        try:
            screen_geometry = QScreen.availableGeometry(QApplication.primaryScreen())
            window_geometry = self.frameGeometry()
            center_point = screen_geometry.center()
            window_geometry.moveCenter(center_point)
            self.move(window_geometry.topLeft())
            print("DEBUG: Window centered on screen.")
        except Exception as e:
            print(f"WARN: Could not center window on screen: {e}")


    def _create_menu_bar(self):
        """Creates the main menu bar."""
        menu_bar = self.menuBar()
        # --- File Menu ---
        file_menu = menu_bar.addMenu("&Fajl")
        quit_action = QAction("&Izlaz", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        # --- Edit Menu (for Settings) ---
        edit_menu = menu_bar.addMenu("&Izmjena")
        settings_action = QAction("&Postavke...", self)
        settings_action.triggered.connect(self.open_settings_dialog)
        edit_menu.addAction(settings_action)

    def open_settings_dialog(self):
        """Opens the Settings dialog."""
        print("DEBUG: Settings action triggered.")
        try:
            dialog = SettingsDialog(self) # Pass main window as parent
            result = dialog.exec()

            if result == QDialog.DialogCode.Accepted:
                print("DEBUG: Settings dialog accepted and closed.")
                print("DEBUG: Refreshing supplies table due to settings change.")
                try:
                    if hasattr(self, 'supplies_tab_widget'):
                         self.supplies_tab_widget.refresh_supplies_table()
                    else:
                         print("ERROR: supplies_tab_widget not found for refresh.")
                except Exception as refresh_err:
                     print(f"ERROR: Failed to refresh supplies table after settings change: {refresh_err}")
                     QMessageBox.warning(self, "Greška Osvježavanja",
                                         f"Postavke su sačuvane, ali nije moguće osvježiti tabelu zaliha:\n{refresh_err}")
            else:
                print("DEBUG: Settings dialog cancelled or closed.")

        except NameError as ne:
             print(f"ERROR SETTINGS: NameError opening SettingsDialog (Import missing?): {ne}")
             QMessageBox.critical(self, "Greška Programa", f"Greška pri otvaranju postavki:\nKlasa 'SettingsDialog' nije pronađena. Provjerite import u main_app.py.")
        except Exception as e:
             print(f"ERROR SETTINGS: Error opening or executing SettingsDialog: {e}")
             import traceback
             traceback.print_exc()
             QMessageBox.critical(self, "Greška", f"Greška pri otvaranju postavki:\n{e}")


    def _connect_tab_signals(self):
        """Connects signals between tabs and from tabs to the main window's slots."""
        print("DEBUG: Connecting signals...")
        try:
            # Refresh supplies when a meal is saved (stock changed)
            self.meals_tab_widget.meal_saved_signal.connect(self.supplies_tab_widget.refresh_supplies_table)
            # Refresh meals tab's available supplies when supplies are added/edited/deleted/adjusted
            self.supplies_tab_widget.supplies_updated_signal.connect(self.meals_tab_widget._load_available_supplies)
            print("  DEBUG: Connected cross-tab refresh signals.")
        except AttributeError as e:
            print(f"  ERROR: Could not connect cross-tab refresh signals: {e}")
        try:
            # Connect status updates from all tabs to the main window's status bar
            self.supplies_tab_widget.status_update_signal.connect(self.show_status_message)
            self.meals_tab_widget.status_update_signal.connect(self.show_status_message)
            self.reports_tab_widget.status_update_signal.connect(self.show_status_message)
            print("  DEBUG: Connected status_update_signals -> show_status_message.")
        except AttributeError as e:
             print(f"  ERROR: Could not connect status_update_signal: {e}.")
        print("DEBUG: Signal connections complete.")


    # --- Slot for Status Bar ---
    @pyqtSlot(str)
    def show_status_message(self, message: str):
        """Displays a message on the status bar for 5 seconds."""
        print(f"STATUS: {message}")
        self.statusBar().showMessage(message, 5000) # Show for 5000ms = 5 seconds


    # --- Close Event Confirmation ---
    def closeEvent(self, event):
        """Asks for confirmation with custom buttons before closing the application."""
        msgBox = QMessageBox(self)
        msgBox.setWindowTitle('Izlaz')
        msgBox.setText('Da li ste sigurni da želite izaći iz programa?')
        msgBox.setIcon(QMessageBox.Icon.Question)
        yesButton = msgBox.addButton("Da", QMessageBox.ButtonRole.YesRole)
        noButton = msgBox.addButton("Ne", QMessageBox.ButtonRole.NoRole)
        msgBox.setDefaultButton(noButton)
        msgBox.exec()
        if msgBox.clickedButton() == yesButton:
            print("Exiting application.")
            event.accept()
        else:
            print("Exit cancelled.")
            event.ignore()

# =============================================================================
# == Main Execution Block
# =============================================================================
if __name__ == "__main__":
    print("Checking and initializing database...")
    try:
        db_file = database_manager.DATABASE_FILE
        if not os.path.exists(db_file):
             print(f"Database file '{db_file}' not found, creating...")
        database_manager.initialize_database()
        print("Database initialization check complete.")
    except AttributeError:
         print("CRITICAL ERROR: DATABASE_FILE not defined in database_manager.py")
         app_temp = QApplication.instance();
         if not app_temp: app_temp = QApplication(sys.argv)
         QMessageBox.critical(None, "Fatalna Greška", "DATABASE_FILE nije definisan.\nAplikacija se ne može pokrenuti.")
         sys.exit(1)
    except Exception as db_error:
        print(f"CRITICAL ERROR: Failed to initialize database: {db_error}")
        app_temp = QApplication.instance()
        if not app_temp: app_temp = QApplication(sys.argv)
        QMessageBox.critical(None, "Fatalna Greška Baze", f"Nije moguće inicijalizovati bazu podataka:\n{db_error}\n\nAplikacija će se ugasiti.")
        sys.exit(1)

    # --- Load Settings ---
    print("Loading application settings...")
    settings_manager.load_settings()
    print("Settings loaded.")

    # --- VVV ADD AUTOMATIC BACKUP LOGIC VVV ---
    try:
        print("Checking for automatic daily backup...")
        backup_dir_name = "rezervne kopije baze podataka" # Backup directory name

        # Determine base path (important for bundled app)
        if getattr(sys, 'frozen', False):
            application_path = os.path.dirname(sys.executable)
        else:
            # Assumes main_app.py is in the project root when running as script
            application_path = os.path.dirname(os.path.abspath(__file__))

        backup_dir_path = os.path.join(application_path, backup_dir_name)

        # 1. Create backup directory if it doesn't exist
        os.makedirs(backup_dir_path, exist_ok=True)
        print(f"DEBUG BACKUP: Ensured backup directory exists: {backup_dir_path}")

        # 2. Check if backup for today already exists
        today_str = date.today().strftime('%Y%m%d') # Format YYYYMMDD
        backup_filename = f"kitchen_inventory_backup_{today_str}.db"
        backup_file_path = os.path.join(backup_dir_path, backup_filename)

        if os.path.exists(backup_file_path):
            print(f"DEBUG BACKUP: Backup for today ({backup_filename}) already exists. Skipping.")
        else:
            # 3. Check if the database is essentially empty (optional but good practice)
            print("DEBUG BACKUP: Backup for today does not exist. Checking if DB is empty...")
            # Assuming you added is_database_empty() to database_manager.py
            if database_manager.is_database_empty():
                 print("DEBUG BACKUP: Database appears empty. Skipping backup.")
            else:
                # 4. Perform the backup
                source_db_path = os.path.abspath(database_manager.DATABASE_FILE)
                print(f"DEBUG BACKUP: Database not empty. Attempting backup from '{source_db_path}' to '{backup_file_path}'...")
                if os.path.exists(source_db_path):
                    shutil.copy2(source_db_path, backup_file_path)
                    print(f"INFO: Automatic daily backup created: {backup_filename}")
                else:
                    print(f"ERROR BACKUP: Source database file not found at '{source_db_path}'. Cannot create backup.")

    except AttributeError as ae:
        # Handle cases where is_database_empty might be missing
         print(f"ERROR BACKUP: Missing function or constant needed for backup (likely 'is_database_empty'): {ae}")
    except Exception as backup_err:
        # Log other errors but don't prevent app startup unless critical
        print(f"ERROR: Failed to perform automatic daily backup: {backup_err}")
        traceback.print_exc() # Use imported traceback
    # --- ^^^ END AUTOMATIC BACKUP LOGIC ^^^ ---

    # --- VVV SET APPLICATION LOCALE VVV ---
    # Set the default locale for number/date formatting etc. to match the OS
    QLocale.setDefault(QLocale.system())
    print(f"DEBUG: Set application default locale to system locale: {QLocale.system().name()}")
    # --- ^^^ END SET LOCALE ^^^ ---

    # --- Standard PyQt Application Setup ---
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    print("Applied Fusion style.")

    # --- Create and Show Main Window ---
    main_window = MainWindow()
    main_window.show()

    # --- Start Event Loop ---
    sys.exit(app.exec())