# ui/reports_tab.py

import sys
import os
import platform # To check the operating system
import subprocess # To run external commands for opening files
import settings_manager
import shutil # For file copying
from datetime import date, datetime
from utils import resource_path

# --- PyQt6 Imports ---
from PyQt6.QtWidgets import (
    QWidget, QLabel, QVBoxLayout, QHBoxLayout, QFormLayout,
    QDateEdit, QPushButton, QGroupBox, QSpacerItem, QSizePolicy,
    QFileDialog, QMessageBox, QApplication # Added QApplication for restore exit
)
# --- Add pyqtSignal ---
from PyQt6.QtCore import Qt, QDate, QDateTime, pyqtSignal
# ----------------------
from PyQt6.QtGui import QIcon # Optional

# --- Local Imports & PDF Library ---
try:
    import database_manager
    # Make sure fpdf2 is installed: pip install fpdf2
    from fpdf import FPDF
except ImportError as e:
    print(f"CRITICAL ERROR: Could not import required modules in reports_tab.py: {e}")
    raise

# --- Constants ---
REPORT_DATE_FORMAT = "%d-%m-%Y"
# --- Font Paths (IMPORTANT: Adjust if needed) ---
try:
    # Define the relative path from the project root
    FONT_PATH = resource_path(os.path.join('fonts', 'DejaVuSans.ttf'))
    FONT_PATH_BOLD = resource_path(os.path.join('fonts', 'DejaVuSans-Bold.ttf'))

    # Keep the checks (they should now point to the correct location at runtime)
    if not os.path.exists(FONT_PATH): print(f"WARNING: Font file not found at expected location: {FONT_PATH}")
    if not os.path.exists(FONT_PATH_BOLD): print(f"WARNING: Bold font file not found at expected location: {FONT_PATH_BOLD}")
except Exception as path_error:
    print(f"Error determining font paths: {path_error}")
    # Fallback might not work correctly when bundled, relying on resource_path is better
    FONT_PATH = 'fonts/DejaVuSans.ttf' # Relative fallback might fail
    FONT_PATH_BOLD = 'fonts/DejaVuSans-Bold.ttf'

# --- Custom PDF Class ---
class ReportPDF(FPDF):
    # Remove class attribute: _fonts_added = False
    _font_path = FONT_PATH      # Keep path constants as class attributes
    _font_path_bold = FONT_PATH_BOLD

    def __init__(self, orientation='P', unit='mm', format='A4'):
        super().__init__(orientation, unit, format)
        # ADD this instance variable, initialized to False
        self._instance_fonts_loaded = False
        self._add_fonts() # Call font loading for THIS instance

    def _add_fonts(self):
        """Adds DejaVu fonts FOR THIS INSTANCE if they exist."""
        # REMOVE the check based on the class attribute:
        # if ReportPDF._fonts_added: return

        font_path_reg = self._font_path
        font_path_bld = self._font_path_bold
        added_regular = False
        # added_bold = False # Not strictly needed to track separately here

        try:
            # Try adding Regular Font
            if os.path.exists(font_path_reg):
                self.add_font('DejaVu', '', font_path_reg, uni=True)
                # Optional: Add instance id for clearer debugging if needed
                print(f"DEBUG PDF (Instance {id(self)}): Added DejaVu Regular font")
                added_regular = True
            else:
                print(f"ERROR PDF (Instance {id(self)}): Regular font file NOT FOUND at: {font_path_reg}")

            # Try adding Bold Font (only attempt if Regular was potentially added)
            # No need to skip if regular failed, add_font handles missing file gracefully if check passes
            if os.path.exists(font_path_bld):
                 self.add_font('DejaVu', 'B', font_path_bld, uni=True)
                 print(f"DEBUG PDF (Instance {id(self)}): Added DejaVu Bold font")
                 # added_bold = True
            else:
                 print(f"INFO PDF (Instance {id(self)}): Optional Bold font file NOT FOUND at: {font_path_bld}")

            # Set the INSTANCE variable based ONLY on regular font success
            # Because regular font is essential for basic rendering
            if added_regular:
                self._instance_fonts_loaded = True # Set instance flag
            else:
                 # Ensure flag is false if regular font failed
                 self._instance_fonts_loaded = False


        except Exception as e:
            print(f"ERROR PDF (Instance {id(self)}): Failed during add_font call: {e}")
            self._instance_fonts_loaded = False # Ensure flag is false on error
            import traceback
            traceback.print_exc()

    def header(self):
        # --- VVV ADD THIS CODE VVV ---
        # Define the path to the header image relative to the main script
        # Try 'header.jpg' or 'assets/header.jpg', adjust as needed
        image_path_relative = 'header.jpg' # Or 'assets/header.jpg'
        try:
            image_path = resource_path(image_path_relative) # Use resource_path for bundling compatibility
            print(f"DEBUG PDF Header: Trying image path: {image_path}")

            if os.path.exists(image_path):
                page_width = self.w - self.l_margin - self.r_margin
                # Set desired image width in mm (e.g., 50mm). Height will be calculated automatically.
                image_width_mm = 180
                # Calculate x position to center the image
                image_x = self.l_margin + (page_width - image_width_mm) / 2
                # Add image: x, y, width (height=0 for auto)
                self.image(image_path, x=image_x, y=8, w=image_width_mm)
                # Add some space below the image before the title starts
                self.ln(40) # Adjust this value (e.g., 20mm) as needed
            else:
                print(f"WARNING PDF Header: Image file not found at '{image_path}'. Header image skipped.")
                # Optionally, add a placeholder text if image is missing
                # self.set_font('DejaVu', '', 8)
                # self.cell(0, 10, '[Header Image Missing]', 0, 1, 'C')
                # self.ln(5) # Add some space even if image is missing

        except Exception as e:
            print(f"ERROR PDF Header: Could not add header image: {e}")
            # Optionally, add placeholder text on error
            # self.set_font('DejaVu', '', 8)
            # self.cell(0, 10, '[Error Loading Header Image]', 0, 1, 'C')
            # self.ln(5)

    def footer(self):
        # CHANGE the check to use the instance variable:
        if not self._instance_fonts_loaded:
            # Optional: Add instance ID to warning
            # print(f"WARN PDF (Instance {id(self)}): Footer skipped, fonts not loaded.")
            return
        # Keep the rest of the footer logic...
        try:
            self.set_y(-15)
            self.set_font('DejaVu', '', 8) # Use a known style (regular)
            page_num_text = f'Strana {self.page_no()}/{{nb}}'
            self.cell(0, 10, page_num_text, 0, 0, 'C')
        except Exception as e:
             print(f"Error generating footer: {e}") # Catch errors setting footer font

