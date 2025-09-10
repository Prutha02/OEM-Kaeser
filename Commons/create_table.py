import mysql.connector
from mysql.connector import errorcode
import mysql.connector


# Database configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': 'actowiz',
    'database': 'kaeser'
}

# SQL to create the categories table
create_table_query = """
CREATE TABLE product_details (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id INT NOT NULL,
    part_number VARCHAR(255),
    name VARCHAR(255),
    model_id VARCHAR(255),
    secondary_identifiers JSON,
    manufacturer JSON,
    description TEXT,
    categories JSON,
    short_description TEXT,
    technical_specs JSON,
    manuals JSON,
    images JSON,
    attachments JSON,
    bom JSON,
    variants JSON,
    available_models JSON,
    product_details JSON,
    metadata JSON,
    scraped Boolean DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE
);  


DROP TABLE IF EXISTS categories;
CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    url VARCHAR(255) NOT NULL,
    level INT NOT NULL,
    parent_id INT NULL,
    FOREIGN KEY (parent_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE KEY uniq_name_parent (name, parent_id)
);

DROP TABLE IF EXISTS products;
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    category_id INT NOT NULL,
    product_url VARCHAR(255) NOT NULL,
    status VARCHAR(255) DEFAULT "pending",
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE KEY uniq_product (category_id, product_url)
);
"""

try:
    # Connect to the database
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()

    # Execute the table creation query
    cursor.execute(create_table_query)
    print("✅ Table 'categories' created successfully.")

except mysql.connector.Error as err:
    print(f"Error: {err}")

finally:
    if cursor:
        cursor.close()
    if conn:
        conn.close()
