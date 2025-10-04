import sqlite3
import os
from datetime import date, datetime
import traceback # Make sure traceback is imported

# Try importing QDate - this might be needed later if converting directly in this module
# Handle potential ImportError if PyQt6 isn't installed or found yet.
try:
    # Use this if you need QDate directly in this module later
    # from PyQt6.QtCore import QDate
    pass # Placeholder, don't need QDate here for now
except ImportError:
    print("Warning: PyQt6 not found. QDate conversion functions might fail if used here.")
    # QDate = None # Define QDate as None or handle appropriately

DATABASE_FILE = 'kitchen_inventory.db' # Database file will be created here

# --- Date Helper Functions ---
def date_to_db_string(dt_obj):
    """Converts a date/datetime object to 'YYYY-MM-DD' string for DB storage."""
    if dt_obj:
        return dt_obj.strftime('%Y-%m-%d')
    return None

def db_string_to_date(db_str):
    """Converts a 'YYYY-MM-DD' string from DB to a Python date object."""
    if db_str:
        try:
            return datetime.strptime(db_str, '%Y-%m-%d').date()
        except ValueError:
            print(f"Warning: Could not parse date string: {db_str}")
            return None
    return None

# --- Database Initialization ---
def initialize_database():
    """Creates the database file and all required tables if they don't already exist."""
    db_exists = os.path.exists(DATABASE_FILE)
    # --- If you want to FORCE schema update on existing DB (and lose data), delete the DB file manually first ---
    # --- Or uncomment below to drop tables programmatically (Use with caution!) ---
    # if db_exists:
    #     try:
    #         conn_temp = sqlite3.connect(DATABASE_FILE)
    #         print("WARN: Dropping existing tables to apply schema changes...")
    #         conn_temp.execute("PRAGMA foreign_keys = OFF;") # Disable FKs for dropping
    #         conn_temp.execute("DROP TABLE IF EXISTS PodesavanjaZaliha;")
    #         conn_temp.execute("DROP TABLE IF EXISTS SastojciObroka;")
    #         conn_temp.execute("DROP TABLE IF EXISTS Obroci;")
    #         conn_temp.execute("DROP TABLE IF EXISTS Zalihe;")
    #         conn_temp.execute("DROP TABLE IF EXISTS Markets;")
    #         conn_temp.execute("PRAGMA foreign_keys = ON;") # Re-enable FKs
    #         conn_temp.commit()
    #         conn_temp.close()
    #         print("Existing tables dropped.")
    #         db_exists = False # Force recreation
    #     except sqlite3.Error as e:
    #         print(f"Error dropping tables: {e}. Manual deletion of DB file might be needed.")
    #         return # Stop if dropping failed

    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON;")

    # Check if Zalihe table exists to determine if schema needs creation
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Zalihe';")
    table_exists = cursor.fetchone()

    if not table_exists: # If Zalihe table doesn't exist, create everything
        print(f"Database schema not found or incomplete. Creating schema in {DATABASE_FILE}...")

        # --- Table 1: Markets ---
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS Markets (
                market_id INTEGER PRIMARY KEY AUTOINCREMENT,
                market_name TEXT NOT NULL UNIQUE
            )
        ''')
        print("  Ensured Markets table exists.")

        # --- Table 2: Zalihe (Supplies) - MODIFIED ---
        cursor.execute('''
            CREATE TABLE Zalihe (
                supply_entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supply_name TEXT NOT NULL,
                po_dokumentu TEXT,          -- <<< NEW FIELD ADDED
                purchase_date TEXT NOT NULL, -- Stored as 'YYYY-MM-DD'
                purchase_price REAL NOT NULL, -- Price in BAM
                initial_quantity REAL NOT NULL,
                current_quantity REAL NOT NULL,
                unit TEXT NOT NULL DEFAULT 'kg', -- From ['kg', 'l', 'kom', 'g', 'ml']
                market_id INTEGER,
                expiry_date TEXT, -- Stored as 'YYYY-MM-DD', optional (already was TEXT, so nullable)
                FOREIGN KEY (market_id) REFERENCES Markets (market_id) ON DELETE SET NULL
            )
        ''')
        print("  Created Zalihe table (with po_dokumentu).")

        # --- Table 3: Obroci (Meals) ---
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS Obroci (
                meal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_name TEXT NOT NULL,
                creation_date TEXT NOT NULL, -- Stored as 'YYYY-MM-DD'
                notes TEXT
            )
        ''')
        print("  Ensured Obroci table exists.")

        # --- Table 4: SastojciObroka (Meal Ingredients) ---
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS SastojciObroka (
                meal_ingredient_id INTEGER PRIMARY KEY AUTOINCREMENT,
                meal_id INTEGER NOT NULL,
                supply_entry_id INTEGER NOT NULL,
                quantity_used REAL NOT NULL,
                FOREIGN KEY (meal_id) REFERENCES Obroci (meal_id) ON DELETE CASCADE,
                FOREIGN KEY (supply_entry_id) REFERENCES Zalihe (supply_entry_id) ON DELETE RESTRICT
            )
        ''')
        print("  Ensured SastojciObroka table exists.")

        # --- Table 5: PodesavanjaZaliha (Stock Adjustments) ---
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS PodesavanjaZaliha (
                adjustment_id INTEGER PRIMARY KEY AUTOINCREMENT,
                supply_entry_id INTEGER NOT NULL,
                adjustment_timestamp TEXT NOT NULL, -- Store as ISO8601 datetime string 'YYYY-MM-DD HH:MM:SS'
                old_quantity REAL NOT NULL,
                new_quantity REAL NOT NULL,
                reason TEXT,
                FOREIGN KEY (supply_entry_id) REFERENCES Zalihe (supply_entry_id) ON DELETE CASCADE
            )
        ''')
        print("  Ensured PodesavanjaZaliha table exists.")

        # --- Indexes ---
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_zalihe_name ON Zalihe (supply_name)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_obroci_date ON Obroci (creation_date)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_podesavanja_supply ON PodesavanjaZaliha (supply_entry_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_podesavanja_time ON PodesavanjaZaliha (adjustment_timestamp)')
        print("  Ensured indexes exist.")

        print("Database schema creation/verification complete.")
        conn.commit()
    else:
        # --- Optional: Check if the column exists if the table exists ---
        # This is safer than dropping but more complex.
        # Check if 'po_dokumentu' column exists in Zalihe
        cursor.execute("PRAGMA table_info(Zalihe);")
        columns = [info[1] for info in cursor.fetchall()]
        if 'po_dokumentu' not in columns:
            print("WARN: 'po_dokumentu' column missing in existing Zalihe table. Adding column...")
            try:
                # Add the column with ALTER TABLE
                cursor.execute("ALTER TABLE Zalihe ADD COLUMN po_dokumentu TEXT;")
                conn.commit()
                print("Successfully added 'po_dokumentu' column.")
            except sqlite3.Error as e:
                conn.rollback()
                print(f"ERROR: Failed to add 'po_dokumentu' column: {e}. Manual DB modification or deletion might be needed.")
        else:
             print(f"Database file '{DATABASE_FILE}' and 'po_dokumentu' column already exist. Schema creation skipped.")

    conn.close()

# Example placeholder function
def add_market(name: str) -> int | None:
    """Adds a new market or returns the ID if it already exists.
    Returns the market_id on success, None on failure."""
    if not name or not name.strip():
        print("Error: Market name cannot be empty.")
        return None # Don't allow empty names

    cleaned_name = name.strip() # Remove leading/trailing whitespace
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON;")
    market_id = None
    try:
        # Attempt to insert
        cursor.execute("INSERT INTO Markets (market_name) VALUES (?)", (cleaned_name,))
        conn.commit()
        market_id = cursor.lastrowid
        # print(f"DEBUG: Market '{cleaned_name}' added with ID: {market_id}.") # Keep for debug if needed
        return market_id
    except sqlite3.IntegrityError:
        # Market likely already exists (due to UNIQUE constraint)
        # print(f"DEBUG: Market '{cleaned_name}' likely already exists. Fetching ID.") # Keep for debug if needed
        cursor.execute("SELECT market_id FROM Markets WHERE market_name = ?", (cleaned_name,))
        result = cursor.fetchone()
        if result:
            # print(f"DEBUG: Existing market ID: {result[0]}")
            return result[0] # Return existing ID
        else:
            # This case shouldn't happen if UNIQUE constraint works, but handle defensively
            print(f"Error: IntegrityError occurred but could not find existing market '{cleaned_name}'.")
            conn.rollback()
            return None
    except sqlite3.Error as e:
        print(f"Database error during add_market for '{cleaned_name}': {e}")
        conn.rollback()
        return None
    finally:
        conn.close()

def get_all_markets() -> list[tuple[int, str]]:
    """Fetches all markets (id, name) from the database."""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    markets = []
    try:
        cursor.execute("SELECT market_id, market_name FROM Markets ORDER BY market_name")
        markets = cursor.fetchall()
    except sqlite3.Error as e:
        print(f"Database error fetching markets: {e}")
    finally:
        conn.close()
    return markets # Returns list of tuples: [(1, 'Konzum'), (2, 'Pijaca')]

# --- MODIFIED: add_supply_purchase ---
def add_supply_purchase(name: str, price_bam: float, quantity: float, unit: str,
                        market_id: int | None, purchase_dt: date = None, expiry_dt: date = None,
                        po_dokumentu: str | None = None) -> int | None: # Added po_dokumentu parameter
    """Adds a new supply purchase record. Dates are passed as Python date objects. Market ID is passed directly."""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON")

    purchase_date_obj = purchase_dt if purchase_dt else date.today()
    purchase_date_str = date_to_db_string(purchase_date_obj)
    expiry_date_str = date_to_db_string(expiry_dt) # Handles None correctly

    # Basic validation
    allowed_units = ['kg', 'l', 'kom', 'g', 'ml']
    if unit not in allowed_units: print(f"Error: Invalid unit '{unit}'."); conn.close(); return None
    if quantity <= 0: print(f"Error: Quantity must be positive."); conn.close(); return None
    if price_bam < 0: print(f"Error: Price cannot be negative."); conn.close(); return None
    if not name: print(f"Error: Supply name cannot be empty."); conn.close(); return None

    # Use empty string if po_dokumentu is None, or keep the provided text
    doc_text = po_dokumentu if po_dokumentu is not None else ""

    try:
        cursor.execute('''
            INSERT INTO Zalihe (supply_name, purchase_date, purchase_price,
                                initial_quantity, current_quantity, unit, market_id, expiry_date,
                                po_dokumentu) -- Add new column to INSERT
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) -- Add placeholder for new column
        ''', (name, purchase_date_str, price_bam, quantity, quantity,
              unit, market_id, expiry_date_str,
              doc_text )) # Pass the value for the new column
        last_id = cursor.lastrowid
        conn.commit()
        print(f"Added supply: {quantity} {unit} of {name} purchased on {purchase_date_obj.strftime('%d-%m-%Y')} for {price_bam:.2f} BAM. Doc: '{doc_text}'")
        return last_id
    except sqlite3.IntegrityError as e:
        conn.rollback()
        print(f"Database Integrity Error adding supply: {e}")
        if market_id:
             cursor.execute("SELECT 1 FROM Markets WHERE market_id = ?", (market_id,))
             if not cursor.fetchone():
                 print(f"Error specific: Market with ID {market_id} does not exist.")
        return None
    except sqlite3.Error as e:
        conn.rollback()
        print(f"General Database error adding supply: {e}")
        return None
    finally:
        conn.close()
def get_all_supplies() -> list[dict]:
    """Fetches all supply entries, joining with market name."""
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    supplies = []
    try:
        cursor.execute('''
            SELECT
                z.supply_entry_id,
                z.supply_name,
                z.po_dokumentu,
                z.purchase_date,
                z.purchase_price,
                z.initial_quantity,
                z.current_quantity,
                z.unit,
                z.market_id,
                m.market_name,
                z.expiry_date
            FROM Zalihe z
            LEFT JOIN Markets m ON z.market_id = m.market_id
            WHERE z.current_quantity > 0.0001
            ORDER BY z.purchase_date DESC, z.supply_name
        ''')
        results = cursor.fetchall()
        supplies = [dict(row) for row in results]
    except sqlite3.Error as e:
        print(f"Database error fetching supplies: {e}")
    finally:
        conn.close()
    return supplies

def delete_supply_entry(entry_id: int) -> bool:
    """Deletes a specific supply entry by its ID."""
    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON;") # Crucial for ON DELETE RESTRICT
    success = False
    try:
        cursor.execute("DELETE FROM Zalihe WHERE supply_entry_id = ?", (entry_id,))
        # Check if any row was actually deleted
        if cursor.rowcount > 0:
            conn.commit()
            print(f"Successfully deleted supply entry with ID: {entry_id}")
            success = True
        else:
            print(f"No supply entry found with ID: {entry_id}")
            conn.rollback() # Not strictly needed for DELETE, but good practice
    except sqlite3.IntegrityError as e:
        # This likely means ON DELETE RESTRICT kicked in because the supply is used in a meal
        conn.rollback()
        print(f"Cannot delete supply entry ID {entry_id}: It is likely used in one or more meals. Error: {e}")
    except sqlite3.Error as e:
        conn.rollback()
        print(f"Database error deleting supply entry ID {entry_id}: {e}")
    finally:
        conn.close()
    return success

def get_available_supply_entries() -> list[dict]:
    """
    Fetches supply entries with current_quantity > 0, suitable for meal ingredient selection.
    Returns a list of dictionaries containing id, name, purchase_date, current_qty, unit.
    """
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row # Use dictionary cursor
    cursor = conn.cursor()
    available_supplies = []
    # Use a small threshold for floating point comparison (safer than > 0)
    sql = """
        SELECT
            supply_entry_id,
            supply_name,
            purchase_date,
            current_quantity,
            unit
        FROM Zalihe
        WHERE current_quantity > 0.0001
        ORDER BY supply_name, purchase_date
    """
    try:
        cursor.execute(sql)
        results = cursor.fetchall()
        # Convert rows to dictionaries for easier handling
        available_supplies = [dict(row) for row in results]
        print(f"DEBUG: Found {len(available_supplies)} available supply entries.") # Debug print
    except sqlite3.Error as e:
        print(f"Database error fetching available supply entries: {e}")
    finally:
        conn.close()
    return available_supplies

# In database_manager.py

import sqlite3
from datetime import date
# ... keep other imports and functions ...

# --- Function to save meal and update stock transactionally ---
# In database_manager.py

def save_meal_and_update_stock(meal_name: str, creation_dt: date, notes: str | None, ingredients: list[dict]) -> bool:
    """ ... """ # Keep docstring
    print("--- DB SAVE: Entered save_meal_and_update_stock ---") # Entry marker
    # ... (initial checks) ...

    conn = None # Initialize conn to None
    try:
        print("DEBUG DB SAVE: Connecting to database...")
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        print("DEBUG DB SAVE: Enabling foreign keys...")
        conn.execute("PRAGMA foreign_keys = ON;")

        # --- Start Transaction ---
        print("DEBUG DB SAVE: Beginning transaction...")
        cursor.execute("BEGIN TRANSACTION;")
        print("DEBUG DB SAVE: Transaction started.")

        # 1. Insert the Meal record
        creation_date_str = date_to_db_string(creation_dt)
        print(f"DEBUG DB SAVE: Inserting into Obroci: name='{meal_name}', date='{creation_date_str}', notes='{notes}'")
        cursor.execute(
            "INSERT INTO Obroci (meal_name, creation_date, notes) VALUES (?, ?, ?)",
            (meal_name, creation_date_str, notes)
        )
        meal_id = cursor.lastrowid
        if not meal_id:
            # If meal_id is 0 or None, something is wrong
            raise sqlite3.Error(f"Failed to retrieve valid meal_id (got {meal_id}) after insertion.")
        print(f"DEBUG DB SAVE: Meal inserted, meal_id: {meal_id}")

        # 2. Insert Meal Ingredients and Update Stock
        if not ingredients: # Double check ingredient list isn't empty
             raise ValueError("Ingredient list cannot be empty for saving.")

        for i, ingredient in enumerate(ingredients):
            supply_entry_id = ingredient.get('supply_entry_id')
            quantity_used = ingredient.get('quantity_used')
            print(f"DEBUG DB SAVE: Processing ingredient {i+1}/{len(ingredients)}: supply_id={supply_entry_id}, qty_used={quantity_used}")

            if supply_entry_id is None or quantity_used is None or quantity_used <= 0:
                raise ValueError(f"Invalid ingredient data at index {i}: {ingredient}")

            # 2a. Check stock
            print(f"DEBUG DB SAVE: Checking stock for supply ID {supply_entry_id}...")
            cursor.execute(
                "SELECT current_quantity FROM Zalihe WHERE supply_entry_id = ?",
                (supply_entry_id,)
            )
            result = cursor.fetchone()
            if not result:
                raise ValueError(f"Supply entry ID {supply_entry_id} not found in Zalihe.")
            current_quantity = result[0]
            print(f"DEBUG DB SAVE: Current stock is {current_quantity}")

            if quantity_used > current_quantity + 0.0001:
                raise ValueError(f"Insufficient stock for supply ID {supply_entry_id}. Needed: {quantity_used}, Available: {current_quantity}")
            print(f"DEBUG DB SAVE: Stock check PASSED for supply ID {supply_entry_id}")

            # 2b. Insert into SastojciObroka
            print(f"DEBUG DB SAVE: Inserting into SastojciObroka: meal_id={meal_id}, supply_id={supply_entry_id}, qty={quantity_used}")
            cursor.execute(
                "INSERT INTO SastojciObroka (meal_id, supply_entry_id, quantity_used) VALUES (?, ?, ?)",
                (meal_id, supply_entry_id, quantity_used)
            )
            print(f"DEBUG DB SAVE: Inserted into SastojciObroka.")

            # 2c. Decrease quantity in Zalihe
            new_quantity = current_quantity - quantity_used
            print(f"DEBUG DB SAVE: Updating Zalihe for supply_id={supply_entry_id}: new_qty={new_quantity}")
            cursor.execute(
                "UPDATE Zalihe SET current_quantity = ? WHERE supply_entry_id = ?",
                (new_quantity, supply_entry_id)
            )
            print(f"DEBUG DB SAVE: Updated Zalihe stock.")

        # --- Commit Transaction ---
        print("DEBUG DB SAVE: Attempting to commit transaction...")
        conn.commit()
        print("DEBUG DB SAVE: Transaction committed successfully.")
        return True

    except (sqlite3.Error, ValueError, TypeError) as e: # Added TypeError just in case
        print(f"--- DB SAVE ERROR: Exception caught in transaction: {type(e).__name__} - {e} ---")
        import traceback
        traceback.print_exc() # Print full Python traceback for the error
        if conn: # Only rollback if connection exists
            print("DEBUG DB SAVE: Rolling back transaction...")
            conn.rollback()
            print("DEBUG DB SAVE: Rollback complete.")
        return False
    finally:
        if conn:
            print("DEBUG DB SAVE: Closing database connection.")
            conn.close()
            print("DEBUG DB SAVE: Connection closed.")
        print("--- DB SAVE: Exiting save_meal_and_update_stock ---") # Exit marker

def delete_meal_and_restore_stock(meal_id: int) -> bool:
    """
    Deletes a meal and its ingredients, adding the used quantities back to the
    corresponding supply entries' current_quantity.

    Args:
        meal_id: The ID of the meal to delete.

    Returns:
        True if successful, False otherwise.
    """
    print(f"--- DB DELETE MEAL: Attempting to delete meal ID {meal_id} and restore stock ---")
    if not isinstance(meal_id, int) or meal_id <= 0:
        print(f"  Error: Invalid meal_id ({meal_id}) provided.")
        return False

    conn = None
    try:
        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()
        conn.execute("PRAGMA foreign_keys = ON;")

        # --- Start Transaction ---
        cursor.execute("BEGIN TRANSACTION;")
        print(f"  DEBUG: Transaction started for meal ID {meal_id}.")

        # 1. Get ingredients used in this meal
        cursor.execute(
            "SELECT supply_entry_id, quantity_used FROM SastojciObroka WHERE meal_id = ?",
            (meal_id,)
        )
        ingredients_to_restore = cursor.fetchall()
        print(f"  DEBUG: Found {len(ingredients_to_restore)} ingredients to restore stock for.")

        # 2. Add quantities back to Zalihe for each ingredient
        for supply_entry_id, quantity_used in ingredients_to_restore:
            if supply_entry_id is None or quantity_used is None:
                print(f"  WARNING: Skipping restore for invalid ingredient data linked to meal {meal_id}: supply_id={supply_entry_id}, qty={quantity_used}")
                continue

            print(f"    DEBUG: Restoring {quantity_used} to supply ID {supply_entry_id}...")
            # Use COALESCE to handle potential NULL current_quantity safely, though it shouldn't be NULL
            cursor.execute(
                """UPDATE Zalihe
                   SET current_quantity = COALESCE(current_quantity, 0) + ?
                   WHERE supply_entry_id = ?""",
                (quantity_used, supply_entry_id)
            )
            if cursor.rowcount == 0:
                # This means the original supply entry might have been deleted manually before the meal was deleted.
                print(f"    WARNING: Supply entry ID {supply_entry_id} not found while trying to restore stock. It might have been deleted separately.")
                # Decide if this is an error or just a warning. For now, log and continue.
            else:
                print(f"    DEBUG: Stock restored for supply ID {supply_entry_id}.")


        # 3. Delete ingredients from SastojciObroka
        print(f"  DEBUG: Deleting ingredients from SastojciObroka for meal ID {meal_id}...")
        cursor.execute("DELETE FROM SastojciObroka WHERE meal_id = ?", (meal_id,))
        print(f"  DEBUG: {cursor.rowcount} ingredient entries deleted.") # Should match len(ingredients_to_restore)

        # 4. Delete the meal itself from Obroci
        print(f"  DEBUG: Deleting meal from Obroci for meal ID {meal_id}...")
        cursor.execute("DELETE FROM Obroci WHERE meal_id = ?", (meal_id,))
        if cursor.rowcount == 0:
             # This indicates the meal didn't exist, maybe deleted in another process?
             # Raise an error to trigger rollback as the state is inconsistent.
             raise sqlite3.Error(f"Meal ID {meal_id} not found during final delete step.")
        print(f"  DEBUG: Meal entry deleted.")

        # --- Commit Transaction ---
        conn.commit()
        print(f"  DEBUG: Transaction committed successfully for meal ID {meal_id}.")
        return True

    except (sqlite3.Error, ValueError) as e:
        print(f"--- DB DELETE MEAL ERROR: Exception caught for meal ID {meal_id}: {type(e).__name__} - {e} ---")
        traceback.print_exc()
        if conn:
            print("  DEBUG: Rolling back transaction...")
            conn.rollback()
            print("  DEBUG: Rollback complete.")
        return False
    finally:
        if conn:
            conn.close()
            print(f"  DEBUG: Database connection closed for meal ID {meal_id}.")
        print(f"--- DB DELETE MEAL: Finished processing meal ID {meal_id} ---")



def get_current_inventory_report_data() -> list[dict]:
    """
    Fetches aggregated current inventory data (items with quantity > 0),
    grouped by name and unit.
    Returns a list of dictionaries: [{'name': ..., 'unit': ..., 'total_quantity': ...}]
    """
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row # Use dictionary cursor
    cursor = conn.cursor()
    inventory_data = []
    # Sum current_quantity for items with the same name and unit
    # Only include items where the total current quantity for that name/unit combo is positive
    sql = """
        SELECT
            supply_name,
            unit,
            SUM(current_quantity) as total_quantity
        FROM Zalihe
        GROUP BY supply_name, unit
        HAVING SUM(current_quantity) > 0.0001
        ORDER BY supply_name
    """
    try:
        cursor.execute(sql)
        results = cursor.fetchall()
        inventory_data = [dict(row) for row in results]
        print(f"DEBUG: Fetched {len(inventory_data)} aggregated inventory items for report.")
    except sqlite3.Error as e:
        print(f"Database error fetching aggregated inventory data: {e}")
    finally:
        conn.close()
    return inventory_data
def get_meals_in_date_range(start_dt: date, end_dt: date) -> list[dict]:
    """
    Fetches meals and their ingredients within a specified date range,
    including the purchase price of each ingredient used.

    Args:
        start_dt: Python date object for the start date (inclusive).
        end_dt: Python date object for the end date (inclusive).

    Returns:
        A list of dictionaries, where each dictionary represents a meal and
        contains meal details ('meal_id', 'meal_name', 'creation_date', 'notes')
        and a nested list of its ingredients ('ingredients'). Each ingredient
        dictionary contains 'supply_name', 'quantity_used', 'unit', and 'purchase_price'.
        Example:
        [
          { 'meal_id': 1, 'meal_name': 'Palačinke', 'creation_date': '2025-04-26', 'notes': '',
            'ingredients': [
                {'supply_name': 'Brašno', 'quantity_used': 0.3, 'unit': 'kg', 'purchase_price': 1.50},
                ...
            ]
          },
          ...
        ]
    """
    if not start_dt or not end_dt or start_dt > end_dt:
        print("Error: Invalid date range provided for meal history.")
        return []

    start_date_str = date_to_db_string(start_dt)
    end_date_str = date_to_db_string(end_dt)

    conn = sqlite3.connect(DATABASE_FILE)
    # Use Row factory for easier dictionary creation later
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    meal_history = []

    # SQL to get meals and their ingredients within the date range
    # JOIN Obroci -> SastojciObroka -> Zalihe to get all needed details
    # *** Added s.purchase_price to the SELECT statement ***
    sql = """
        SELECT
            o.meal_id,
            o.meal_name,
            o.creation_date,
            o.notes AS meal_notes,
            s.supply_name,
            so.quantity_used,
            s.unit,
            s.purchase_price  -- Fetch the purchase price from the specific supply entry used
        FROM Obroci o
        JOIN SastojciObroka so ON o.meal_id = so.meal_id
        JOIN Zalihe s ON so.supply_entry_id = s.supply_entry_id -- Join based on the supply_entry_id used in the meal
        WHERE o.creation_date BETWEEN ? AND ?
        ORDER BY o.creation_date, o.meal_id -- Order chronologically
    """

    try:
        print(f"DEBUG DB HISTORY: Fetching meals between {start_date_str} and {end_date_str}")
        cursor.execute(sql, (start_date_str, end_date_str))
        results = cursor.fetchall()
        print(f"DEBUG DB HISTORY: Found {len(results)} ingredient rows for meal history.")

        # Process results: Group ingredients by meal_id
        meals_dict = {} # Use a dictionary to group ingredients under their meal_id
        for row in results:
            meal_id = row['meal_id']
            # If this is the first time seeing this meal_id, create the meal entry
            if meal_id not in meals_dict:
                meals_dict[meal_id] = {
                    'meal_id': meal_id,
                    'meal_name': row['meal_name'],
                    'creation_date': row['creation_date'], # Keep as YYYY-MM-DD string
                    'notes': row['meal_notes'],
                    'ingredients': [] # Initialize empty list for ingredients
                }

            # Add the current ingredient to this meal's ingredient list
            # *** Added purchase_price to the ingredient dictionary ***
            meals_dict[meal_id]['ingredients'].append({
                'supply_name': row['supply_name'],
                'quantity_used': row['quantity_used'],
                'unit': row['unit'],
                'purchase_price': row['purchase_price'] # Store the fetched purchase price
            })

        # Convert the dictionary of meals into the final list format
        meal_history = list(meals_dict.values())

        print(f"DEBUG DB HISTORY: Processed into {len(meal_history)} distinct meals.")

    except sqlite3.Error as e:
        print(f"Database error fetching meal history: {e}")
    finally:
        conn.close()

    return meal_history

def get_supply_details(supply_entry_id: int) -> dict | None:
    """ Fetches all details for a specific supply entry ID. """
    if not isinstance(supply_entry_id, int) or supply_entry_id <= 0:
        print(f"Error: Invalid supply_entry_id ({supply_entry_id}) provided.")
        return None

    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row # Use dictionary cursor
    cursor = conn.cursor()
    details = None
    sql = "SELECT * FROM Zalihe WHERE supply_entry_id = ?" # SELECT * includes the new column
    try:
        print(f"DEBUG DB GET DETAILS: Fetching details for supply_entry_id={supply_entry_id}")
        cursor.execute(sql, (supply_entry_id,))
        result = cursor.fetchone()
        if result:
            details = dict(result) # Convert row object to dictionary
            print(f"DEBUG DB GET DETAILS: Found details: {details}")
        else:
            print(f"DEBUG DB GET DETAILS: No supply found with ID {supply_entry_id}")

    except sqlite3.Error as e:
        print(f"Database error fetching supply details for ID {supply_entry_id}: {e}")
    finally:
        conn.close()
    return details



# --- MODIFIED: update_supply_entry (Corrected Syntax) ---
def update_supply_entry(supply_entry_id: int, name: str, purchase_dt: date, price: float,
                        initial_qty: float, current_qty: float, unit: str,
                        market_id: int | None, expiry_dt: date | None,
                        po_dokumentu: str | None) -> bool: # Added po_dokumentu
    """ Updates an existing supply entry in the Zalihe table. """
    # --- Basic validation ---
    if not isinstance(supply_entry_id, int) or supply_entry_id <= 0:
        print(f"Error: Invalid supply_entry_id ({supply_entry_id}) for update.")
        return False
    if not name or initial_qty <= 0 or current_qty < 0 or price < 0:
         print(f"Error: Invalid data provided for update (ID: {supply_entry_id}). Name, initial_qty, current_qty, price checked.")
         return False
    if current_qty > initial_qty + 0.0001: # Allow tiny float diff, but not more current than initial
         print(f"Error: Current quantity ({current_qty}) cannot be greater than initial quantity ({initial_qty}) for update (ID: {supply_entry_id}).")
         return False

    # --- CORRECTED SYNTAX HERE ---
    allowed_units = ['kg', 'l', 'kom', 'g', 'ml']
    if unit not in allowed_units: # Put the 'if' condition on a new line
        print(f"Error: Invalid unit '{unit}' for update (ID: {supply_entry_id}).")
        return False
    # --- END CORRECTION ---

    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON;")
    success = False

    purchase_date_str = date_to_db_string(purchase_dt)
    expiry_date_str = date_to_db_string(expiry_dt)
    doc_text = po_dokumentu if po_dokumentu is not None else "" # Handle None

    sql = """
        UPDATE Zalihe SET
            supply_name = ?,
            purchase_date = ?,
            purchase_price = ?,
            initial_quantity = ?,
            current_quantity = ?,
            unit = ?,
            market_id = ?,
            expiry_date = ?,
            po_dokumentu = ? -- Add new column to UPDATE
        WHERE supply_entry_id = ?
    """
    params = (
        name, purchase_date_str, price, initial_qty, current_qty, unit,
        market_id, expiry_date_str,
        doc_text, # Pass value for new column
        supply_entry_id
    )

    try:
        print(f"DEBUG DB UPDATE: Attempting to update supply_entry_id={supply_entry_id}")
        cursor.execute(sql, params)
        if cursor.rowcount > 0:
            conn.commit()
            success = True
            print(f"DEBUG DB UPDATE: Successfully updated supply entry ID {supply_entry_id}.")
        else:
            print(f"ERROR DB UPDATE: No row found with supply_entry_id={supply_entry_id}. Update failed.")
            conn.rollback()

    except sqlite3.IntegrityError as e:
        print(f"Database Integrity Error updating supply ID {supply_entry_id}: {e}")
        conn.rollback()
    except sqlite3.Error as e:
        print(f"General Database Error updating supply ID {supply_entry_id}: {e}")
        conn.rollback()
    finally:
        conn.close()

    return success

def adjust_stock_quantity(supply_entry_id: int, new_quantity: float, reason: str | None) -> bool:
    """
    Manually adjusts the current_quantity for a supply entry and logs the adjustment.

    Args:
        supply_entry_id: The ID of the supply entry to adjust.
        new_quantity: The new current quantity to set.
        reason: Optional reason for the adjustment.

    Returns:
        True if successful, False otherwise.
    """
    if not isinstance(supply_entry_id, int) or supply_entry_id <= 0:
        print(f"Error: Invalid supply_entry_id ({supply_entry_id}) for stock adjustment.")
        return False
    if not isinstance(new_quantity, (int, float)) or new_quantity < 0:
        print(f"Error: Invalid new_quantity ({new_quantity}) for stock adjustment. Must be non-negative.")
        return False

    conn = sqlite3.connect(DATABASE_FILE)
    cursor = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON;")
    success = False

    try:
        print(f"DEBUG DB ADJUST: Attempting stock adjustment for ID {supply_entry_id} to {new_quantity}")
        # --- Start Transaction ---
        cursor.execute("BEGIN TRANSACTION;")
        print("DEBUG DB ADJUST: Transaction started.")

        # 1. Get current details (old quantity and check initial quantity)
        cursor.execute(
            "SELECT current_quantity, initial_quantity FROM Zalihe WHERE supply_entry_id = ?",
            (supply_entry_id,)
        )
        result = cursor.fetchone()
        if not result:
            raise ValueError(f"Supply entry ID {supply_entry_id} not found for adjustment.")

        old_quantity = result[0]
        initial_quantity = result[1]

        # 2. Validate new quantity against initial quantity
        if new_quantity > initial_quantity + 0.0001: # Allow small tolerance
            raise ValueError(f"New quantity ({new_quantity}) cannot exceed initial quantity ({initial_quantity}).")

        # 3. Update Zalihe table
        print(f"DEBUG DB ADJUST: Updating Zalihe ID {supply_entry_id}: {old_quantity} -> {new_quantity}")
        cursor.execute(
            "UPDATE Zalihe SET current_quantity = ? WHERE supply_entry_id = ?",
            (new_quantity, supply_entry_id)
        )
        if cursor.rowcount == 0: # Should not happen if step 1 succeeded
             raise sqlite3.Error(f"Failed to update Zalihe table for ID {supply_entry_id} (rowcount 0).")

        # 4. Log the adjustment
        timestamp_str = datetime.now().isoformat(sep=' ', timespec='seconds') # Format timestamp
        print(f"DEBUG DB ADJUST: Logging adjustment: old={old_quantity}, new={new_quantity}, reason='{reason}'")
        cursor.execute(
            """INSERT INTO PodesavanjaZaliha
               (supply_entry_id, adjustment_timestamp, old_quantity, new_quantity, reason)
               VALUES (?, ?, ?, ?, ?)""",
            (supply_entry_id, timestamp_str, old_quantity, new_quantity, reason)
        )

        # --- Commit Transaction ---
        conn.commit()
        success = True
        print("DEBUG DB ADJUST: Transaction committed successfully.")

    except (sqlite3.Error, ValueError) as e:
        print(f"Error during stock adjustment transaction for ID {supply_entry_id}: {e}")
        if conn: conn.rollback()
        success = False
    finally:
        if conn: conn.close()
        print("--- DB ADJUST: Exiting adjust_stock_quantity ---")

    return success

def get_individual_stock_report_data() -> list[dict]:
    """
    Fetches individual supply entries with current_quantity > 0,
    suitable for a detailed inventory report.

    Returns:
        A list of dictionaries, where each dictionary represents a supply entry
        and contains keys: 'supply_entry_id', 'supply_name', 'purchase_date', 'unit',
        'purchase_price', 'current_quantity'. Returns an empty list on error.
    """
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row # Use dictionary cursor
    cursor = conn.cursor()
    stock_data = []
    # Select individual items where current quantity is positive
    # Use a small threshold for floating point comparison (safer than > 0)
    sql = """
        SELECT
            supply_entry_id,
            supply_name,
            purchase_date,   -- <<< ADDED purchase_date
            unit,
            purchase_price,
            current_quantity
        FROM Zalihe
        WHERE current_quantity > 0.0001
        ORDER BY supply_name, purchase_date -- Order by name, then purchase date
    """
    try:
        cursor.execute(sql)
        results = cursor.fetchall()
        stock_data = [dict(row) for row in results]
        print(f"DEBUG: Fetched {len(stock_data)} individual stock items for report.")
    except sqlite3.Error as e:
        print(f"Database error fetching individual stock report data: {e}")
        stock_data = [] # Ensure empty list is returned on error
    finally:
        conn.close()
    return stock_data

# filename: database_manager.py
# Add this new function

def get_all_meals_summary() -> list[dict]:
    """
    Fetches a summary of all saved meals (ID, Name, Creation Date).

    Returns:
        A list of dictionaries, each containing 'meal_id', 'meal_name',
        and 'creation_date' (as 'YYYY-MM-DD' string). Returns an empty list on error.
    """
    conn = sqlite3.connect(DATABASE_FILE)
    conn.row_factory = sqlite3.Row # Use dictionary cursor
    cursor = conn.cursor()
    meals_summary = []
    sql = """
        SELECT
            meal_id,
            meal_name,
            creation_date
        FROM Obroci
        ORDER BY creation_date DESC, meal_name ASC -- Show newest first
    """
    try:
        cursor.execute(sql)
        results = cursor.fetchall()
        meals_summary = [dict(row) for row in results]
        print(f"DEBUG DB: Fetched {len(meals_summary)} meal summaries.")
    except sqlite3.Error as e:
        print(f"Database error fetching all meal summaries: {e}")
        meals_summary = [] # Return empty list on error
    finally:
        conn.close()
    return meals_summary

def is_database_empty():
    """Checks if the core 'Zalihe' table is empty or non-existent."""
    conn = None
    try:
        if not os.path.exists(DATABASE_FILE):
            return True # File doesn't exist, so it's empty

        conn = sqlite3.connect(DATABASE_FILE)
        cursor = conn.cursor()

        # Check if the Zalihe table exists first
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='Zalihe';")
        table_exists = cursor.fetchone()
        if not table_exists:
            return True # Table doesn't exist, treat as empty

        # If table exists, check if it has any rows
        cursor.execute("SELECT COUNT(*) FROM Zalihe;")
        count = cursor.fetchone()[0]
        return count == 0 # Return True if count is 0 (empty)

    except sqlite3.Error as e:
        print(f"Warning: Could not check if database is empty: {e}")
        return False # Assume not empty if there's an error checking
    finally:
        if conn:
            conn.close()

# --- Keep the rest of your database_manager.py code ---