# --- ReportsTab Class ---
class ReportsTab(QWidget):
    """Widget defining the UI and logic for the Reports Tab."""
    # --- Define status signal ---
    status_update_signal = pyqtSignal(str)
    # -----------------------------

    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._connect_signals()

    def _setup_ui(self):
        """Creates and arranges the UI elements for this tab."""
        main_layout = QVBoxLayout(self)

        # --- Inventory Report Section ---
        inventory_group = QGroupBox("Izvještaj o Stanju Zaliha")
        inventory_layout = QVBoxLayout(inventory_group)
        self.generate_inventory_button = QPushButton("📊 Generiši PDF - Trenutno Stanje")
        self.generate_inventory_button.setToolTip("Kreiraj PDF fajl sa trenutnim stanjem svih zaliha (> 0 količina).")
        self.generate_inventory_button.setMinimumHeight(30)
        inventory_layout.addWidget(self.generate_inventory_button)
        main_layout.addWidget(inventory_group)

        # --- Meal History Report Section ---
        meals_group = QGroupBox("Izvještaj o Obrocima")
        meals_form_layout = QFormLayout(meals_group)
        self.meal_start_date_input = QDateEdit(calendarPopup=True)
        self.meal_start_date_input.setDisplayFormat("dd-MM-yyyy")
        today = QDate.currentDate()
        start_of_month = QDate(today.year(), today.month(), 1)
        self.meal_start_date_input.setDate(start_of_month)
        self.meal_end_date_input = QDateEdit(calendarPopup=True)
        self.meal_end_date_input.setDisplayFormat("dd-MM-yyyy")
        self.meal_end_date_input.setDate(today)
        self.generate_meals_button = QPushButton("🍲 Generiši PDF - Istorija Obroka")
        self.generate_meals_button.setToolTip("Kreiraj PDF fajl sa listom obroka pripremljenih u odabranom periodu.")
        self.generate_meals_button.setMinimumHeight(30)
        meals_form_layout.addRow("Datum Od:", self.meal_start_date_input)
        meals_form_layout.addRow("Datum Do:", self.meal_end_date_input)
        meals_form_layout.addRow(self.generate_meals_button)
        main_layout.addWidget(meals_group)

        # --- Backup & Restore Section ---
        backup_group = QGroupBox("Rezervna kopija / Učitavanje stare Baze Podataka")
        backup_layout = QVBoxLayout(backup_group)
        self.backup_db_button = QPushButton("💾 Kreiraj Kopiju Baze Podataka")
        self.backup_db_button.setToolTip("Sačuvaj kopiju kompletne baze podataka na sigurnu lokaciju.")
        self.backup_db_button.setMinimumHeight(30)
        self.restore_db_button = QPushButton("↩️ Učitaj Rezervnu Kopiju Baze Podataka")
        self.restore_db_button.setToolTip("ZAMIJENI trenutnu bazu sa odabranim backup fajlom.\n!!! SVI TRENUTNI PODACI ĆE BITI IZGUBLJENI !!!")
        self.restore_db_button.setMinimumHeight(30)
        self.restore_db_button.setStyleSheet("color: red; font-weight: bold;")
        backup_layout.addWidget(self.backup_db_button)
        backup_layout.addWidget(self.restore_db_button)
        main_layout.addWidget(backup_group)

        main_layout.addSpacerItem(QSpacerItem(20, 40, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding))
        print("DEBUG: ReportsTab _setup_ui finished creating widgets and adding them to layout.")

    def _connect_signals(self):
        """Connects button signals to handler slots."""
        self.generate_inventory_button.clicked.connect(self._handle_generate_inventory_pdf)
        self.generate_meals_button.clicked.connect(self._handle_generate_meal_history_pdf)
        self.backup_db_button.clicked.connect(self._handle_backup_database)
        self.restore_db_button.clicked.connect(self._handle_restore_database) # Ensure connection exists

    def _handle_generate_inventory_pdf(self):
        """
        Fetches individual stock data, calculates total values, asks for save location,
        and generates the detailed current inventory PDF in PORTRAIT orientation.
        """
        print("DEBUG: Generate Detailed Inventory PDF button clicked!")
        try:
            inventory_data = database_manager.get_individual_stock_report_data()
        except Exception as e:
            QMessageBox.critical(self, "Greška Baze", f"Nije moguće dohvatiti podatke o zalihama:\n{e}")
            return

        if not inventory_data:
            QMessageBox.information(self, "Info", "Nema trenutno dostupnih zaliha za prikaz u izvještaju.")
            return

        # --- Default Filename and Path ---
        today_str = date.today().strftime('%Y-%m-%d')
        default_filename = f"Inventar_Detaljno_Stanje_{today_str}.pdf"
        default_export_dir = settings_manager.get_setting('default_pdf_export_path', '')
        start_dir = default_export_dir if default_export_dir and os.path.isdir(default_export_dir) else ""
        initial_file_path = os.path.join(start_dir, default_filename) if start_dir else default_filename

        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Sačuvaj Detaljni Izvještaj o Zalihama",
            initial_file_path,
            "PDF Files (*.pdf);;All Files (*)"
        )

        if not save_path:
            print("DEBUG: PDF save cancelled by user.")
            return
        if not save_path.lower().endswith('.pdf'):
            save_path += '.pdf'
        print(f"DEBUG: Attempting to save detailed inventory report to: {save_path}")

        try:
            # --- VVV PDF Generation - Changed to Portrait VVV ---
            pdf = ReportPDF(orientation='P', unit='mm', format='A4')  # Changed to Portrait
            if not pdf._instance_fonts_loaded:
                raise RuntimeError("Font nije učitan. Provjerite da li postoji DejaVuSans.ttf.")

            # --- VVV Optional: Reduce margins slightly for more space VVV ---
            # Default margins are 10mm. Let's try 7mm.
            # pdf.set_margins(7, 7, 7) # Left, Top, Right
            # pdf.set_auto_page_break(True, 7) # Bottom margin for auto page break
            # --- ^^^ End Optional Margin Change ^^^ ---

            pdf.alias_nb_pages()
            pdf.add_page()  # Calls header() which adds the image

            # Report Title
            title_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
            pdf.set_font('DejaVu', title_style, 14)  # Slightly smaller title
            pdf.cell(0, 10, "Izvještaj o Detaljnom Stanju Zaliha", 0, 1, 'C')
            pdf.set_font('DejaVu', '', 9)  # Smaller date font
            current_date_str = datetime.now().strftime(REPORT_DATE_FORMAT)
            pdf.cell(0, 8, f"Datum generisanja: {current_date_str}", 0, 1, 'C')
            pdf.ln(6)  # Reduced space

            # --- VVV Table Headers - Adjusted for Portrait VVV ---
            header_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
            pdf.set_font('DejaVu', header_style, 8)  # Smaller header font

            # A4 Portrait width is 210mm. Usable width (e.g., 210 - 10 - 10 = 190mm if 10mm margins)
            # Or (210 - 7 - 7 = 196mm if 7mm margins)
            # Let's aim for ~190mm total width for columns
            col_width_id = 10  # Reduced
            col_width_name = 60  # Significantly reduced
            col_width_purch_date = 22  # Reduced
            col_width_unit = 12  # Reduced
            col_width_price_unit = 26  # Reduced
            col_width_qty = 25  # Reduced
            col_width_total_val = 35  # Reduced
            # Sum: 10+60+22+12+26+25+35 = 190

            header_height = 6  # Reduced header height
            table_start_x = pdf.get_x()

            pdf.cell(col_width_id, header_height, 'ID', border=1, ln=0, align='C')
            pdf.cell(col_width_name, header_height, 'Naziv Zalihe', border=1, ln=0, align='C')
            pdf.cell(col_width_purch_date, header_height, 'Datum Kup.', border=1, ln=0, align='C')  # Abbreviated
            pdf.cell(col_width_unit, header_height, 'Jed.', border=1, ln=0, align='C')
            pdf.cell(col_width_price_unit, header_height, 'Cijena/Jed.', border=1, ln=0, align='C')
            pdf.cell(col_width_qty, header_height, 'Količina', border=1, ln=0, align='C')
            pdf.cell(col_width_total_val, header_height, 'Uk. Vrijed.', border=1, ln=1, align='C')
            # --- ^^^ End Table Headers Adjustment ^^^ ---

            # --- VVV Table Data Rows - Adjusted font size VVV ---
            pdf.set_font('DejaVu', '', 8)  # Smaller data font
            fill_color = False
            pdf.set_fill_color(240, 240, 240)
            grand_total_value = 0.0

            for item in inventory_data:
                item_id = item.get('supply_entry_id', 'N/A')
                name = item.get('supply_name', 'N/A')
                purchase_date_str_db = item.get('purchase_date')
                unit = item.get('unit', 'N/A')
                price_per_unit = item.get('purchase_price', 0.0)
                current_quantity = item.get('current_quantity', 0.0)
                total_value = current_quantity * price_per_unit
                grand_total_value += total_value

                id_str = str(item_id)
                purchase_date_obj = database_manager.db_string_to_date(purchase_date_str_db)
                purch_date_display_str = purchase_date_obj.strftime(REPORT_DATE_FORMAT) if purchase_date_obj else 'N/A'

                # Adjust price display based on unit for g/ml, similar to meals report
                display_price_per_unit = price_per_unit
                display_unit_for_price = unit  # Unit for which the price is displayed
                if unit == 'g' and price_per_unit > 0:  # Assuming price stored is per g
                    pass  # Price is already per g
                elif unit == 'ml' and price_per_unit > 0:  # Assuming price stored is per ml
                    pass  # Price is already per ml
                # If you want to show price per kg/L even if stored per g/ml, you'd multiply here.
                # But for consistency with how data is stored now, this is probably fine.

                price_unit_str = f"{display_price_per_unit:.2f}"  # Standard 2 decimal for price/unit
                if unit in ['g',
                            'ml'] and display_price_per_unit < 0.1 and display_price_per_unit != 0:  # For very small per g/ml prices
                    price_unit_str = f"{display_price_per_unit:.4f}"  # Show more precision

                qty_str = f"{current_quantity:.3f}"

                total_value_str = f"{total_value:.2f}"

                pdf.set_x(table_start_x)
                pdf.cell(col_width_id, header_height, id_str, border=1, ln=0, align='C', fill=fill_color)
                pdf.cell(col_width_name, header_height, f" {name}", border=1, ln=0, align='L', fill=fill_color)
                pdf.cell(col_width_purch_date, header_height, purch_date_display_str, border=1, ln=0, align='C',
                         fill=fill_color)
                pdf.cell(col_width_unit, header_height, unit, border=1, ln=0, align='C', fill=fill_color)
                pdf.cell(col_width_price_unit, header_height, price_unit_str, border=1, ln=0, align='R',
                         fill=fill_color)
                pdf.cell(col_width_qty, header_height, qty_str, border=1, ln=0, align='R', fill=fill_color)
                pdf.cell(col_width_total_val, header_height, total_value_str, border=1, ln=1, align='R',
                         fill=fill_color)
                fill_color = not fill_color
            # --- ^^^ End Table Data Rows Adjustment ^^^ ---

            # Grand Total Row
            pdf.ln(1)
            total_label_width = col_width_id + col_width_name + col_width_purch_date + col_width_unit + col_width_price_unit + col_width_qty
            pdf.set_x(table_start_x)
            pdf.set_font('DejaVu', 'B', 9)  # Slightly smaller bold total
            pdf.cell(total_label_width, header_height, "UKUPNA VRIJEDNOST ZALIHA:", border="T", align='R', ln=0)
            pdf.cell(col_width_total_val, header_height, f"{grand_total_value:.2f} BAM", border="T", align='R', ln=1)

            # Output the PDF
            pdf.output(save_path)
            print(f"DEBUG: Detailed Inventory PDF report generated successfully at {save_path}")
            self.status_update_signal.emit(f"Detaljni izvještaj o zalihama sačuvan: {os.path.basename(save_path)}")
            self._open_file_externally(save_path)

        except Exception as e:
            print(f"ERROR during PDF Generation: {e}")
            import traceback
            traceback.print_exc()
            if isinstance(e, (FileNotFoundError, RuntimeError)) and "Font" in str(e):
                QMessageBox.critical(self, "Greška Fonta",
                                     f"Problem sa fontom:\n{e}\nProvjerite da li '{getattr(pdf, '_font_path', 'FONT_PATH')}' postoji.")
            else:
                QMessageBox.critical(self, "Greška Generisanja PDF-a", f"Došlo je do greške:\n{e}")

    def _handle_generate_meal_history_pdf(self):
        """
        Fetches meal data in range, calculates costs, asks for save path,
        generates meal history PDF with detailed ingredient costs,
        and converts units/prices for display where appropriate (kg->g, l->ml).
        """
        print("DEBUG: Generate Meal History PDF button clicked!")
        start_qdate = self.meal_start_date_input.date()
        end_qdate = self.meal_end_date_input.date()

        if not start_qdate.isValid() or not end_qdate.isValid():
            QMessageBox.warning(self, "Greška Datuma", "Molimo unesite validne datume.")
            return
        if start_qdate > end_qdate:
            QMessageBox.warning(self, "Greška Datuma", "Početni datum ne može biti nakon krajnjeg datuma.")
            return

        try:
            start_date, end_date = start_qdate.toPyDate(), end_qdate.toPyDate()
        except AttributeError:  # Fallback for older PyQt/Python versions
            start_date, end_date = start_qdate.toPython(), end_qdate.toPython()

        start_date_str_formatted = start_date.strftime(REPORT_DATE_FORMAT)
        end_date_str_formatted = end_date.strftime(REPORT_DATE_FORMAT)
        print(f"  Date range: {start_date_str_formatted} to {end_date_str_formatted}")

        try:
            meal_history_data = database_manager.get_meals_in_date_range(start_date, end_date)
        except Exception as e:
            QMessageBox.critical(self, "Greška Baze", f"Nije moguće dohvatiti istoriju obroka:\n{e}")
            return

        if not meal_history_data:
            QMessageBox.information(self, "Info",
                                    f"Nema pronađenih obroka u periodu od {start_date_str_formatted} do {end_date_str_formatted}.")
            return

        # --- Default Filename and Path ---
        default_filename = f"Istorija_Obroka_{start_date.strftime('%Y%m%d')}_do_{end_date.strftime('%Y%m%d')}.pdf"
        default_export_dir = settings_manager.get_setting('default_pdf_export_path', '')
        start_dir = default_export_dir if default_export_dir and os.path.isdir(default_export_dir) else ""
        initial_file_path = os.path.join(start_dir, default_filename) if start_dir else default_filename
        # --- End Default Path ---

        # --- Get Save Location ---
        save_path, _ = QFileDialog.getSaveFileName(
            self,
            "Sačuvaj Izvještaj o Obrocima",
            initial_file_path,
            "PDF Files (*.pdf);;All Files (*)"
        )
        # --- End Get Save Location ---

        if not save_path:
            print("DEBUG: PDF save cancelled by user.")
            return
        if not save_path.lower().endswith('.pdf'):
            save_path += '.pdf'
        print(f"DEBUG: Attempting to save meal history report to: {save_path}")

        try:
            # --- PDF Generation ---
            pdf = ReportPDF(orientation='P', unit='mm', format='A4') # Portrait
            if not pdf._instance_fonts_loaded: # Check if fonts loaded for this instance
                raise RuntimeError("Font nije učitan. Provjerite da li postoji DejaVuSans.ttf.")

            pdf.alias_nb_pages()
            pdf.add_page() # This will call the header method

            # Report Title (after header image and its space)
            title_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
            pdf.set_font('DejaVu', title_style, 16)
            pdf.cell(0, 8, "Izvještaj o Obrocima za Period", 0, 1, 'C')
            pdf.set_font('DejaVu', '', 12)
            pdf.cell(0, 8, f"{start_date_str_formatted} - {end_date_str_formatted}", 0, 1, 'C')
            pdf.set_font('DejaVu', '', 9)
            current_date_str = datetime.now().strftime(REPORT_DATE_FORMAT) # Use constant for date format
            pdf.cell(0, 8, f"Datum generisanja: {current_date_str}", 0, 1, 'C')
            pdf.ln(5)

            # Iterate through meals
            for meal in meal_history_data:
                meal_name = meal.get('meal_name', 'N/A')
                creation_date_obj = database_manager.db_string_to_date(meal.get('creation_date'))
                creation_date_str = creation_date_obj.strftime(REPORT_DATE_FORMAT) if creation_date_obj else 'N/A'
                notes = meal.get('notes', '')
                ingredients = meal.get('ingredients', [])

                # Meal Header
                meal_header_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
                pdf.set_font('DejaVu', meal_header_style, 11)
                pdf.cell(0, 7, f"Obrok: {meal_name}  (Datum: {creation_date_str})", border="B", ln=1)
                if notes:
                    pdf.set_font('DejaVu', '', 9)
                    pdf.multi_cell(0, 5, f"Napomene: {notes}", 0, 1)
                    pdf.ln(1)

                # Process Ingredients and Calculate Cost
                total_meal_cost = 0.0
                if ingredients:
                    pdf.set_font('DejaVu', '', 10)
                    pdf.cell(10) # Indent ingredients section slightly
                    start_x_ingredients = pdf.get_x() # Remember starting X for content
                    pdf.cell(0, 6, "Sastojci:", ln=1)

                    # Ingredient Table Headers
                    pdf.set_x(start_x_ingredients)
                    header_font_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
                    pdf.set_font('DejaVu', header_font_style, 9)
                    col_width_name = 75
                    col_width_price_unit = 25
                    col_width_qty = 25
                    col_width_unit = 15
                    col_width_cost = 30
                    line_height = 6

                    pdf.cell(col_width_name, line_height, "Sastojak", border=1, ln=0, align='C')
                    pdf.cell(col_width_price_unit, line_height, "Cijena/Jed.", border=1, ln=0, align='C')
                    pdf.cell(col_width_qty, line_height, "Količina", border=1, ln=0, align='C')
                    pdf.cell(col_width_unit, line_height, "Jed.", border=1, ln=0, align='C')
                    pdf.cell(col_width_cost, line_height, "Ukupno (BAM)", border=1, ln=1, align='C')

                    # Ingredient Data Rows
                    pdf.set_font('DejaVu', '', 9)
                    fill_color = False
                    pdf.set_fill_color(240, 240, 240)

                    for ingredient in ingredients:
                        ing_name = ingredient.get('supply_name', '?')
                        original_qty_used = ingredient.get('quantity_used', 0.0)
                        original_unit = ingredient.get('unit', '?')
                        original_price_per_unit = ingredient.get('purchase_price', 0.0)

                        # --- Unit Conversion for Display ---
                        display_qty = original_qty_used
                        display_unit = original_unit
                        display_price_per_unit = original_price_per_unit

                        if original_unit == 'kg':
                            display_qty = original_qty_used * 1000.0
                            display_unit = 'g'
                            if original_price_per_unit > 0: # Avoid division by zero
                                display_price_per_unit = original_price_per_unit / 1000.0
                        elif original_unit == 'l':
                            display_qty = original_qty_used * 1000.0
                            display_unit = 'ml'
                            if original_price_per_unit > 0: # Avoid division by zero
                                display_price_per_unit = original_price_per_unit / 1000.0
                        # --- End Unit Conversion ---

                        # Total cost is always calculated based on original units and prices
                        ingredient_total_cost = original_qty_used * original_price_per_unit
                        total_meal_cost += ingredient_total_cost

                        # Format strings for display
                        price_unit_str = f"{display_price_per_unit:.3f}" # More precision for g/ml price
                        if display_unit in ['g', 'ml']:
                            qty_str = f"{display_qty:.0f}" # Display g/ml as whole numbers if they are
                        else:
                            qty_str = f"{display_qty:.3f}"
                        cost_str = f"{ingredient_total_cost:.2f}"

                        # Display ingredient row
                        pdf.set_x(start_x_ingredients)
                        pdf.cell(col_width_name, line_height, f" {ing_name}", border=1, ln=0, align='L', fill=fill_color)
                        pdf.cell(col_width_price_unit, line_height, price_unit_str, border=1, ln=0, align='R', fill=fill_color)
                        pdf.cell(col_width_qty, line_height, qty_str, border=1, ln=0, align='R', fill=fill_color)
                        pdf.cell(col_width_unit, line_height, display_unit, border=1, ln=0, align='C', fill=fill_color)
                        pdf.cell(col_width_cost, line_height, cost_str, border=1, ln=1, align='R', fill=fill_color)
                        fill_color = not fill_color

                    # Total Meal Cost Row
                    pdf.ln(1) # Add a small space
                    total_cost_style = 'B' if os.path.exists(pdf._font_path_bold) else ''
                    pdf.set_font('DejaVu', total_cost_style, 10)
                    total_label_width = col_width_name + col_width_price_unit + col_width_qty + col_width_unit
                    pdf.set_x(start_x_ingredients)
                    pdf.cell(total_label_width, line_height, "Ukupna Cijena Obroka:", border="T", align='R', ln=0)
                    pdf.cell(col_width_cost, line_height, f"{total_meal_cost:.2f} BAM", border="T", align='R', ln=1)

                else: # No ingredients for this meal
                    pdf.set_font('DejaVu', '', 9)
                    pdf.set_x(start_x_ingredients)
                    pdf.cell(0, 5, "(Nema unesenih sastojaka)", 0, 1)

                pdf.ln(5) # Space between meals

            # --- Output the PDF ---
            pdf.output(save_path)
            print(f"DEBUG: Meal History PDF report generated successfully at {save_path}")
            self.status_update_signal.emit(f"Izvještaj o obrocima sačuvan: {os.path.basename(save_path)}")

            # --- Open the generated PDF ---
            self._open_file_externally(save_path)

        except Exception as e:
            print(f"ERROR during PDF Generation: {e}")
            import traceback
            traceback.print_exc()
            if isinstance(e, (FileNotFoundError, RuntimeError)) and "Font" in str(e):
                QMessageBox.critical(self, "Greška Fonta", f"Problem sa fontom:\n{e}\nProvjerite da li '{getattr(pdf, '_font_path', 'FONT_PATH')}' postoji.")
            else:
                QMessageBox.critical(self, "Greška Generisanja PDF-a", f"Došlo je do greške:\n{e}")

    # --- Backup Handler ---
    def _handle_backup_database(self):
        """Handles the database backup process."""
        print("DEBUG BACKUP: Backup Database button clicked.")
        try:
            source_db_path = database_manager.DATABASE_FILE
            if not os.path.exists(source_db_path): QMessageBox.critical(self, "Greška", f"Originalna baza podataka nije pronađena:\n{source_db_path}"); return
        except AttributeError: QMessageBox.critical(self, "Greška Programa", "DATABASE_FILE konstanta nije definisana."); return
        except Exception as e: QMessageBox.critical(self, "Greška Programa", f"Greška pri pristupu bazi:\n{e}"); return

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_filename = f"kitchen_inventory_backup_{timestamp}.db"
        save_path, _ = QFileDialog.getSaveFileName(self, "Sačuvaj Backup Baze Podataka", default_filename, "SQLite Database Files (*.db);;All Files (*)")
        if not save_path: print("DEBUG BACKUP: Backup cancelled by user."); return

        if not save_path.lower().endswith('.db'): save_path += '.db'
        print(f"DEBUG BACKUP: Attempting backup '{source_db_path}' to '{save_path}'")
        try:
            shutil.copy2(source_db_path, save_path)
            print("DEBUG BACKUP: Backup successful.")
            self.status_update_signal.emit(f"Backup baze podataka sačuvan: {os.path.basename(save_path)}")
        except Exception as e:
            print(f"ERROR BACKUP: Failed to copy database file: {e}"); import traceback; traceback.print_exc()
            QMessageBox.critical(self, "Greška Backup-a", f"Nije moguće kreirati backup:\n{e}")

    # --- Restore Handler ---
    def _handle_restore_database(self):
        """Handles the database restore process."""
        print("DEBUG RESTORE: Restore Database button clicked.")
        warning_message = ("UPOZORENJE!\n\nOva akcija će PREGAZITI vašu trenutnu bazu podataka...\n"
                           "SVI PODACI uneseni nakon kreiranja ove rezervne kopije biće TRAJNO IZGUBLJENI!\n\n"
                           "Aplikacija će morati da se restartuje nakon uspješnog učitavanja.\n\n"
                           "Da li ste apsolutno sigurni da želite nastaviti?") # Updated warning text slightly

        # --- MODIFIED: Use manual QMessageBox for custom buttons ---
        msg_box = QMessageBox(self)
        msg_box.setWindowTitle("Potvrda Učitavanja Rezervne Kopije") # Changed title
        msg_box.setText(warning_message)
        msg_box.setIcon(QMessageBox.Icon.Critical) # Keep Critical icon
        # Add custom buttons with Serbian text and assign standard roles
        da_button = msg_box.addButton("Da, učitaj kopiju", QMessageBox.ButtonRole.YesRole) # Serbian "Yes, restore"
        otkazi_button = msg_box.addButton("Otkaži", QMessageBox.ButtonRole.RejectRole) # Serbian "Cancel"
        msg_box.setDefaultButton(otkazi_button) # Make "Otkaži" the default

        # Execute the dialog
        msg_box.exec()
        # --- END MODIFICATION ---

        # Check which button was clicked using the instance
        if msg_box.clickedButton() != da_button: # Check if the user clicked anything OTHER than "Da"
            print("DEBUG RESTORE: Restore cancelled by user confirmation.")
            return

        # --- Proceed with restore if user clicked "Da" ---
        try:
            # Get the relative path defined in database_manager
            source_db_path_relative = database_manager.DATABASE_FILE
            # Get the absolute path of the *currently running* database file
            current_db_path = os.path.abspath(source_db_path_relative)
            if not os.path.exists(current_db_path):
                QMessageBox.critical(self, "Greška", f"Trenutna baza podataka nije pronađena:\n{current_db_path}")
                return
        except AttributeError:
            QMessageBox.critical(self, "Greška Programa", "DATABASE_FILE konstanta nije definisana.")
            return
        except Exception as e:
            QMessageBox.critical(self, "Greška Programa", f"Greška pri pristupu putanji baze podataka:\n{e}")
            return

        # Prompt user to select the backup file
        backup_path, _ = QFileDialog.getOpenFileName(
            self,
            "Odaberi Rezervnu Kopiju Baze za Učitavanje", # Serbian Title
            "", # Start in default directory
            "SQLite Database Files (*.db);;All Files (*)"
        )
        if not backup_path:
            print("DEBUG RESTORE: Restore file selection cancelled by user.")
            return

        # Get absolute paths for comparison
        abs_backup_path = os.path.abspath(backup_path)
        abs_current_db_path = current_db_path # Already absolute

        print(f"DEBUG RESTORE: Path Comparison Check:")
        print(f"  > Selected Backup File Path (Absolute): {abs_backup_path}")
        print(f"  > Current Active DB Path (Absolute):  {abs_current_db_path}")

        # Normalize paths for reliable comparison
        norm_backup_path = os.path.normcase(os.path.normpath(abs_backup_path))
        norm_current_db_path = os.path.normcase(os.path.normpath(abs_current_db_path))
        print(f"  > Normalized Backup Path: {norm_backup_path}")
        print(f"  > Normalized Active DB Path:  {norm_current_db_path}")

        # Prevent restoring the active database over itself
        if norm_backup_path == norm_current_db_path:
            print("DEBUG RESTORE: Path comparison resulted in TRUE. Showing error.")
            QMessageBox.warning(self, "Greška", "Ne možete odabrati aktivnu bazu podataka kao rezervnu kopiju za učitavanje.")
            return

        # --- Proceed with restore if paths are different ---
        print(f"DEBUG RESTORE: Paths are different. Attempting to restore '{backup_path}' over '{current_db_path}'")
        try:
            # Attempt the copy using shutil.copy2 to preserve metadata
            shutil.copy2(backup_path, current_db_path)
            print("DEBUG RESTORE: File copy successful.")
            QMessageBox.information(self, "Učitavanje Uspješno", # Serbian Title
                                    "Rezervna kopija baze podataka je uspješno učitana.\n\n"
                                    "Aplikacija će se sada ugasiti. Molimo pokrenite je ponovo.")
            # Quit the application
            app_instance = QApplication.instance()
            if app_instance:
                app_instance.quit()
            else: # Should not happen in a running app
                sys.exit(0)

        except PermissionError as pe:
             # This is a common issue if the database file is still locked by the application
             print(f"ERROR RESTORE: PermissionError - file likely still in use by the application: {pe}")
             QMessageBox.critical(self, "Greška Prilikom Učitavanja", # Serbian Title
                                  f"Nije moguće pristupiti fajlu '{os.path.basename(current_db_path)}', "
                                  f"moguće da je još uvijek u upotrebi od strane aplikacije.\nGreška: {pe}\n\n"
                                  f"Pokušajte ponovo pokrenuti aplikaciju.")
        except Exception as e:
            print(f"ERROR RESTORE: Failed to copy backup file: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Greška Prilikom Učitavanja", f"Nije moguće učitati rezervnu kopiju:\n{e}") # Serbian Title


    def _open_file_externally(self, filepath):
        """Opens the specified file using the default system application."""
        print(f"DEBUG: Attempting to open file: {filepath}")
        if not os.path.exists(filepath):
            print(f"ERROR: Cannot open file, path does not exist: {filepath}")
            QMessageBox.warning(self, "Greška Otvaranja", f"Nije moguće otvoriti fajl jer ne postoji:\n{filepath}")
            return

        system_platform = platform.system()
        try:
            if system_platform == "Windows":
                os.startfile(filepath)
                print(f"DEBUG: Used os.startfile on Windows for {filepath}")
            elif system_platform == "Darwin":  # macOS
                subprocess.run(['open', filepath], check=True)
                print(f"DEBUG: Used 'open' command on macOS for {filepath}")
            else:  # Linux and other Unix-like systems
                subprocess.run(['xdg-open', filepath], check=True)
                print(f"DEBUG: Used 'xdg-open' command on Linux/Unix for {filepath}")
        except FileNotFoundError:
            # This might happen on Linux if xdg-open isn't installed,
            # or on macOS if 'open' is somehow unavailable (very unlikely).
            # os.startfile usually exists on Windows.
            error_msg = f"Nije moguće automatski otvoriti fajl.\nKomanda za otvaranje nije pronađena na vašem sistemu."
            print(f"ERROR: Command to open file not found for platform {system_platform}.")
            QMessageBox.warning(self, "Greška Otvaranja", error_msg)
        except subprocess.CalledProcessError as cpe:
            # The command ran but returned an error (e.g., file association missing)
            error_msg = f"Nije moguće automatski otvoriti fajl.\nSistem je vratio grešku: {cpe}"
            print(f"ERROR: Error running open command for {filepath}: {cpe}")
            QMessageBox.warning(self, "Greška Otvaranja", error_msg)
        except Exception as e:
            # Catch any other unexpected errors
            error_msg = f"Neočekivana greška prilikom otvaranja fajla:\n{e}"
            print(f"ERROR: Unexpected error opening file {filepath}: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Greška Otvaranja", error_msg)

# --- Standalone Test Block (Optional) ---
if __name__ == '__main__':
    app = QApplication(sys.argv)
    main_window = QWidget(); layout = QVBoxLayout(main_window)
    # Mock DB Manager if needed for standalone testing of handlers
    # class MockDB: get_current_inventory_report_data=lambda: [{'name':'Test','unit':'kg','total_quantity':1}]; get_meals_in_date_range=lambda a,b: []
    # database_manager = MockDB()
    reports_tab_widget = ReportsTab(); layout.addWidget(reports_tab_widget)
    main_window.setWindowTitle("Reports Tab Test"); main_window.setGeometry(200, 200, 450, 400)
    main_window.show(); sys.exit(app.exec())