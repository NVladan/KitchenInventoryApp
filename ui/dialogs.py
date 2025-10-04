# filename: ui/dialogs.py

from datetime import date

# --- PyQt6 Imports ---
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QLineEdit, QDialogButtonBox, QLabel,
    QDateEdit, QDoubleSpinBox, QComboBox, QMessageBox, QTextEdit, QFileDialog,
    QPushButton, QHBoxLayout
)
from PyQt6.QtCore import Qt, QDate

# --- Local Imports ---
try:
    import database_manager
    # --- VVV ADD THIS IMPORT VVV ---
    import settings_manager
    # --- ^^^ END ADD IMPORT ^^^ ---
except ImportError as e:
     print(f"GREŠKA: Nije moguće importovati potrebne module u dialogs.py: {e}")
     # Handle error gracefully if needed, though main_app handles settings_manager import failure
     # Define a dummy function or handle error if running standalone
     def db_string_to_date(s): return None # Placeholder if DB manager fails

# =============================================================================
# == Add Market Dialog Class (Keep as is)
# =============================================================================
class AddMarketDialog(QDialog):
    # ... (Keep existing code) ...
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Dodaj Novi Market") # Serbian Title
        self.setMinimumWidth(300)

        self.layout = QVBoxLayout(self)
        self.form_layout = QFormLayout()
        self.market_name_input = QLineEdit()
        self.form_layout.addRow("Naziv Marketa:", self.market_name_input) # Serbian Label
        self.layout.addLayout(self.form_layout)

        # Custom OK/Cancel buttons with Serbian text
        self.button_box = QDialogButtonBox()
        ok_button = self.button_box.addButton("U redu", QDialogButtonBox.ButtonRole.AcceptRole)  # Serbian "Ok"
        cancel_button = self.button_box.addButton("Otkaži", QDialogButtonBox.ButtonRole.RejectRole)  # Serbian "Cancel"

        self.button_box.accepted.connect(self.accept)  # Standard signal still works via AcceptRole
        self.button_box.rejected.connect(self.reject)  # Standard signal still works via RejectRole
        self.layout.addWidget(self.button_box)

        self.market_name_input.setFocus()

    def get_market_name(self) -> str:
        """Returns the entered market name, stripped of whitespace."""
        return self.market_name_input.text().strip()

