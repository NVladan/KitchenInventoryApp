# ui/meals_tab.py

import sys
from datetime import date
import traceback # For detailed error printing

# --- PyQt6 Imports ---
from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QGridLayout,
    QFormLayout, QLineEdit, QTextEdit, QDateEdit, QDoubleSpinBox, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QAbstractItemView,
    QMessageBox, QHeaderView, QGroupBox, QSpacerItem, QSizePolicy,
    QDialog, QDialogButtonBox, QRadioButton, QButtonGroup, QApplication
)

from PyQt6.QtCore import Qt, QDate, QDateTime, pyqtSignal
from PyQt6.QtGui import QIcon, QColor

# --- Local Imports ---
try:
    import database_manager
except ImportError as e:
    # Simplified error handling: Print and re-raise
    print(f"CRITICAL ERROR: Could not import required modules in meals_tab.py: {e}")
    # Re-raising the original error is often better than trying complex UI handling here
    raise

REPORT_DATE_FORMAT = "%d-%m-%Y"

class MealsTab(QWidget):
    """Widget defining the UI and logic for the Meals Tab."""
    meal_saved_signal = pyqtSignal() # For inter-tab refresh (e.g., supplies)
    status_update_signal = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_meal_ingredients = []
        self._setup_ui()
        self._load_available_supplies()
        self._load_saved_meals_list()
        self._connect_signals()

    def _setup_ui(self):
        """Creates and arranges the UI elements for this tab."""
        main_layout = QVBoxLayout(self)

        # --- Top section: Meal Details and Ingredient Addition ---
        top_layout = QHBoxLayout()

        # --- Group 1: Meal Details ---
        meal_details_group = QGroupBox("Detalji Obroka") # Serbian Title
        meal_details_layout = QFormLayout(meal_details_group)

        self.meal_name_input = QLineEdit()
        self.meal_name_input.setPlaceholderText("Npr. Palačinke, Grah...")
        self.meal_date_input = QDateEdit(calendarPopup=True)
        self.meal_date_input.setDisplayFormat("dd-MM-yyyy")
        self.meal_date_input.setDate(QDate.currentDate())
        self.meal_notes_input = QLineEdit() # Keep as QLineEdit if single line is enough
        self.meal_notes_input.setPlaceholderText("Opcione napomene...")

        meal_details_layout.addRow("Naziv Obroka:*", self.meal_name_input) # Serbian Label
        meal_details_layout.addRow("Datum Pripreme:*", self.meal_date_input) # Serbian Label
        meal_details_layout.addRow("Napomene:", self.meal_notes_input) # Serbian Label

        # --- Group 2: Add Ingredient ---
        add_ingredient_group = QGroupBox("Dodaj Sastojak") # Serbian Title
        add_ingredient_layout = QVBoxLayout(add_ingredient_group)

        ingredient_selection_layout = QHBoxLayout()
        self.available_supplies_combo = QComboBox()
        self.available_supplies_combo.setPlaceholderText("Odaberite dostupnu zalihu...") # Serbian Placeholder
        self.available_supplies_combo.setToolTip(
            "Prikazuje samo zalihe kojih ima na stanju (> 0)\n"
            "Format: Naziv (Kupljeno DD-MM-YYYY, Dostupno X.XXX kg/l/kom...)"
        ) # Serbian Tooltip
        self.available_supplies_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        # Set a minimum width to prevent it being too small
        self.available_supplies_combo.setMinimumWidth(250)


        ingredient_selection_layout.addWidget(QLabel("Sastojak:")) # Serbian Label
        ingredient_selection_layout.addWidget(self.available_supplies_combo)
        add_ingredient_layout.addLayout(ingredient_selection_layout)

        quantity_layout = QHBoxLayout()
        self.ingredient_quantity_input = QDoubleSpinBox()
        self.ingredient_quantity_input.setDecimals(3)
        self.ingredient_quantity_input.setMinimum(0.001)
        self.ingredient_quantity_input.setMaximum(9999.999)
        self.ingredient_quantity_input.setToolTip("Unesite količinu sastojka za ovaj obrok") # Serbian Tooltip
        self.ingredient_quantity_input.setValue(0.100)
        self.ingredient_quantity_input.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.ingredient_unit_label = QLabel("---")
        self.ingredient_unit_label.setMinimumWidth(35) # Ensure space for units like 'kom'
        self.ingredient_unit_label.setStyleSheet("font-weight: bold;")

        self.add_ingredient_button = QPushButton("➕ Dodaj") # Serbian Text
        self.add_ingredient_button.setToolTip("Dodaj odabrani sastojak i količinu u listu ispod") # Serbian Tooltip

        quantity_layout.addWidget(QLabel("Količina:")) # Serbian Label
        quantity_layout.addWidget(self.ingredient_quantity_input)
        quantity_layout.addWidget(self.ingredient_unit_label)
        quantity_layout.addSpacerItem(QSpacerItem(10, 20, QSizePolicy.Policy.Expanding))
        quantity_layout.addWidget(self.add_ingredient_button)
        add_ingredient_layout.addLayout(quantity_layout)

        # Arrange Top Layout (Meal Details & Add Ingredient side-by-side)
        top_horizontal_layout = QHBoxLayout()
        top_horizontal_layout.addWidget(meal_details_group, 1)  # Give stretch factor
        top_horizontal_layout.addWidget(add_ingredient_group, 1) # Give stretch factor
        main_layout.addLayout(top_horizontal_layout)


        # --- Group 3: Current Meal's Ingredients Table ---
        current_ingredients_group = QGroupBox("Sastojci Trenutnog Obroka") # Serbian Title
        current_ingredients_layout = QVBoxLayout(current_ingredients_group)

        self.ingredients_table = QTableWidget()
        self.ingredients_table.setColumnCount(4)
        self.ingredients_table.setHorizontalHeaderLabels(
            ["ID Zalihe", "Naziv Sastojka", "Korištena Količina", "Jedinica"])  # Serbian Headers
        self.ingredients_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.ingredients_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.ingredients_table.setAlternatingRowColors(True)
        self.ingredients_table.verticalHeader().setVisible(False)
        self.ingredients_table.setColumnHidden(0, True)  # Hide supply_entry_id

        header_ingredients = self.ingredients_table.horizontalHeader()
        header_ingredients.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Name stretches
        header_ingredients.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Qty fits content
        header_ingredients.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)  # Unit fits content

        self.remove_ingredient_button = QPushButton("❌ Ukloni Sastojak")  # Serbian Text
        self.remove_ingredient_button.setToolTip("Ukloni odabrani sastojak iz liste za ovaj obrok")  # Serbian Tooltip

        ingredients_button_layout = QHBoxLayout()
        ingredients_button_layout.addStretch()
        ingredients_button_layout.addWidget(self.remove_ingredient_button)

        current_ingredients_layout.addWidget(self.ingredients_table)
        current_ingredients_layout.addLayout(ingredients_button_layout)

        main_layout.addWidget(current_ingredients_group)

        # --- Action Buttons for Current Meal ---
        current_meal_button_layout = QHBoxLayout()
        self.clear_meal_button = QPushButton(" Poništi Formu")  # Serbian Text
        self.clear_meal_button.setToolTip("Obriši sve unose za trenutni obrok")  # Serbian Tooltip
        self.save_meal_button = QPushButton("💾 Sačuvaj Obrok")  # Serbian Text
        self.save_meal_button.setToolTip("Sačuvaj trenutni obrok i ažuriraj stanje zaliha")  # Serbian Tooltip
        self.save_meal_button.setStyleSheet("font-weight: bold;")

        current_meal_button_layout.addWidget(self.clear_meal_button)
        current_meal_button_layout.addStretch()
        current_meal_button_layout.addWidget(self.save_meal_button)
        main_layout.addLayout(current_meal_button_layout)
        # --- End Action Buttons ---

        # --- SPACER ---
        main_layout.addSpacerItem(QSpacerItem(20, 15, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed))

        # --- Saved Meals List Section ---
        saved_meals_group = QGroupBox("Lista Sačuvanih Obroka")  # Serbian Title
        saved_meals_layout = QVBoxLayout(saved_meals_group)

        # Search Bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("🔍 Pretraga:"))  # Serbian Label
        self.saved_meal_search_input = QLineEdit()
        self.saved_meal_search_input.setPlaceholderText("Unesite naziv obroka za filtriranje...")  # Serbian Placeholder
        self.saved_meal_search_input.setClearButtonEnabled(True)
        search_layout.addWidget(self.saved_meal_search_input)
        saved_meals_layout.addLayout(search_layout)

        # Saved Meals Table
        self.saved_meals_table = QTableWidget()
        self.saved_meals_table.setColumnCount(3)  # ID, Name, Date
        self.saved_meals_table.setHorizontalHeaderLabels(["ID", "Naziv Obroka", "Datum Kreiranja"])  # Serbian Headers
        self.saved_meals_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.saved_meals_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.saved_meals_table.setAlternatingRowColors(True)
        self.saved_meals_table.verticalHeader().setVisible(False)
        self.saved_meals_table.setSortingEnabled(True)
        self.saved_meals_table.setColumnHidden(0, True)  # Hide Meal ID column

        header_saved_meals = self.saved_meals_table.horizontalHeader()
        header_saved_meals.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # Name stretches
        header_saved_meals.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)  # Date fits content

        saved_meals_layout.addWidget(self.saved_meals_table)

        # --- Edit/Delete Buttons for Saved Meals ---
        saved_meals_button_layout = QHBoxLayout()
        self.delete_meal_button = QPushButton("❌ Obriši Odabrani Obrok")
        self.delete_meal_button.setStyleSheet("color: orange;") # Warning color

        self.delete_meal_button.setToolTip("Obriši odabrani obrok iz istorije (vraća sastojke na stanje).")

        saved_meals_button_layout.addStretch() # Push buttons to the right
        saved_meals_button_layout.addWidget(self.delete_meal_button)
        saved_meals_layout.addLayout(saved_meals_button_layout)
        # --- End Edit/Delete Buttons ---

        main_layout.addWidget(saved_meals_group)


    def _connect_signals(self):
        """Connects widget signals to their handler slots."""
        # Ingredient form signals
        self.available_supplies_combo.currentIndexChanged.connect(self._update_ingredient_unit_and_max)
        self.add_ingredient_button.clicked.connect(self._handle_add_ingredient_to_list)
        self.remove_ingredient_button.clicked.connect(self._handle_remove_ingredient_from_list)

        # Meal action signals
        self.save_meal_button.clicked.connect(self._handle_save_meal)
        self.clear_meal_button.clicked.connect(self._handle_clear_meal_form)

        # Saved meals list signals
        self.saved_meal_search_input.textChanged.connect(self._filter_saved_meals_list)
        self.delete_meal_button.clicked.connect(self._handle_delete_meal)


    def _update_ingredient_unit_and_max(self, index: int):
        """Updates the unit label and quantity spinbox max based on combobox selection."""
        selected_data = self.available_supplies_combo.itemData(index)
        if selected_data and isinstance(selected_data, dict):
            unit = selected_data.get('unit', '---')
            available_qty = selected_data.get('current_qty', 9999.999)
            self.ingredient_unit_label.setText(unit)
            self.ingredient_quantity_input.setMaximum(available_qty)
            # Adjust default value logic if needed, ensure it doesn't exceed max
            current_default = 0.100
            max_safe_default = min(current_default, available_qty)
            if available_qty > 0: # Only set value if stock available
                 self.ingredient_quantity_input.setValue(max_safe_default)
            else: # Disable or set to 0 if no stock
                 self.ingredient_quantity_input.setValue(0)

        else:
            self.ingredient_unit_label.setText("---")
            self.ingredient_quantity_input.setMaximum(9999.999)
            self.ingredient_quantity_input.setValue(0.100) # Reset default


    def _load_available_supplies(self):
        """Fetches available supplies from DB and populates the ingredient combobox."""
        print("Loading available supplies for meal ingredients...")
        try:
            supplies = database_manager.get_available_supply_entries()
            self.available_supplies_combo.blockSignals(True)
            self.available_supplies_combo.clear()
            self.available_supplies_combo.addItem("--- Odaberi Sastojak ---", None) # Serbian Placeholder

            if not supplies: print("No available supplies found.")
            else:
                for supply in supplies:
                    entry_id = supply.get('supply_entry_id')
                    name = supply.get('supply_name', '?'); purchase_date_str = supply.get('purchase_date')
                    current_qty = supply.get('current_quantity', 0.0); unit = supply.get('unit', '?')
                    if entry_id is None: print(f"Warning: Skipping supply entry with missing ID: {supply}"); continue

                    purchase_date_display = database_manager.db_string_to_date(purchase_date_str)
                    purchase_date_display_str = purchase_date_display.strftime('%d-%m-%Y') if purchase_date_display else 'N/A'
                    display_text = f"{name} (Kupljeno: {purchase_date_display_str}, Dostupno: {current_qty:.3f} {unit})"
                    item_data = {'id': entry_id, 'unit': unit, 'current_qty': current_qty, 'name': name}
                    self.available_supplies_combo.addItem(display_text, item_data)

            self.available_supplies_combo.setCurrentIndex(0)
            self._update_ingredient_unit_and_max(0) # Update based on placeholder initially

            print(f"Available supplies combobox populated with {self.available_supplies_combo.count()} items.")
        except Exception as e:
            print(f"Error loading available supplies into combobox: {e}")
            QMessageBox.warning(self, "Greška Baze", f"Nije moguće učitati dostupne zalihe: {e}")
        finally:
            self.available_supplies_combo.blockSignals(False)


    def _handle_add_ingredient_to_list(self):
        """Adds the selected ingredient and quantity to the temporary list and updates the table."""
        print("DEBUG: Add Ingredient button clicked!")
        current_index = self.available_supplies_combo.currentIndex()
        if current_index <= 0:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite sastojak iz liste.")
            return
        selected_data = self.available_supplies_combo.currentData()
        if selected_data is None:
             QMessageBox.critical(self, "Greška Programa", "Odabrana stavka nema pridružene podatke!")
             return

        entered_quantity = self.ingredient_quantity_input.value()
        available_quantity = selected_data.get('current_qty', 0.0)
        supply_id = selected_data.get('id'); supply_name = selected_data.get('name', 'Nepoznato')
        unit = selected_data.get('unit', '')

        print(f"  Selected Data: {selected_data}")
        print(f"  Entered Quantity: {entered_quantity} {unit}"); print(f"  Available Quantity: {available_quantity} {unit}")

        if entered_quantity <= 0:
            QMessageBox.warning(self, "Greška Unosa", "Količina mora biti pozitivna."); return
        if entered_quantity > available_quantity + 0.0001: # Use tolerance
            QMessageBox.warning(self, "Greška Unosa",
                                f"Tražena količina ({entered_quantity:.3f} {unit}) premašuje "
                                f"dostupnu ({available_quantity:.3f} {unit})."); return

        for existing_ingredient in self._current_meal_ingredients:
            if existing_ingredient.get('supply_entry_id') == supply_id:
                 QMessageBox.warning(self, "Dupli Unos", f"Sastojak '{supply_name}' je već dodat u listu.")
                 return

        ingredient_to_add = {'supply_entry_id': supply_id, 'name': supply_name, 'quantity_used': entered_quantity, 'unit': unit}
        self._current_meal_ingredients.append(ingredient_to_add)
        print(f"  Added to internal list: {ingredient_to_add}"); print(f"  Current ingredients list: {self._current_meal_ingredients}")
        self._update_current_ingredients_table()
        self.available_supplies_combo.setFocus()


    def _update_current_ingredients_table(self):
        """Clears and repopulates the ingredients_table based on _current_meal_ingredients list."""
        print("DEBUG: Updating current ingredients table...")
        self.ingredients_table.setSortingEnabled(False)
        self.ingredients_table.setRowCount(0)
        if not self._current_meal_ingredients:
            print("  No ingredients in current list."); self.ingredients_table.setSortingEnabled(True); return

        self.ingredients_table.setRowCount(len(self._current_meal_ingredients))
        for row_idx, ingredient in enumerate(self._current_meal_ingredients):
            supply_id = ingredient.get('supply_entry_id', -1); name = ingredient.get('name', 'N/A')
            quantity_used = ingredient.get('quantity_used', 0.0); unit = ingredient.get('unit', '?')
            quantity_display = f"{quantity_used:.3f}"

            id_item = QTableWidgetItem(); id_item.setData(Qt.ItemDataRole.UserRole, row_idx)
            id_item.setData(Qt.ItemDataRole.DisplayRole, str(supply_id))
            name_item = QTableWidgetItem(name)
            quantity_item = QTableWidgetItem(quantity_display)
            quantity_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            unit_item = QTableWidgetItem(unit)
            unit_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

            self.ingredients_table.setItem(row_idx, 0, id_item);
            self.ingredients_table.setItem(row_idx, 1, name_item)
            self.ingredients_table.setItem(row_idx, 2, quantity_item)
            self.ingredients_table.setItem(row_idx, 3, unit_item)

        self.ingredients_table.setSortingEnabled(True)
        print(f"  Table updated with {len(self._current_meal_ingredients)} ingredients.")


    def _handle_remove_ingredient_from_list(self):
        """Removes the selected ingredient from the temporary list and updates the table."""
        print("DEBUG: Remove ingredient button clicked!")
        selected_rows = self.ingredients_table.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite sastojak iz tabele koji želite ukloniti."); return
        if len(selected_rows) > 1:
             QMessageBox.warning(self, "Više Odabrano", "Molimo odaberite samo jedan red za uklanjanje."); return

        selected_row_index = selected_rows[0].row()
        id_item = self.ingredients_table.item(selected_row_index, 0)
        if id_item:
            list_index_to_remove = id_item.data(Qt.ItemDataRole.UserRole)
            if list_index_to_remove is not None and isinstance(list_index_to_remove, int) and 0 <= list_index_to_remove < len(self._current_meal_ingredients):
                try:
                    removed_item = self._current_meal_ingredients.pop(list_index_to_remove)
                    print(f"  Removed item at list index {list_index_to_remove}: {removed_item}")
                    self._update_current_ingredients_table()
                except IndexError:
                     print(f"  Error: Invalid list index ({list_index_to_remove}) derived from row {selected_row_index}. List length: {len(self._current_meal_ingredients)}")
                     QMessageBox.critical(self, "Greška Programa", "Greška pri uklanjanju sastojka (nevažeći indeks).")
                     self._update_current_ingredients_table()
            else:
                print(f"  Error: Invalid or non-integer list index ({list_index_to_remove}) found in selected row {selected_row_index}.")
                QMessageBox.critical(self, "Greška Programa", "Nije moguće pronaći indeks odabranog sastojka za brisanje.")
        else:
            print(f"  Error: Could not get item data from selected row {selected_row_index}, column 0.")
            QMessageBox.critical(self, "Greška Programa", "Nije moguće dohvatiti podatke odabranog reda.")


    def _clear_meal_form_inputs(self):
        """Clears all inputs related to the current meal form."""
        print("DEBUG: Clearing meal form inputs...")
        self.meal_name_input.clear();
        self.meal_date_input.setDate(QDate.currentDate())
        self.meal_notes_input.clear();
        self.available_supplies_combo.setCurrentIndex(0)
        self.ingredient_quantity_input.setValue(0.100);
        self._current_meal_ingredients.clear()
        self._update_current_ingredients_table();
        print("  Meal form cleared.")


    def _handle_save_meal(self):
        """Gathers meal data and ingredients, calls DB function to save, handles result."""
        print("--- Handling Save Meal ---")
        meal_name = self.meal_name_input.text().strip(); meal_qdate = self.meal_date_input.date()
        notes = self.meal_notes_input.text().strip(); ingredients_list = list(self._current_meal_ingredients)
        print(f"DEBUG SAVE: Gathered Name='{meal_name}', QDate='{meal_qdate}', Notes='{notes}'")
        print(f"DEBUG SAVE: Gathered Ingredients (list copy): {ingredients_list}")

        errors = []
        if not meal_name: errors.append("• Naziv obroka ne može biti prazan.")
        if not meal_qdate.isValid(): errors.append("• Datum pripreme nije validan.")
        if not ingredients_list: errors.append("• Obrok mora imati barem jedan sastojak.")
        if errors:
            QMessageBox.warning(self, "Greška Unosa", "Molimo ispravite sljedeće greške:\n\n" + "\n".join(errors))
            return

        try: meal_date = meal_qdate.toPyDate()
        except AttributeError: meal_date = meal_qdate.toPython()
        print(f"DEBUG SAVE: Converted Date='{meal_date}'")

        print("DEBUG SAVE: *** Preparing to call database_manager.save_meal_and_update_stock ***")
        try:
            notes_to_save = notes if notes else None
            success = database_manager.save_meal_and_update_stock(
                meal_name, meal_date, notes_to_save, ingredients_list
            )
            print(f"DEBUG SAVE: *** Returned from database_manager.save_meal_and_update_stock. Success: {success} ***")

            if success:
                print("DEBUG SAVE: Save successful. Clearing form and refreshing.")
                self.status_update_signal.emit(f"Obrok '{meal_name}' uspješno sačuvan.")
                self.meal_saved_signal.emit() # Signal for supplies refresh
                self._clear_meal_form_inputs()
                self._load_available_supplies()
                self._load_saved_meals_list() # Refresh saved meals list
            else:
                 print("DEBUG SAVE: Save failed (DB function returned False).")
                 QMessageBox.critical(self, "Greška Baze",
                                      f"Nije moguće sačuvati obrok '{meal_name}'.\n"
                                      "Mogući razlozi: Greška u podacima, ili nema dovoljno zaliha.\n"
                                      "Provjerite konzolu za detalje.")
        except Exception as e:
            print(f"DEBUG SAVE: *** Exception caught in _handle_save_meal: {e} ***")
            traceback.print_exc()
            QMessageBox.critical(self, "Greška Programa", f"Dogodila se neočekivana greška kod čuvanja obroka: {e}")
        finally:
            print("--- Finished Handling Save Meal ---")


    def _handle_clear_meal_form(self):
        """Handles the 'Clear Form' button click with custom buttons."""
        print("DEBUG: Clear Meal Form button clicked!")

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle('Potvrda')
        msg_box.setText('Da li ste sigurni da želite poništiti unos za ovaj obrok?')
        msg_box.setIcon(QMessageBox.Icon.Question)
        da_button = msg_box.addButton("Da", QMessageBox.ButtonRole.YesRole)
        ne_button = msg_box.addButton("Ne", QMessageBox.ButtonRole.NoRole)
        msg_box.setDefaultButton(ne_button)
        msg_box.exec()

        if msg_box.clickedButton() == da_button:
            self._clear_meal_form_inputs()
        else:
             print("  Clear form cancelled.")


    def _load_saved_meals_list(self):
        """Fetches saved meals from DB and populates the saved_meals_table."""
        print("DEBUG MEALS: Loading saved meals list...")
        try:
            self.saved_meals_table.setSortingEnabled(False)
            meals_summary = database_manager.get_all_meals_summary()
            self.saved_meals_table.setRowCount(0)

            if not meals_summary:
                print("DEBUG MEALS: No saved meals found.")
                self.saved_meals_table.setSortingEnabled(True)
                return

            self.saved_meals_table.setRowCount(len(meals_summary))
            for row_idx, meal in enumerate(meals_summary):
                meal_id = meal.get('meal_id', -1)
                name = meal.get('meal_name', 'N/A')
                creation_date_str_db = meal.get('creation_date')

                date_obj = database_manager.db_string_to_date(creation_date_str_db)
                date_display_str = date_obj.strftime(REPORT_DATE_FORMAT) if date_obj else 'N/A' # Use constant

                id_item = QTableWidgetItem(); id_item.setData(Qt.ItemDataRole.UserRole, meal_id)
                id_item.setData(Qt.ItemDataRole.DisplayRole, str(meal_id))
                name_item = QTableWidgetItem(name)
                date_item = QTableWidgetItem(date_display_str)
                date_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                self.saved_meals_table.setItem(row_idx, 0, id_item)
                self.saved_meals_table.setItem(row_idx, 1, name_item)
                self.saved_meals_table.setItem(row_idx, 2, date_item)

            self.saved_meals_table.setSortingEnabled(True)
            print(f"DEBUG MEALS: Saved meals table populated with {len(meals_summary)} meals.")

        except Exception as e:
            print(f"Error loading saved meals list: {e}")
            traceback.print_exc()
            QMessageBox.critical(self, "Greška", f"Nije moguće učitati listu sačuvanih obroka:\n{e}")
            if not self.saved_meals_table.isSortingEnabled():
                self.saved_meals_table.setSortingEnabled(True)


    def _filter_saved_meals_list(self, text: str):
        """Filters the saved_meals_table rows based on text entered in the search bar."""
        search_term = text.lower().strip()
        for row_index in range(self.saved_meals_table.rowCount()):
            name_item = self.saved_meals_table.item(row_index, 1) # Column 1 is Meal Name
            match = False
            if name_item:
                item_text = name_item.text().lower()
                if search_term in item_text:
                    match = True
            self.saved_meals_table.setRowHidden(row_index, not match)


    def _handle_delete_meal(self):
        """Handles deleting the selected saved meal and restoring stock."""
        print("DEBUG MEAL DELETE: Delete button clicked.")
        selected_rows = self.saved_meals_table.selectionModel().selectedRows()

        if not selected_rows:
            QMessageBox.warning(self, "Nije Odabrano", "Molimo odaberite obrok iz liste za brisanje.")
            return
        if len(selected_rows) > 1:
             QMessageBox.warning(self, "Više Odabrano", "Molimo odaberite samo jedan obrok za brisanje.")
             return

        selected_row_index = selected_rows[0].row()
        meal_id_item = self.saved_meals_table.item(selected_row_index, 0) # Get item from hidden ID column
        meal_name_item = self.saved_meals_table.item(selected_row_index, 1) # Get name for message

        if not meal_id_item or not meal_name_item:
             QMessageBox.critical(self, "Greška Programa", f"Nije moguće dohvatiti podatke iz reda {selected_row_index}.")
             return

        meal_id_to_delete = meal_id_item.data(Qt.ItemDataRole.UserRole)
        meal_name_to_delete = meal_name_item.text()

        if not isinstance(meal_id_to_delete, int) or meal_id_to_delete <= 0:
             QMessageBox.critical(self, "Greška Programa", f"Pronađen nevalidan ID ({meal_id_to_delete}) u redu {selected_row_index}.")
             return

        print(f"DEBUG MEAL DELETE: Attempting to delete Meal ID: {meal_id_to_delete}, Name: '{meal_name_to_delete}'")

        # --- Confirmation Dialog ---
        confirm_msg = (f"Da li ste sigurni da želite trajno obrisati obrok:\n\n"
                       f"'{meal_name_to_delete}' (ID: {meal_id_to_delete})?\n\n"
                       "Korišteni sastojci će biti vraćeni na stanje zaliha.")

        msg_box = QMessageBox(self)
        msg_box.setWindowTitle('Potvrda Brisanja Obroka')
        msg_box.setText(confirm_msg)
        msg_box.setIcon(QMessageBox.Icon.Warning) # Warning icon
        da_button = msg_box.addButton("Da, Obriši", QMessageBox.ButtonRole.YesRole) # Serbian "Yes, Delete"
        ne_button = msg_box.addButton("Ne", QMessageBox.ButtonRole.NoRole)     # Serbian "No"
        msg_box.setDefaultButton(ne_button)
        msg_box.exec()
        # --- End Confirmation Dialog ---

        if msg_box.clickedButton() == da_button:
            print(f"  User confirmed deletion for Meal ID: {meal_id_to_delete}")
            try:
                # Call the database function to delete and restore stock
                success = database_manager.delete_meal_and_restore_stock(meal_id_to_delete)

                if success:
                    print(f"  Successfully deleted Meal ID: {meal_id_to_delete} and restored stock.")
                    self.status_update_signal.emit(f"Obrok '{meal_name_to_delete}' obrisan, zalihe vraćene.")
                    # Refresh UI elements
                    self._load_saved_meals_list()      # Refresh this tab's list
                    self._load_available_supplies()  # Refresh the dropdown (stock changed)
                    # Emit signal to tell SuppliesTab to refresh (reuse existing signal)
                    self.meal_saved_signal.emit()
                else:
                    # DB function returned False, specific error should have been logged there
                    print(f"  ERROR: delete_meal_and_restore_stock returned False for Meal ID: {meal_id_to_delete}")
                    QMessageBox.critical(self, "Greška Brisanja", f"Nije moguće obrisati obrok '{meal_name_to_delete}'. Provjerite konzolu za detalje.")

            except Exception as e:
                # Catch unexpected errors during the process
                print(f"  ERROR: Unexpected exception during meal deletion process for ID {meal_id_to_delete}: {e}")
                traceback.print_exc()
                QMessageBox.critical(self, "Greška Programa", f"Neočekivana greška prilikom brisanja obroka:\n{e}")
        else:
            print(f"  User cancelled deletion for Meal ID: {meal_id_to_delete}")
