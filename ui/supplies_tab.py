# ui/supplies_tab.py

import sys
from datetime import date
import traceback # Import traceback for detailed error printing

# --- PyQt6 Imports ---
from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLineEdit, QDateEdit, QDoubleSpinBox, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QMessageBox, QHeaderView, QGroupBox, QSpacerItem, QSizePolicy,
    QDialog,QRadioButton, QButtonGroup
)
# --- Add pyqtSignal ---
from PyQt6.QtCore import Qt, QDate, QDateTime, pyqtSignal
# ----------------------
from PyQt6.QtGui import QColor, QIcon

# --- Local Imports ---
# Assumes database_manager.py is in the parent directory
# Assumes dialogs.py is in the same directory (ui/)
try:
    import database_manager
    # --- VVV ADD THIS IMPORT VVV ---
    import settings_manager
    # --- ^^^ END ADD IMPORT ^^^ ---
    from .dialogs import AddMarketDialog, EditSupplyDialog, AdjustStockDialog
except ImportError as e:
    print(f"CRITICAL ERROR: Could not import required modules in supplies_tab.py: {e}")
    raise


class SuppliesTab(QWidget):
    """Widget defining the UI and logic for the Supplies Tab."""
    # --- Define status signal ---
    status_update_signal = pyqtSignal(str)
    # -----------------------------
    supplies_updated_signal = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()
        self.load_initial_data() # Load data after UI is set up

    def _setup_ui(self):
        """Creates and arranges the UI elements for this tab."""
        main_layout = QVBoxLayout(self) # Apply layout to this QWidget

        # --- Input Form Group ---
        form_groupbox = QGroupBox("Dodaj Novu Nabavku") # Serbian Title
        form_layout = QFormLayout(form_groupbox) # Apply layout directly

        # Input Widgets (make them attributes of self)
        self.supply_name_input = QLineEdit()
        self.supply_name_input.setPlaceholderText("Npr. Brašno Tip 500, Jaja...")

        self.po_dokumentu_input = QLineEdit()
        self.po_dokumentu_input.setPlaceholderText("Npr. Fiskalni račun br. 123, Otpremnica...")

        self.purchase_date_input = QDateEdit(calendarPopup=True)
        self.purchase_date_input.setDisplayFormat("dd-MM-yyyy")
        self.purchase_date_input.setDate(QDate.currentDate()) # Default purchase date to today

        self.price_input = QDoubleSpinBox()
        self.price_input.setSuffix(" BAM")
        self.price_input.setDecimals(2)
        self.price_input.setMinimum(0.00)
        self.price_input.setMaximum(99999.99)
        self.price_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.price_input.setGroupSeparatorShown(True)

        self.quantity_input = QDoubleSpinBox()
        self.quantity_input.setDecimals(3)
        self.quantity_input.setMinimum(0.001)
        self.quantity_input.setMaximum(9999.999)
        self.quantity_input.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.quantity_input.setToolTip("Unesite kupljenu količinu") # Serbian Tooltip
        self.quantity_input.setValue(1.000)


        self.unit_input = QComboBox()
        self.unit_input.addItems(['kg', 'l', 'kom', 'g', 'ml'])
        self.unit_input.setToolTip("Odaberite jedinicu mjere") # Serbian Tooltip


        market_layout = QHBoxLayout()
        self.market_input = QComboBox()
        self.market_input.addItem("--- Bez Marketa ---", None)
        self.market_input.setToolTip("Odaberite market gdje je kupljeno") # Serbian Tooltip
        self.market_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.add_market_button = QPushButton("➕ Novi Market")
        self.add_market_button.setToolTip("Dodaj novi market u listu") # Serbian Tooltip
        self.add_market_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        market_layout.addWidget(self.market_input)
        market_layout.addWidget(self.add_market_button)

        self.expiry_date_input = QDateEdit(calendarPopup=True)
        self.expiry_date_input.setDisplayFormat("dd-MM-yyyy")
        self.expiry_date_input.setMinimumDate(QDate.currentDate())
        self.expiry_date_input.setSpecialValueText(" ")
        self.expiry_date_input.setDate(QDate())
        self.expiry_date_input.setToolTip("Unesite rok trajanja (ako postoji). Ostavite prazno ako nema.")

        # Add rows to form layout
        form_layout.addRow("Naziv Zalihe:*", self.supply_name_input)
        form_layout.addRow("Po Dokumentu:", self.po_dokumentu_input)
        form_layout.addRow("Datum Kupovine:*", self.purchase_date_input)
        form_layout.addRow("Cijena:*", self.price_input)
        form_layout.addRow("Količina:*", self.quantity_input)
        form_layout.addRow("Jedinica:*", self.unit_input)
        form_layout.addRow("Market:", market_layout)
        form_layout.addRow("Rok Trajanja:", self.expiry_date_input)

        # --- Button and Radio Buttons Layout ---
        add_button_row_layout = QHBoxLayout()

        self.add_supply_button = QPushButton("💾 Dodaj Zalihu")
        # Optionally set fixed size if needed:
        # self.add_supply_button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        # Create Radio Buttons
        self.clear_form_radio = QRadioButton("Očisti formu nakon dodavanja") # Serbian Text
        self.save_form_radio = QRadioButton("Sačuvaj formu nakon dodavanja")   # Serbian Text
        self.clear_form_radio.setChecked(True) # Default behavior is to clear
        self.clear_form_radio.setToolTip("Nakon dodavanja zalihe, sva polja će biti obrisana.") # Serbian Tooltip
        self.save_form_radio.setToolTip("Nakon dodavanja zalihe, polja 'Po Dokumentu', 'Datum Kupovine' i 'Market' će ostati popunjena.") # Serbian Tooltip

        # Optional: Group radio buttons logically (ensures only one is checked)
        self.form_clear_group = QButtonGroup(self)
        self.form_clear_group.addButton(self.clear_form_radio)
        self.form_clear_group.addButton(self.save_form_radio)

        # Add widgets to the horizontal layout (NEW ORDER)
        add_button_row_layout.addWidget(self.clear_form_radio) # Radio 1 first
        add_button_row_layout.addWidget(self.save_form_radio)  # Radio 2 next
        add_button_row_layout.addStretch(1) # Add stretch BEFORE the button to push it right
        add_button_row_layout.addWidget(self.add_supply_button) # Button last

        # Add the horizontal layout to the form row
        form_layout.addRow(add_button_row_layout) # Add the whole layout as the last row
        # --- End Button and Radio Buttons Layout ---


        # --- Display Table Group ---
        table_groupbox = QGroupBox("Trenutno Stanje Zaliha")
        table_layout = QVBoxLayout(table_groupbox)

        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("🔍 Pretraga:"))
        self.supply_search_input = QLineEdit()
        self.supply_search_input.setPlaceholderText("Unesite naziv zalihe za filtriranje...")
        self.supply_search_input.setClearButtonEnabled(True)
        search_layout.addWidget(self.supply_search_input)
        table_layout.addLayout(search_layout)

        self.supplies_table = QTableWidget()
        self.supplies_table.setColumnCount(10)
        self.supplies_table.setHorizontalHeaderLabels([
            "ID", "Naziv", "Po Dokumentu", "Datum Kupovine", "Cijena (BAM)",
            "Početna Kol.", "Trenutna Kol.", "Jedinica", "Market", "Rok Trajanja"
        ])
        self.supplies_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.supplies_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.supplies_table.setAlternatingRowColors(True)
        self.supplies_table.verticalHeader().setVisible(False)
        self.supplies_table.setSortingEnabled(True)

        header = self.supplies_table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)      # Naziv
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)  # Po Dokumentu
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents) # Datum Kupovine
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents) # Cijena
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents) # Pocetna Kol
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents) # Trenutna Kol
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents) # Jedinica
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.Interactive)     # Market
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents) # Rok Trajanja
        self.supplies_table.setColumnHidden(0, True) # Hide ID

        table_layout.addWidget(self.supplies_table)

        # --- Table Action Buttons ---
        button_layout = QHBoxLayout()
        self.refresh_button = QPushButton("🔄 Osvježi")
        self.edit_button = QPushButton("✏️ Izmijeni Odabrano")
        self.adjust_stock_button = QPushButton("⚖️ Podesi Količinu")
        self.remove_button = QPushButton("❌ Ukloni Odabrano")

        self.refresh_button.setToolTip("Ponovo učitaj podatke iz baze u tabelu")
        self.edit_button.setToolTip("Izmijeni detalje za odabrani red u tabeli.")
        self.adjust_stock_button.setToolTip("Ručno podesi trenutnu količinu za odabrani red.")
        self.remove_button.setToolTip("Ukloni odabrani red iz baze (ako nije korišten u obroku) ili postavi količinu na 0.") # Updated tooltip

        button_layout.addSpacerItem(QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum))
        button_layout.addWidget(self.refresh_button)
        button_layout.addWidget(self.edit_button)
        button_layout.addWidget(self.adjust_stock_button)
        button_layout.addWidget(self.remove_button)
        table_layout.addLayout(button_layout)

        # Add groups to main layout
        main_layout.addWidget(form_groupbox)
        main_layout.addWidget(table_groupbox)

        print("DEBUG: SuppliesTab _setup_ui finished.")

    def _connect_signals(self):
        """Connects widget signals to their handler slots."""
        self.add_supply_button.clicked.connect(self.handle_add_supply)
        self.refresh_button.clicked.connect(self.refresh_supplies_table)
        self.remove_button.clicked.connect(self.handle_remove_supply)
        self.add_market_button.clicked.connect(self.handle_open_add_market_dialog)
        self.edit_button.clicked.connect(self._handle_edit_supply)
        self.adjust_stock_button.clicked.connect(self._handle_adjust_stock)
        self.supply_search_input.textChanged.connect(self._filter_supplies_table)


    def load_initial_data(self):
        """Loads initial data required for the UI (e.g., comboboxes, table)."""
        self.load_markets_into_combobox()
        self.refresh_supplies_table()


    def load_markets_into_combobox(self):
        """Fetches markets from DB and populates the market combobox."""
        print("Loading markets...")
        self.market_input.blockSignals(True)
        current_market_id = self.market_input.currentData()
        self.market_input.clear()
        self.market_input.addItem("--- Bez Marketa ---", None)
        try:
            markets = database_manager.get_all_markets()
            if not markets: print("No markets found.")
            for market_id, market_name in markets:
                self.market_input.addItem(market_name, market_id)

            index_to_select = self.market_input.findData(current_market_id)
            self.market_input.setCurrentIndex(index_to_select if index_to_select != -1 else 0)
            print(f"Markets loaded. Current index: {self.market_input.currentIndex()}")
        except Exception as e:
            print(f"Error loading markets into combobox: {e}")
            QMessageBox.warning(self, "Greška Baze", f"Nije moguće učitati markete: {e}")
        finally:
            self.market_input.blockSignals(False)


    def refresh_supplies_table(self):
        """Fetches supply data from DB and populates the QTableWidget."""
        print("Refreshing supplies table...")
        try:
            self.supplies_table.setSortingEnabled(False)
            supplies_data = database_manager.get_all_supplies()
            self.supplies_table.setRowCount(0)

            if not supplies_data:
                print("No supplies data found.")
                self.supplies_table.setSortingEnabled(True); return

            self.supplies_table.setRowCount(len(supplies_data))

            # Get theme colors ONCE for efficiency
            default_base_color = self.supplies_table.palette().base() # Theme's default row bg
            default_text_color = self.supplies_table.palette().text() # Theme's default text

            low_stock_threshold = settings_manager.get_setting(
                'low_stock_threshold',
                settings_manager.DEFAULT_SETTINGS['low_stock_threshold']
            )
            print(f"DEBUG: Using low stock threshold: {low_stock_threshold}")
            today_date = date.today()

            for row_idx, supply in enumerate(supplies_data):
                # ... (extract data: entry_id, name, current_qty, expiry_date_display, etc.) ...
                entry_id = supply.get('supply_entry_id', -1)
                name = supply.get('supply_name', 'N/A')
                po_dokumentu = supply.get('po_dokumentu', '')
                purchase_date_str = supply.get('purchase_date')
                price = supply.get('purchase_price', 0.0)
                initial_qty = supply.get('initial_quantity', 0.0)
                current_qty = supply.get('current_quantity', 0.0)
                unit = supply.get('unit', '')
                market_name = supply.get('market_name', '---')
                expiry_date_str = supply.get('expiry_date')
                expiry_date_display = database_manager.db_string_to_date(expiry_date_str) # Need the date object

                # ... (format display strings: purchase_date_display_str, etc.) ...
                purchase_date_display = database_manager.db_string_to_date(purchase_date_str)
                purchase_date_display_str = purchase_date_display.strftime('%d-%m-%Y') if purchase_date_display else 'N/A'
                expiry_date_display_str = expiry_date_display.strftime('%d-%m-%Y') if expiry_date_display else ''
                price_display = f"{price:.2f}"
                initial_qty_display = f"{initial_qty:.3f}"
                current_qty_display = f"{current_qty:.3f}"

                # ... (create table items: id_item, name_item, etc.) ...
                id_item = QTableWidgetItem()
                id_item.setData(Qt.ItemDataRole.UserRole, entry_id)
                id_item.setData(Qt.ItemDataRole.DisplayRole, str(entry_id))
                name_item = QTableWidgetItem(name)
                doc_item = QTableWidgetItem(po_dokumentu)
                date_item = QTableWidgetItem(purchase_date_display_str)
                price_item = QTableWidgetItem(price_display)
                price_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                initial_qty_item = QTableWidgetItem(initial_qty_display)
                initial_qty_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                current_qty_item = QTableWidgetItem(current_qty_display)
                current_qty_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                unit_item = QTableWidgetItem(unit)
                unit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                market_item = QTableWidgetItem(market_name)
                expiry_item = QTableWidgetItem(expiry_date_display_str)

                row_items = [id_item, name_item, doc_item, date_item, price_item, initial_qty_item,
                             current_qty_item, unit_item, market_item, expiry_item]

                # --- Apply Formatting ---
                apply_bg_color = None
                # Default to theme's text color
                apply_text_color = default_text_color
                tooltip_text = ""

                if current_qty < low_stock_threshold:
                    # --- Use a more distinct red ---
                    apply_bg_color = QColor(255, 100, 100) # <<< CHANGED COLOR HERE
                    # --- Keep text black ---
                    apply_text_color = QColor(Qt.GlobalColor.black)
                    tooltip_text = f"Na izmaku zaliha! (< {low_stock_threshold:.3f} {unit})"
                elif expiry_date_display and expiry_date_display < today_date:
                    apply_bg_color = QColor(255, 180, 180, 200) # Darker Red for expired (Can adjust too if needed)
                    apply_text_color = QColor(Qt.GlobalColor.black)
                    tooltip_text = f"ROK ISTEKAO! ({expiry_date_display_str})"
                elif expiry_date_display and (expiry_date_display - today_date).days <= 7:
                    apply_bg_color = QColor(255, 255, 190) # Yellow for expiring soon
                    apply_text_color = QColor(Qt.GlobalColor.black) # Black text on yellow
                    tooltip_text = f"Rok ističe uskoro! ({expiry_date_display_str})"

                # Apply colors and tooltip to all visible items in the row
                name_item.setToolTip(tooltip_text)
                # Loop through visible columns (index 1 to end)
                for col_idx in range(1, self.supplies_table.columnCount()):
                    item = row_items[col_idx]
                    if item: # Check if item exists just in case
                        if apply_bg_color:
                            item.setBackground(apply_bg_color)
                        # No explicit else for background needed if relying on alternating rows
                        # Always set text color - either theme default or black for highlighted rows
                        item.setForeground(apply_text_color)

                # Populate row in the table
                for col_idx, item in enumerate(row_items):
                    self.supplies_table.setItem(row_idx, col_idx, item)


            self.supplies_table.setSortingEnabled(True)
            print("Supplies table refreshed.")

        except Exception as e:
            print(f"Error refreshing supplies table: {e}")
            traceback.print_exc()
            QMessageBox.critical(self, "Greška", f"Nije moguće osvježiti tabelu zaliha: {e}")
            if not self.supplies_table.isSortingEnabled():
                self.supplies_table.setSortingEnabled(True)

    def handle_add_supply(self):
        """Handles the 'Add Supply' button click, adjusting price if unit is g or ml."""
        print("Attempting to add supply...")
        name = self.supply_name_input.text().strip()
        po_dokumentu = self.po_dokumentu_input.text().strip()
        purchase_qdate = self.purchase_date_input.date()

        # Get the price as entered by the user
        entered_price = self.price_input.value()  # Price assumed by user to be per kg/L

        quantity = self.quantity_input.value()
        unit = self.unit_input.currentText()
        market_id = self.market_input.currentData()
        expiry_qdate = self.expiry_date_input.date()

        # --- VVV PRICE ADJUSTMENT LOGIC VVV ---
        price_to_store = entered_price
        if unit == 'g':
            if entered_price > 0:  # Avoid division by zero
                price_to_store = entered_price / 1000.0  # Convert price from per kg to per g
            print(
                f"DEBUG ADD SUPPLY: Unit is 'g'. Original price (per kg): {entered_price}, Stored price (per g): {price_to_store}")
        elif unit == 'ml':
            if entered_price > 0:  # Avoid division by zero
                price_to_store = entered_price / 1000.0  # Convert price from per L to per ml
            print(
                f"DEBUG ADD SUPPLY: Unit is 'ml'. Original price (per L): {entered_price}, Stored price (per ml): {price_to_store}")
        # For 'kg', 'l', 'kom', price_to_store remains entered_price
        # --- ^^^ END PRICE ADJUSTMENT LOGIC ^^^ ---

        # --- Validation ---
        errors = []
        if not name: errors.append("• Naziv zalihe ne može biti prazan.")
        if quantity <= 0: errors.append("• Količina mora biti pozitivna.")
        # price_to_store will be used for DB, entered_price was for user input context
        if price_to_store < 0: errors.append(
            "• Cijena ne može biti negativna.")  # Should not happen if entered_price >=0
        if not purchase_qdate.isValid(): errors.append("• Datum kupovine nije validan.")

        if errors:
            QMessageBox.warning(self, "Greška Unosa", "Molimo ispravite sljedeće greške:\n\n" + "\n".join(errors))
            return

        try:
            purchase_dt = purchase_qdate.toPyDate()
            expiry_dt = expiry_qdate.toPyDate() if expiry_qdate.isValid() else None
        except AttributeError:
            purchase_dt = purchase_qdate.toPython()
            expiry_dt = expiry_qdate.toPython() if expiry_qdate.isValid() else None

        if expiry_dt and expiry_dt < purchase_dt:
            QMessageBox.warning(self, "Greška Unosa", "Rok trajanja ne može biti prije datuma kupovine.")
            return

        try:
            entry_id = database_manager.add_supply_purchase(
                name,
                price_to_store,  # Pass the adjusted price
                quantity,
                unit,
                market_id,
                purchase_dt,
                expiry_dt,
                po_dokumentu=po_dokumentu
            )
            if entry_id is not None:
                self.status_update_signal.emit(f"Zaliha '{name}' uspješno dodana (ID: {entry_id}).")
                self.clear_supply_inputs()
                self.refresh_supplies_table()
                self.supplies_updated_signal.emit()
            else:
                QMessageBox.critical(self, "Greška Baze", "Nije moguće dodati zalihu. Provjerite konzolu za detalje.")
        except Exception as e:
            print(f"Unexpected error in handle_add_supply: {e}")
            traceback.print_exc()
            QMessageBox.critical(self, "Greška Programa", f"Dogodila se neočekivana greška: {e}")

    def handle_remove_supply(self):
        """Handles the 'Remove Selected' button click.
        Attempts to delete the entry. If deletion fails due to being used in a meal,
        it sets the current_quantity to 0 instead.
        """
        print("DEBUG REMOVE/ZERO: Remove Supply button clicked.")
        selected_items = self.supplies_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite barem jedan red za uklanjanje.")
            return

        selected_rows = sorted(list(set(item.row() for item in selected_items)), reverse=True)

        # Keep the same confirmation message, as the user *intends* to remove.
        confirm_msg = (f"Da li ste sigurni da želite ukloniti/nulirati odabranih {len(selected_rows)} stavki zaliha?\n\n"
                       "Napomena: Ako se stavka koristi u obroku, količina će biti postavljena na 0 umjesto brisanja.") # Added note

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle('Potvrda Uklanjanja/Nuliranja') # Updated title slightly
        msg_box.setText(confirm_msg)
        msg_box.setIcon(QMessageBox.Icon.Warning) # Changed icon to Warning
        da_button = msg_box.addButton("Da", QMessageBox.ButtonRole.YesRole)
        ne_button = msg_box.addButton("Ne", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(ne_button)
        msg_box.exec()

        if msg_box.clickedButton() == da_button:
            processed_count = 0
            zeroed_count = 0
            deleted_count = 0
            error_ids = []
            action_occurred = False

            for row_idx in selected_rows:
                id_item = self.supplies_table.item(row_idx, 0)
                name_item = self.supplies_table.item(row_idx, 1) # Get name for messages
                supply_name = name_item.text() if name_item else f"Red {row_idx}"

                if id_item:
                    entry_id = id_item.data(Qt.ItemDataRole.UserRole)
                    if entry_id and isinstance(entry_id, int):
                        print(f"  Processing row {row_idx}, ID {entry_id} ('{supply_name}')")
                        processed_count += 1
                        action_occurred = True # Mark that we are processing an item
                        try:
                            # 1. Attempt to delete first
                            print(f"    Attempting delete for ID {entry_id}")
                            delete_success = database_manager.delete_supply_entry(entry_id)

                            if delete_success:
                                print(f"    Successfully DELETED ID {entry_id}")
                                deleted_count += 1
                            else:
                                # 2. If deletion failed (likely due to FK constraint), try setting quantity to 0
                                print(f"    Deletion failed (likely in use). Attempting to set quantity to 0 for ID {entry_id}")
                                adjust_reason = "Automatsko nuliranje (pokušaj brisanja korištene stavke)"
                                # Make sure adjust_stock_quantity returns a boolean
                                adjust_success = database_manager.adjust_stock_quantity(
                                    supply_entry_id=entry_id,
                                    new_quantity=0.0,
                                    reason=adjust_reason
                                )
                                if adjust_success:
                                     print(f"    Successfully set quantity to 0 for ID {entry_id}")
                                     zeroed_count += 1
                                else:
                                     print(f"    ERROR: Failed to set quantity to 0 for ID {entry_id} after delete failed.")
                                     error_ids.append(f"{entry_id} (Greška Nuliranja)") # Specific error

                        except Exception as e:
                            print(f"    ERROR processing ID {entry_id}: {e}")
                            import traceback
                            traceback.print_exc()
                            error_ids.append(f"{entry_id} (Neočekivana Greška)")
                    else:
                        print(f"  Error: Could not retrieve valid ID from selected row {row_idx}. Data: {entry_id}")
                        error_ids.append(f"Red {row_idx} (ID Greška)")
                else:
                    print(f"  Error: No item found at row {row_idx}, col 0.")
                    error_ids.append(f"Red {row_idx} (Stavka Greška)")

            # --- Refresh and Report Status ---
            print("DEBUG REMOVE/ZERO: Refreshing table after processing.")
            self.refresh_supplies_table() # Refresh shows immediate effect (item disappears or has 0 qty)

            if action_occurred:
                print("DEBUG REMOVE/ZERO: Emitting supplies_updated_signal.")
                self.supplies_updated_signal.emit() # Update other tabs

            status_parts = []
            if deleted_count > 0:
                status_parts.append(f"{deleted_count} obrisano")
            if zeroed_count > 0:
                 status_parts.append(f"{zeroed_count} nulirano (korišteno)")
            if status_parts:
                 final_status = ", ".join(status_parts) + "."
                 print(f"DEBUG REMOVE/ZERO: Emitting status: {final_status}")
                 self.status_update_signal.emit(final_status)

            if error_ids:
                warning_msg = "Došlo je do greške pri obradi sljedećih stavki:\n" + ', '.join(error_ids)
                print(f"DEBUG REMOVE/ZERO: Showing warning for errors: {error_ids}")
                QMessageBox.warning(self, "Greška Obrade", warning_msg)

        else: # User clicked "Ne"
            print("DEBUG REMOVE/ZERO: Action cancelled by user.")


    def handle_open_add_market_dialog(self):
        """Opens the dialog to add a new market and handles the result."""
        dialog = AddMarketDialog(self) # Dialog title is already Serbian
        if dialog.exec():
            market_name = dialog.get_market_name()
            if not market_name:
                QMessageBox.warning(self, "Greška Unosa", "Naziv marketa ne može biti prazan.")
                return

            print(f"Adding market via dialog: '{market_name}'")
            try:
                new_market_id = database_manager.add_market(market_name)
                if new_market_id is not None:
                    # --- Emit signal instead of QMessageBox ---
                    self.status_update_signal.emit(f"Market '{market_name}' dodan/pronađen (ID: {new_market_id}).")
                    # ------------------------------------------
                    self.load_markets_into_combobox()
                    index_to_select = self.market_input.findData(new_market_id)
                    if index_to_select != -1: self.market_input.setCurrentIndex(index_to_select)
                    else: print(f"Warn: Could not find market ID {new_market_id} in combobox.")
                else:
                    QMessageBox.critical(self, "Greška Baze", f"Nije moguće dodati market '{market_name}'.")
            except Exception as e:
                 print(f"Error adding market: {e}")
                 QMessageBox.critical(self, "Greška Programa", f"Greška kod dodavanja marketa: {e}")
        else:
             print("Add Market dialog cancelled.")


    def _handle_edit_supply(self):
        """Handles the 'Edit Selected' button click."""
        print("DEBUG EDIT: Edit Supply button clicked.")
        selected_items = self.supplies_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite red koji želite izmijeniti.")
            return

        selected_rows = list(set(item.row() for item in selected_items))
        if len(selected_rows) != 1:
             QMessageBox.warning(self, "Više Redova", "Molimo odaberite samo jedan red za izmjenu.")
             return
        selected_row_index = selected_rows[0]

        id_item = self.supplies_table.item(selected_row_index, 0)
        if not id_item:
             QMessageBox.critical(self, "Greška Programa", f"Nije moguće dohvatiti ID iz reda {selected_row_index}.")
             return
        supply_id_to_edit = id_item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(supply_id_to_edit, int) or supply_id_to_edit <= 0:
             QMessageBox.critical(self, "Greška Programa", f"Pronađen nevalidan ID ({supply_id_to_edit}) u redu {selected_row_index}.")
             return

        print(f"DEBUG EDIT: Editing supply ID: {supply_id_to_edit}")
        try:
            # Fetch details needed for the dialog
            current_details = database_manager.get_supply_details(supply_id_to_edit)
            if not current_details:
                QMessageBox.critical(self, "Greška Baze", f"Nije moguće pronaći detalje za ID {supply_id_to_edit}.")
                self.refresh_supplies_table(); return # Refresh table if item vanished
            markets = database_manager.get_all_markets()
        except Exception as e:
            QMessageBox.critical(self, "Greška Baze", f"Greška prilikom dohvatanja detalja:\n{e}"); return

        # Create and show the dialog
        dialog = EditSupplyDialog(current_details, markets, self)
        if dialog.exec():
            print("DEBUG EDIT: Edit dialog accepted.")
            # Get the validated data back from the dialog
            edited_data = dialog.get_edited_data() # This now includes 'po_dokumentu'
            if edited_data is None:
                print("DEBUG EDIT: Edited data validation failed in dialog.")
                return # Don't proceed if validation failed

            try:
                # The 'current_qty' in edited_data is the *original* one, which is needed by the DB function
                original_current_qty = edited_data['current_qty']

                # --- Check initial vs current quantity logic ---
                # (Validation moved primarily into the dialog's get_edited_data,
                #  but keep critical checks here if needed)
                if edited_data['initial_qty'] < original_current_qty - 0.0001:
                     QMessageBox.critical(self, "Greška Unosa",
                                          f"Početna količina ({edited_data['initial_qty']:.3f}) ne može biti manja "
                                          f"od trenutne ({original_current_qty:.3f}). "
                                          "Podesite trenutnu količinu koristeći dugme 'Podesi Količinu' ako je potrebno.")
                     return # Stop the update

                print(f"DEBUG EDIT: Calling update_supply_entry for ID {supply_id_to_edit}")
                # --- MODIFIED CALL TO INCLUDE po_dokumentu ---
                success = database_manager.update_supply_entry(
                    supply_entry_id=supply_id_to_edit,
                    name=edited_data['name'],
                    purchase_dt=edited_data['purchase_dt'],
                    price=edited_data['price'],
                    initial_qty=edited_data['initial_qty'],
                    current_qty=original_current_qty, # Pass the *original* current quantity
                    unit=edited_data['unit'],
                    market_id=edited_data['market_id'],
                    expiry_dt=edited_data['expiry_dt'],
                    po_dokumentu=edited_data['po_dokumentu'] # <<< PASS THE NEW ARGUMENT
                )
                # --- END MODIFICATION ---

                if success:
                    self.status_update_signal.emit(f"Zaliha ID:{supply_id_to_edit} uspješno izmijenjena.")
                    self.refresh_supplies_table()
                    self.supplies_updated_signal.emit() # Notify other tabs
                else:
                    QMessageBox.critical(self, "Greška Baze", "Nije moguće izmijeniti podatke. Provjerite konzolu.")
            except KeyError as ke:
                 print(f"ERROR EDIT: Missing key in edited_data: {ke}"); traceback.print_exc()
                 QMessageBox.critical(self, "Greška Programa", f"Greška u podacima iz dijaloga za izmjenu (nedostaje: {ke}).")
            except Exception as e:
                print(f"Unexpected error during DB update call: {e}"); traceback.print_exc()
                QMessageBox.critical(self, "Greška Programa", f"Neočekivana greška kod izmjene zaliha:\n{e}")
        else:
            print(f"DEBUG EDIT: Edit dialog cancelled for ID {supply_id_to_edit}.")


    def _handle_adjust_stock(self):
        """Handles the 'Adjust Quantity' button click."""
        print("--- Handling Adjust Stock ---")
        selected_items = self.supplies_table.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite red za koji želite podesiti količinu.")
            print("--- Finished Handling Adjust Stock (No selection) ---"); return

        selected_rows = list(set(item.row() for item in selected_items))
        if len(selected_rows) != 1:
             QMessageBox.warning(self, "Više Redova", "Molimo odaberite samo jedan red za podešavanje količine.")
             print("--- Finished Handling Adjust Stock (Multiple rows selected) ---"); return
        selected_row_index = selected_rows[0]

        id_item = self.supplies_table.item(selected_row_index, 0)
        if not id_item:
             QMessageBox.critical(self, "Greška Programa", f"Nije moguće dohvatiti ID iz reda {selected_row_index}.")
             print("--- Finished Handling Adjust Stock (ID item missing) ---"); return
        supply_id_to_adjust = id_item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(supply_id_to_adjust, int) or supply_id_to_adjust <= 0:
             QMessageBox.critical(self, "Greška Programa", f"Pronađen nevalidan ID ({supply_id_to_adjust}) u redu {selected_row_index}.")
             print("--- Finished Handling Adjust Stock (Invalid ID) ---"); return

        print(f"DEBUG ADJUST: Adjusting stock for supply ID: {supply_id_to_adjust}")
        item_name, current_qty, initial_qty, unit = None, 0.0, 0.0, ''
        try:
            print("DEBUG ADJUST: Fetching details from DB...")
            details = database_manager.get_supply_details(supply_id_to_adjust)
            if not details:
                QMessageBox.critical(self, "Greška Baze", f"Nije moguće pronaći detalje za ID {supply_id_to_adjust} u bazi.")
                self.refresh_supplies_table()
                print("--- Finished Handling Adjust Stock (Details not found) ---"); return
            item_name = details.get('supply_name', 'N/A'); current_qty = details.get('current_quantity', 0.0)
            initial_qty = details.get('initial_quantity', 0.0); unit = details.get('unit', '?')
            print(f"DEBUG ADJUST: Extracted Details: Name='{item_name}', CurQty={current_qty}, InitQty={initial_qty}, Unit='{unit}'")
        except Exception as e:
             QMessageBox.critical(self, "Greška Baze", f"Greška prilikom dohvatanja detalja zaliha:\n{e}")
             print("--- Finished Handling Adjust Stock (DB fetch exception) ---"); return

        print(f"DEBUG ADJUST: *** Preparing to create AdjustStockDialog ***")
        try:
            dialog = AdjustStockDialog(item_name, current_qty, initial_qty, unit, self) # Dialog title already Serbian
            print(f"DEBUG ADJUST: *** AdjustStockDialog INSTANCE CREATED successfully. Preparing to show (exec)... ***")
            dialog_result = dialog.exec()
            print(f"DEBUG ADJUST: *** dialog.exec() finished. Result Code: {dialog_result} (Accepted={QDialog.DialogCode.Accepted}) ***")

            if dialog_result == QDialog.DialogCode.Accepted:
                print("DEBUG ADJUST: Adjust dialog accepted by user.")
                adjustment_details = dialog.get_adjustment_details()
                if adjustment_details is None:
                    print("ERROR ADJUST: get_adjustment_details returned None after dialog was accepted!")
                    QMessageBox.critical(self, "Greška Programa", "Došlo je do greške prilikom preuzimanja podataka iz dijaloga.")
                    print("--- Finished Handling Adjust Stock (Error getting details from accepted dialog) ---"); return

                new_quantity = adjustment_details['new_quantity']; reason = adjustment_details['reason']
                print(f"  New Quantity: {new_quantity}, Reason: '{reason}'")
                try:
                    print(f"DEBUG ADJUST: Calling database_manager.adjust_stock_quantity for ID {supply_id_to_adjust}")
                    success = database_manager.adjust_stock_quantity(
                        supply_entry_id=supply_id_to_adjust, new_quantity=new_quantity, reason=reason
                    )
                    if success:
                        # --- Emit signal instead of QMessageBox ---
                        self.status_update_signal.emit(f"Količina za '{item_name}' podešena na {new_quantity:.3f} {unit}.")
                        # ------------------------------------------
                        self.refresh_supplies_table()
                        self.supplies_updated_signal.emit()
                    else:
                        QMessageBox.critical(self, "Greška Baze", "Nije moguće podesiti količinu. Provjerite konzolu.")
                except Exception as db_e:
                    print(f"Unexpected error during DB adjust call: {db_e}"); traceback.print_exc()
                    QMessageBox.critical(self, "Greška Programa", f"Neočekivana greška kod podešavanja količine:\n{db_e}")
            else: print(f"DEBUG ADJUST: Adjust dialog cancelled or closed for ID {supply_id_to_adjust}.")
        except Exception as e:
             print(f"CRITICAL ERROR creating or executing AdjustStockDialog: {e}"); traceback.print_exc()
             QMessageBox.critical(self, "Greška Programa", f"Došlo je do greške prilikom otvaranja dijaloga za podešavanje:\n{e}")
        print("--- Finished Handling Adjust Stock ---")

    def clear_supply_inputs(self):
        """Resets the supply input fields based on the selected radio button option."""
        print("Clearing supply input fields...")

        # Always clear these fields
        self.supply_name_input.clear()
        self.price_input.setValue(0.00)
        self.quantity_input.setValue(1.000)  # Reset to default quantity
        self.unit_input.setCurrentIndex(0)
        self.expiry_date_input.setDate(QDate())  # Reset expiry date to blank

        # Conditionally clear these fields based on radio button selection
        if self.clear_form_radio.isChecked():
            print("  'Clear form' selected. Clearing all relevant fields.")
            self.po_dokumentu_input.clear()
            self.purchase_date_input.setDate(QDate.currentDate())  # Reset date to today
            self.market_input.setCurrentIndex(0)  # Reset market to default/none
        else:  # 'Save form' must be checked
            print("  'Save form' selected. Preserving Document, Date, and Market.")
            # Do nothing for po_dokumentu_input, purchase_date_input, market_input

        # Set focus back to the first field for the next entry
        self.supply_name_input.setFocus()
        print("Supply input fields processed based on selection.")


    def _filter_supplies_table(self, text: str):
        """Filters the supplies table rows based on text entered in the search bar."""
        search_term = text.lower().strip()
        # print(f"DEBUG FILTER: Filtering table with term: '{search_term}'") # Less verbose now
        for row_index in range(self.supplies_table.rowCount()):
            name_item = self.supplies_table.item(row_index, 1)
            match = False
            if name_item:
                item_text = name_item.text().lower()
                if search_term in item_text: match = True
            self.supplies_table.setRowHidden(row_index, not match)
        # print("DEBUG FILTER: Filtering complete.") # Less verbose now

# --- Standalone Test Block (Optional) ---
# ... (keep if needed for UI testing) ...