# =============================================================================
# == Edit Supply Dialog Class (Keep as is)
# =============================================================================
class EditSupplyDialog(QDialog):
    # ... (Keep existing code) ...
    def __init__(self, supply_details: dict, markets: list[tuple[int, str]], parent=None):
        """
        Initializes the dialog.
        Args:
            supply_details: Dictionary containing current details of the supply entry.
            markets: List of (market_id, market_name) tuples for the dropdown.
            parent: Parent widget.
        """
        super().__init__(parent)
        self.setWindowTitle("Izmijeni Nabavku Zalihe") # Serbian Title
        self.setMinimumWidth(400)

        # Store initial data and parameters
        self.supply_id = supply_details.get('supply_entry_id')
        self._original_details = supply_details # Keep original for reference if needed
        self._markets = markets

        # --- Main Layout ---
        self.layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # --- Create Widgets ---
        self.name_input = QLineEdit()
        self.po_dokumentu_input = QLineEdit() # New field
        self.purchase_date_input = QDateEdit(calendarPopup=True)
        self.purchase_date_input.setDisplayFormat("dd-MM-yyyy")
        self.price_input = QDoubleSpinBox()
        self.price_input.setSuffix(" BAM"); self.price_input.setDecimals(2)
        self.price_input.setMinimum(0.00); self.price_input.setMaximum(99999.99)
        self.price_input.setAlignment(Qt.AlignmentFlag.AlignRight); self.price_input.setGroupSeparatorShown(True)
        self.initial_quantity_input = QDoubleSpinBox()
        self.initial_quantity_input.setDecimals(3); self.initial_quantity_input.setMinimum(0.001) # Initial must be > 0
        self.initial_quantity_input.setMaximum(9999.999); self.initial_quantity_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.current_quantity_display = QLabel() # Display only, not editable here
        self.current_quantity_display.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.current_quantity_display.setStyleSheet("padding-right: 5px; border: 1px solid lightgrey; background-color: #f0f0f0;")
        self.unit_input = QComboBox(); self.unit_input.addItems(['kg', 'l', 'kom', 'g', 'ml'])
        self.market_input = QComboBox()
        self.expiry_date_input = QDateEdit(calendarPopup=True)
        self.expiry_date_input.setDisplayFormat("dd-MM-yyyy")
        # Removed minimumDate constraint
        self.expiry_date_input.setSpecialValueText(" ") # Allow null/blank date representation
        # Do not set a default date here; populate from supply_details

        # --- Populate Widgets with Initial Data ---
        self.name_input.setText(supply_details.get('supply_name', ''))
        self.po_dokumentu_input.setText(supply_details.get('po_dokumentu', '')) # Populate new field
        purchase_dt_obj = database_manager.db_string_to_date(supply_details.get('purchase_date'))
        self.purchase_date_input.setDate(QDate(purchase_dt_obj) if purchase_dt_obj else QDate.currentDate())
        self.price_input.setValue(supply_details.get('purchase_price', 0.0))
        self.initial_quantity_input.setValue(supply_details.get('initial_quantity', 0.0))
        current_qty = supply_details.get('current_quantity', 0.0); unit_display = supply_details.get('unit', '')
        self.current_quantity_display.setText(f"{current_qty:.3f} {unit_display}") # Display current quantity
        unit_index = self.unit_input.findText(supply_details.get('unit', ''), Qt.MatchFlag.MatchFixedString)
        if unit_index >= 0: self.unit_input.setCurrentIndex(unit_index)
        # Populate market dropdown
        self.market_input.addItem("--- Bez Marketa ---", None)
        for m_id, m_name in self._markets: self.market_input.addItem(m_name, m_id)
        market_id_index = self.market_input.findData(supply_details.get('market_id')) # Find by ID (data)
        self.market_input.setCurrentIndex(market_id_index if market_id_index >= 0 else 0)
        # Populate expiry date (will be blank if expiry_dt_obj is None)
        expiry_dt_obj = database_manager.db_string_to_date(supply_details.get('expiry_date'))
        self.expiry_date_input.setDate(QDate(expiry_dt_obj) if expiry_dt_obj else QDate()) # Set blank if None

        # --- Arrange Form (Serbian Labels) ---
        form_layout.addRow("Naziv Zalihe:*", self.name_input)
        form_layout.addRow("Po Dokumentu:", self.po_dokumentu_input) # Added row for new field
        form_layout.addRow("Datum Kupovine:*", self.purchase_date_input)
        form_layout.addRow("Cijena:*", self.price_input)
        form_layout.addRow("Početna Količina:*", self.initial_quantity_input)
        form_layout.addRow("Trenutna Količina:", self.current_quantity_display) # Display only
        form_layout.addRow("Jedinica:*", self.unit_input)
        form_layout.addRow("Market:", self.market_input)
        form_layout.addRow("Rok Trajanja:", self.expiry_date_input)
        self.layout.addLayout(form_layout)

        # --- Custom OK/Cancel Buttons ---
        self.button_box = QDialogButtonBox()
        ok_button = self.button_box.addButton("U redu", QDialogButtonBox.ButtonRole.AcceptRole)  # Serbian "Ok"
        cancel_button = self.button_box.addButton("Otkaži", QDialogButtonBox.ButtonRole.RejectRole)  # Serbian "Cancel"

        self.button_box.accepted.connect(self.accept)  # Connects to custom accept method (which validates)
        self.button_box.rejected.connect(self.reject)  # Standard reject signal works via RejectRole
        self.layout.addWidget(self.button_box)

        self.name_input.setFocus() # Set initial focus

    def get_edited_data(self) -> dict | None:
        """
        Retrieves the edited data from the form widgets, performs validation,
        and returns a dictionary suitable for the database update function.
        Adjusts price if unit is 'g' or 'ml'.
        """
        # Retrieve values from widgets
        name = self.name_input.text().strip()
        po_dokumentu = self.po_dokumentu_input.text().strip()
        purchase_qdate = self.purchase_date_input.date()

        entered_price = self.price_input.value()  # Price assumed by user to be per kg/L

        initial_qty = self.initial_quantity_input.value()
        unit = self.unit_input.currentText()
        market_id = self.market_input.currentData()
        expiry_qdate = self.expiry_date_input.date()

        # --- VVV PRICE ADJUSTMENT LOGIC VVV ---
        price_to_store = entered_price
        if unit == 'g':
            if entered_price > 0:
                price_to_store = entered_price / 1000.0  # Convert price from per kg to per g
            print(
                f"DEBUG EDIT SUPPLY: Unit is 'g'. Original price (per kg): {entered_price}, Stored price (per g): {price_to_store}")
        elif unit == 'ml':
            if entered_price > 0:
                price_to_store = entered_price / 1000.0  # Convert price from per L to per ml
            print(
                f"DEBUG EDIT SUPPLY: Unit is 'ml'. Original price (per L): {entered_price}, Stored price (per ml): {price_to_store}")
        # --- ^^^ END PRICE ADJUSTMENT LOGIC ^^^ ---

        # --- Validation ---
        errors = []
        if not name: errors.append("Naziv zalihe ne može biti prazan.")
        if initial_qty <= 0: errors.append("Početna količina mora biti pozitivna.")
        if price_to_store < 0: errors.append("Cijena ne može biti negativna.")
        if not purchase_qdate.isValid(): errors.append("Datum kupovine nije validan.")

        if errors:
            QMessageBox.warning(self, "Greška Unosa", "Molimo ispravite sljedeće greške:\n\n• " + "\n• ".join(errors))
            return None

        try:
            purchase_dt = purchase_qdate.toPyDate()
            expiry_dt = expiry_qdate.toPyDate() if expiry_qdate.isValid() else None
        except AttributeError:
            purchase_dt = purchase_qdate.toPython()
            expiry_dt = expiry_qdate.toPython() if expiry_qdate.isValid() else None

        if expiry_dt and expiry_dt < purchase_dt:
            QMessageBox.warning(self, "Greška Unosa", "Rok trajanja ne može biti prije datuma kupovine.")
            return None

        original_current_qty = self._original_details.get('current_quantity', 0.0)
        if initial_qty < original_current_qty - 0.0001:
            reply = QMessageBox.warning(self, "Potencijalna Greška Unosa",
                                        f"Nova početna količina ({initial_qty:.3f}) je manja od "
                                        f"trenutne ({original_current_qty:.3f}).\n\n"
                                        f"Ako nastavite, trenutna količina OSTAJE {original_current_qty:.3f}. "
                                        f"Možda želite prvo koristiti 'Podesi Količinu' na glavnom ekranu?\n\n"
                                        f"Nastaviti sa izmjenom ostalih podataka?",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No:
                return None

        edited_data = {
            'name': name,
            'po_dokumentu': po_dokumentu,
            'purchase_dt': purchase_dt,
            'price': price_to_store,  # Use the adjusted price
            'initial_qty': initial_qty,
            'current_qty': original_current_qty,
            'unit': unit,
            'market_id': market_id,
            'expiry_dt': expiry_dt
        }
        return edited_data

    def accept(self):
        """Override the default accept behavior to include validation."""
        # get_edited_data() performs validation and returns None on failure
        if self.get_edited_data() is not None:
            super().accept() # Call the parent QDialog's accept method if validation passes
        else:
            # Validation failed, message box was shown in get_edited_data()
            print("DEBUG: Edit dialog validation failed, accept cancelled.")

# =============================================================================
# == Adjust Stock Dialog Class (Keep as is)
# =============================================================================
class AdjustStockDialog(QDialog):
    # ... (Keep existing code) ...
    def __init__(self, item_name: str, current_quantity: float, initial_quantity: float, unit: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Podesi Količinu - {item_name}") # Serbian Title
        self.setMinimumWidth(350)
        self._initial_quantity = initial_quantity

        self.layout = QVBoxLayout(self); form_layout = QFormLayout()

        self.item_name_label = QLabel(item_name); self.item_name_label.setStyleSheet("font-weight: bold;")
        self.current_quantity_label = QLabel(f"{current_quantity:.3f} {unit}")
        self.new_quantity_input = QDoubleSpinBox()
        self.new_quantity_input.setDecimals(3); self.new_quantity_input.setMinimum(0.0)
        self.new_quantity_input.setMaximum(initial_quantity) # Set max based on initial
        self.new_quantity_input.setValue(current_quantity)
        self.new_quantity_input.setToolTip(f"Unesite NOVU trenutnu količinu (max: {initial_quantity:.3f} {unit})") # Serbian Tooltip
        self.new_quantity_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.reason_input = QTextEdit()
        self.reason_input.setPlaceholderText("Razlog podešavanja (npr. istek roka, kalo, ručno brojanje...) - Opciono") # Serbian Placeholder
        self.reason_input.setFixedHeight(60)

        # Arrange Form (Serbian Labels)
        form_layout.addRow("Stavka:", self.item_name_label)
        form_layout.addRow("Trenutna Količina:", self.current_quantity_label)
        form_layout.addRow("Nova Količina:*", self.new_quantity_input)
        form_layout.addRow("Razlog Podešavanja:", self.reason_input)
        self.layout.addLayout(form_layout)

        self.button_box = QDialogButtonBox()
        ok_button = self.button_box.addButton("U redu", QDialogButtonBox.ButtonRole.AcceptRole)  # Serbian "Ok"
        cancel_button = self.button_box.addButton("Otkaži", QDialogButtonBox.ButtonRole.RejectRole)  # Serbian "Cancel"

        # Note: accept() is overridden in this class to validate first
        self.button_box.accepted.connect(self.accept)
        self.button_box.rejected.connect(self.reject)
        self.layout.addWidget(self.button_box)

        self.new_quantity_input.selectAll(); self.new_quantity_input.setFocus()

    def get_adjustment_details(self) -> dict | None:
        """Retrieves and validates the new quantity and reason from the dialog."""
        new_quantity = self.new_quantity_input.value()
        reason = self.reason_input.toPlainText().strip()

        # Validation (Serbian Messages)
        if new_quantity < 0:
            QMessageBox.warning(self, "Greška Unosa", "Nova količina ne može biti negativna."); return None
        if new_quantity > self._initial_quantity + 0.0001:
             QMessageBox.warning(self, "Greška Unosa",
                                 f"Nova količina ({new_quantity:.3f}) ne može biti veća "
                                 f"od početne ({self._initial_quantity:.3f})."); return None

        return {'new_quantity': new_quantity, 'reason': reason if reason else None}

    def accept(self):
        """Validate data before accepting the dialog."""
        if self.get_adjustment_details() is not None: super().accept()
        else: print("DEBUG: Adjust stock dialog validation failed.")


# =============================================================================
# == Settings Dialog Class
# =============================================================================
class SettingsDialog(QDialog):
    """Dialog window for configuring application settings."""

    # ui/dialogs.py - Inside SettingsDialog class

    def __init__(self, parent=None):
        """Initializes the Settings dialog window."""
        super().__init__(parent)
        self.setWindowTitle("Postavke Aplikacije")  # Serbian Title
        self.setMinimumWidth(350)

        # Main layout
        self.layout = QVBoxLayout(self)
        form_layout = QFormLayout()

        # --- Widgets for Settings ---

        # Low Stock Threshold
        self.low_stock_threshold_input = QDoubleSpinBox()
        self.low_stock_threshold_input.setDecimals(3)  # Match quantity precision
        self.low_stock_threshold_input.setMinimum(0.0)
        self.low_stock_threshold_input.setMaximum(999.0)  # Set a reasonable max
        self.low_stock_threshold_input.setSingleStep(0.1)  # Set step size
        self.low_stock_threshold_input.setToolTip(
            "Stavke čija je količina MANJA od ove vrijednosti biće označene."
        )  # Serbian Tooltip

        # Load Current Low Stock Setting
        current_threshold = settings_manager.get_setting(
            'low_stock_threshold',
            # Provide a fallback default directly just in case DEFAULT_SETTINGS is modified
            1.0
        )
        self.low_stock_threshold_input.setValue(current_threshold)

        # Add low stock threshold widget to form layout
        form_layout.addRow("Prag Niskih Zaliha (<):", self.low_stock_threshold_input)  # Serbian Label

        # --- UI FOR PDF EXPORT PATH ---
        # Layout for path input and browse button
        pdf_path_layout = QHBoxLayout()
        self.pdf_path_input = QLineEdit()
        self.pdf_path_input.setPlaceholderText("Ostavite prazno za standardno ponašanje")  # Serbian Placeholder
        self.pdf_path_input.setReadOnly(True)  # Make it read-only, set via button
        self.pdf_browse_button = QPushButton("...")  # Browse button
        self.pdf_browse_button.setToolTip("Odaberi folder za izvoz PDF izvještaja")  # Serbian Tooltip
        self.pdf_browse_button.setFixedWidth(40)  # Make browse button smaller
        self.pdf_browse_button.clicked.connect(self._browse_pdf_path)  # Connect browse button

        pdf_path_layout.addWidget(self.pdf_path_input)
        pdf_path_layout.addWidget(self.pdf_browse_button)

        # Load the current default PDF path setting
        current_pdf_path = settings_manager.get_setting('default_pdf_export_path',
                                                        "")  # Correctly get setting or default ""
        self.pdf_path_input.setText(current_pdf_path)

        # Add the new row to the form layout
        form_layout.addRow("Default PDF Folder:", pdf_path_layout)  # Serbian Label
        # --- END UI FOR PDF EXPORT PATH ---

        # Add more settings widgets here later if needed...

        # Add form layout to main layout
        self.layout.addLayout(form_layout)

        # --- Custom OK/Cancel Buttons ---
        self.button_box = QDialogButtonBox()
        ok_button = self.button_box.addButton("U redu", QDialogButtonBox.ButtonRole.AcceptRole)  # Serbian "Ok"
        cancel_button = self.button_box.addButton("Otkaži", QDialogButtonBox.ButtonRole.RejectRole)  # Serbian "Cancel"

        self.button_box.accepted.connect(self.save_and_accept)  # Connects to your custom save_and_accept
        self.button_box.rejected.connect(self.reject)  # Standard reject signal works via RejectRole
        self.layout.addWidget(self.button_box)

        self.low_stock_threshold_input.setFocus()  # Set initial focus on the first setting

    def _browse_pdf_path(self):
        """Opens a directory selection dialog to choose the default PDF export path."""
        current_path = self.pdf_path_input.text()  # Get current path for starting directory
        selected_directory = QFileDialog.getExistingDirectory(
            self,
            "Odaberi Default Folder za PDF Izvoz",  # Serbian Title
            current_path if current_path else ""  # Start in current path or default
        )
        if selected_directory:  # If the user selected a directory
            self.pdf_path_input.setText(selected_directory)
            print(f"DEBUG SETTINGS: Default PDF path selected: {selected_directory}")

    def save_and_accept(self):
        """Saves settings and then accepts the dialog."""
        print("DEBUG SETTINGS: Attempting to save from dialog...")
        try:
            # Get current settings dictionary
            updated_settings = settings_manager.get_all_settings()

            # Update the specific setting from the dialog widget
            updated_settings['low_stock_threshold'] = self.low_stock_threshold_input.value()

            # --- VVV SAVE THE NEW PDF PATH SETTING VVV ---
            updated_settings['default_pdf_export_path'] = self.pdf_path_input.text()
            # --- ^^^ END SAVE PDF PATH ^^^ ---

            # Add updates for other settings here if added later...

            # Save the updated dictionary
            save_ok = settings_manager.save_settings(updated_settings)

            if save_ok:
                print("DEBUG SETTINGS: Save successful, accepting dialog.")
                super().accept()  # Call the original accept method
            else:
                QMessageBox.critical(self, "Greška Čuvanja", "Nije moguće sačuvati postavke. Provjerite konzolu.")

        except Exception as e:
            print(f"ERROR SETTINGS: Error during save_and_accept: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Greška Programa", f"Neočekivana greška prilikom čuvanja postavki:\n{e}")

# --- End of file ui/dialogs.py ---