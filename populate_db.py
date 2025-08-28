import json
import sqlite3
import os
import re

def populate_database(json_file_path, db_path):
    # Check if the file exists
    if not os.path.exists(json_file_path):
        print(f"Error: The game data file was not found at '{json_file_path}'.")
        return

    # Delete old database file if it exists
    if os.path.exists(db_path):
        os.remove(db_path)

    print("Reading game data from Docs.json...")
    try:
        # Docs.json is encoded in UTF-16, with a Byte Order Mark
        with open(json_file_path, 'r', encoding='utf-16') as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"Error: The game data file was not found at '{json_file_path}'.")
        return
    except json.JSONDecodeError as e:
        print(f"Error decoding JSON: {e}")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            type TEXT NOT NULL,
            CHECK(type IN ('Raw', 'Fluid', 'Part'))
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipes (
            id TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            machine_id TEXT,
            crafting_time REAL NOT NULL,
            is_alternate INTEGER NOT NULL,
            CHECK(is_alternate IN (0, 1))
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipe_inputs (
            recipe_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            quantity REAL NOT NULL,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id),
            FOREIGN KEY (item_id) REFERENCES items(id)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS recipe_outputs (
            recipe_id TEXT NOT NULL,
            item_id TEXT NOT NULL,
            quantity REAL NOT NULL,
            FOREIGN KEY (recipe_id) REFERENCES recipes(id),
            FOREIGN KEY (item_id) REFERENCES items(id)
        )
    ''')
    conn.commit()

    # First pass: Populate the items table
    print("Populating 'items' table...")
    for entry in data:
        # Mark as Raw if from FGResourceDescriptor, else Part
        is_raw = '/Script/FactoryGame.FGResourceDescriptor' in entry.get('NativeClass', '')
        if '/Script/FactoryGame.FGItemDescriptor' in entry.get('NativeClass', '') or is_raw:
            for class_data in entry.get('Classes', []):
                class_name = class_data.get('ClassName')
                display_name = class_data.get('mDisplayName', '').strip()
                if not display_name and class_name:
                    display_name = class_name
                item_type = 'Raw' if is_raw else 'Part'
                if class_name and display_name:
                    cursor.execute("INSERT OR REPLACE INTO items (id, display_name, type) VALUES (?, ?, ?)",
                                   (class_name, display_name, item_type))
    conn.commit()

    # Second pass: Populate recipes and related tables
    print("Populating 'recipes' and related tables...")
    for entry in data:
        if '/Script/FactoryGame.FGRecipe' in entry.get('NativeClass', ''):
            for class_data in entry.get('Classes', []):
                recipe_id = class_data.get('ClassName')
                if not recipe_id or not recipe_id.startswith('Recipe_'):
                    continue

                recipe_display_name = class_data.get('mDisplayName', 'Unnamed Recipe').strip()
                if not recipe_display_name:
                    recipe_display_name = recipe_id
                
                machine_id_str = class_data.get('mProducedIn', '')
                machine_id = machine_id_str.split('"')[1] if '"' in machine_id_str else ''
                crafting_time = float(class_data.get('mManufactoringDuration', 0.0))
                
                # A recipe is considered alternate if "Alternate" is in its display name or ID.
                # This helps distinguish default recipes from unlockable ones.
                is_alternate_name = 'Alternate' in recipe_display_name
                is_alternate_id = 'Alternate_' in recipe_id
                is_alternate = 1 if is_alternate_name or is_alternate_id else 0

                cursor.execute("INSERT OR REPLACE INTO recipes (id, display_name, machine_id, crafting_time, is_alternate) VALUES (?, ?, ?, ?, ?)",
                               (recipe_id, recipe_display_name, machine_id, crafting_time, is_alternate))

                # Regex to extract item ID and quantity from a serialized string
                item_pattern = re.compile(r'ItemClass="([^"]+)",Amount=([0-9.]+)')
                
                # Parse ingredients
                ingredients_str = class_data.get('mIngredients', '')
                for match in item_pattern.finditer(ingredients_str):
                    item_class_name, quantity_str = match.groups()
                    # Extract just the class name from the Unreal path
                    item_class_name = item_class_name.split('.')[-1].replace("'", "")
                    quantity = float(quantity_str)
                    cursor.execute("INSERT INTO recipe_inputs (recipe_id, item_id, quantity) VALUES (?, ?, ?)",
                                   (recipe_id, item_class_name, quantity))

                # Parse products
                products_str = class_data.get('mProduct', '')
                for match in item_pattern.finditer(products_str):
                    item_class_name, quantity_str = match.groups()
                    # Extract just the class name from the Unreal path
                    item_class_name = item_class_name.split('.')[-1].replace("'", "")
                    quantity = float(quantity_str)
                    cursor.execute("INSERT INTO recipe_outputs (recipe_id, item_id, quantity) VALUES (?, ?, ?)",
                                   (recipe_id, item_class_name, quantity))
    
    conn.commit()
    conn.close()
    print("Database population complete. The srm_data.db file has been created.")

if __name__ == "__main__":
    populate_database('Docs.json', 'srm_data.db')