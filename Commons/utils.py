import os

import mysql.connector
import requests

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'actowiz',
    'database': 'kaeser'
}

def get_connection():
    """Returns a MySQL database connection."""
    try:
        conn = mysql.connector.connect(**db_config)
        return conn
    except mysql.connector.Error as err:
        print(f"❌ Connection error: {err}")
        return None

def create_tables():
    """Creates required tables in the database."""
    create_categories_table = """
    CREATE TABLE IF NOT EXISTS categories (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        url VARCHAR(255) NOT NULL,
        level INT NOT NULL,
        parent_id INT NULL,
        FOREIGN KEY (parent_id) REFERENCES categories(id) ON DELETE CASCADE,
        UNIQUE KEY uniq_name_parent (name, parent_id)
    );
    """

    create_products_table = """
    CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        category_id INT NOT NULL,
        product_url VARCHAR(255) NOT NULL,
        FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
        UNIQUE KEY uniq_product (category_id, product_url)
    );
    """

    conn = get_connection()
    if not conn:
        return

    try:
        cursor = conn.cursor()
        cursor.execute(create_categories_table)
        print("✅ Table 'categories' created successfully.")
        cursor.execute(create_products_table)
        print("✅ Table 'products' created successfully.")
    except mysql.connector.Error as err:
        print(f"❌ Error: {err}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def drop_tables():
    """Drops the products and categories tables if they exist."""
    drop_products_table = "DROP TABLE IF EXISTS products;"
    drop_categories_table = "DROP TABLE IF EXISTS categories;"

    conn = get_connection()
    if not conn:
        return

    try:
        cursor = conn.cursor()
        cursor.execute(drop_products_table)
        print("Table 'products' dropped successfully.")
        cursor.execute(drop_categories_table)
        print("Table 'categories' dropped successfully.")
    except mysql.connector.Error as err:
        print(f"❌ Error while dropping tables: {err}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def fetch_category_hierarchy(product_id):
    query = """
    WITH RECURSIVE category_hierarchy AS (
        SELECT
            c.id,
            c.name,
            c.url,
            c.level,
            c.parent_id
        FROM categories c
        JOIN products p ON p.category_id = c.id
        WHERE p.id = %s

        UNION ALL

        SELECT
            parent.id,
            parent.name,
            parent.url,
            parent.level,
            parent.parent_id
        FROM categories parent
        JOIN category_hierarchy ch ON ch.parent_id = parent.id
    )
    SELECT * FROM category_hierarchy
    ORDER BY level;
    """

    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor(dictionary=True)
        cursor.execute(query, (product_id,))
        result = cursor.fetchall()

        # Print or return the result
        # for row in result:
        #     print(row)

        return result

    except mysql.connector.Error as err:
        print(f"❌ Error: {err}")
        return []

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

def fetch_product_urls():
    """Fetch product URLs from the MySQL database."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id,product_url FROM products where status='pending'")
        result = cursor.fetchall()
        # urls = [row[0] for row in result]
        return result

    except mysql.connector.Error as err:
        print(f"Error: {err}")
        return []

    finally:
        if conn.is_connected():
            cursor.close()
            conn.close()

def save_product_page(product_id, product_url, save_dir="saved_pages"):
    os.makedirs("saved_pages",exist_ok=True)
    headers = {
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
    }
    filename = os.path.join(save_dir, f"product_page_{product_id}.html")

    # if os.path.exists(filename):
    #     print(f"✅ Already saved: {filename}")
    #     return

    try:
        # print(f"⬇️ Downloading ({product_id}): {product_url}")
        print(f"⬇️ fetching ({product_id}): {product_url}")
        response = requests.get(product_url, headers=headers, timeout=10)
        response.raise_for_status()

        with open(filename, "w", encoding="utf-8") as f:
            f.write(response.text)

        # print(f"💾 Saved: {filename}")
        return response.text
    except requests.RequestException as e:
        print(f"❌ Failed to download {product_url}: {e}")
        return None
