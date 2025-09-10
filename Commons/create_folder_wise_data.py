# import os
# import uuid
# import hashlib
# import shutil
# import requests
# import json
# import re
# import mysql.connector
# import time
# from datetime import datetime
# from pathlib import Path
# from urllib.parse import urlparse
# from PyPDF2 import PdfReader
# import pandas as pd
#
# OEM = "kaeser"
# url_table = "product_details"
# FILES_DIR = Path(f"./{OEM}/files")
# FILES_INDEX_PATH = Path(f"./{OEM}/files.json")
# FILES_DIR.mkdir(parents=True, exist_ok=True)
#
# CONTENT_TYPE_EXTENSION_MAP = {
#     'image/jpeg': '.jpg',
#     'image/png': '.png',
#     'image/gif': '.gif',
#     'image/webp': '.webp',
#     'application/pdf': '.pdf',
#     'image/svg+xml': '.svg',
# }
#
# HEADERS = {
#     'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
# }
#
# def remove_whitespace(text):
#     symbols = ['™', '®', '©', '*', '•', '\xa0', '\n', '\u00b0', '\\u', '\u00d7']
#     clean = re.sub(r"[\t\n\s]+", " ", text).strip()
#     for sym in symbols:
#         clean = clean.replace(sym, '')
#     return clean.strip('| ')
#
# def safe_name(name):
#     return re.sub(r'[<>:"/\\|?*]', '', name).strip().strip('.')
#
# def calculate_file_hash(file_path):
#     sha256 = hashlib.sha256()
#     with open(file_path, "rb") as f:
#         for block in iter(lambda: f.read(4096), b""):
#             sha256.update(block)
#     return sha256.hexdigest()
#
# def download_and_index_file(url, path, files_index, max_retries=5):
#     if pd.isna(url):
#         return None
#
#     for attempt in range(max_retries):
#         try:
#             response = requests.get(url, headers=HEADERS)
#             response.raise_for_status()
#             content_type = response.headers.get('Content-Type', '').split(';')[0].lower()
#
#             if 'text/html' in content_type:
#                 raise Exception(f"{url} returned HTML")
#
#             ext = CONTENT_TYPE_EXTENSION_MAP.get(content_type) or Path(urlparse(url).path).suffix or '.bin'
#             original_name = os.path.basename(urlparse(url).path) or f"file{ext}"
#             temp_path = path / f"temp_{original_name}"
#
#             with open(temp_path, "wb") as f:
#                 f.write(response.content)
#
#             file_hash = calculate_file_hash(temp_path)
#
#             for entry in files_index["files"]:
#                 if entry["file_hash"] == file_hash:
#                     temp_path.unlink()
#                     return entry["file_uuid"]
#
#             file_uuid = f"{uuid.uuid4()}{ext}"
#             stored_path = path / file_uuid
#             shutil.move(temp_path, stored_path)
#
#             file_entry = {
#                 "file_name": original_name,
#                 "file_hash": file_hash,
#                 "file_uuid": file_uuid,
#                 "original_url": url,
#                 "extraction_time": datetime.utcnow().isoformat(),
#                 "file_size_bytes": os.path.getsize(stored_path),
#             }
#
#             if ext == ".pdf":
#                 try:
#                     reader = PdfReader(stored_path)
#                     file_entry["page_count"] = len(reader.pages)
#                 except:
#                     file_entry["page_count"] = None
#
#             files_index["files"].append(file_entry)
#             return file_uuid
#
#         except Exception as e:
#             print(f"[{attempt+1}/{max_retries}] Error downloading {url}: {e}")
#             time.sleep(1)
#     return None
#
# def database_connect():
#     return mysql.connector.connect(host="localhost", user="root", password="actowiz", database="kaeser")
#
# def get_data(row, all_files_index):
#     try:
#         product_files_index = {"files": []}
#         breadcrumbs = [safe_name(remove_whitespace(b)) for b in json.loads(row[8])]
#         product_dir = Path(f"./{OEM}", *breadcrumbs)
#         product_dir.mkdir(parents=True, exist_ok=True)
#
#         image_dir = product_dir / "image"
#         image_dir.mkdir(exist_ok=True)
#
#         # Download product images
#         Product_Image = []
#         for img in json.loads(row[12]):
#             url = img.get('url')
#             if url:
#                 uuid_img = download_and_index_file(url, image_dir, all_files_index)
#                 Product_Image.append(str(image_dir / uuid_img) if uuid_img else url)
#
#         # Download manuals
#         Documents = []
#         for manual in json.loads(row[11]):
#             url = manual.get('url')
#             if url:
#                 manual_uuid = download_and_index_file(url, FILES_DIR, all_files_index)
#                 file_path = str(FILES_DIR / manual_uuid) if manual_uuid else url
#                 try:
#                     page_count = len(PdfReader(file_path).pages)
#                 except:
#                     page_count = None
#                 Documents.append({
#                     "id": manual_uuid,
#                     "name": manual.get('name'),
#                     "file_path": file_path,
#                     "file_size_bytes": os.path.getsize(file_path),
#                     "language": "en",
#                     "page_count": page_count,
#                     "metadata": [{
#                         "collected_at": datetime.now().isoformat(),
#                         "data_source_url": url
#                     }]
#                 })
#
#         # Prepare base data
#         data = {
#             "id": row[2],
#             "name": row[3],
#             "model_id": row[4],
#             "secondary_identifiers": json.loads(row[5]),
#             "manufacturer": json.loads(row[6]),
#             "description": row[7],
#             "categories": json.loads(row[8]),
#             "short_description": row[9],
#             "technical_specs": json.loads(row[10]),
#             "manuals": Documents,
#             "images": Product_Image,
#             "attachments": json.loads(row[13]),
#             "bom": json.loads(row[14]),
#             "variants": json.loads(row[15]),
#             "available_models": json.loads(row[16]),
#             "product_details": json.loads(row[17]),
#             "metadata": json.loads(row[18])
#         }
#
#         # Process variants
#         variants = data["variants"]
#         if variants:
#             variant_base_dir = product_dir / safe_name(row[3])
#             variant_base_dir.mkdir(exist_ok=True)
#
#             for variant in variants:
#                 variant_name = variant.get('name') or f"variant_{uuid.uuid4().hex[:8]}"
#                 # Only sanitize for folder name (minimal cleanup for path safety)
#                 sanitized_folder_name = safe_name(variant_name)
#
#                 # ✅ For model_id: fully sanitize (remove special characters, replace with underscores)
#                 model_id_safe = variant_name.replace("–", "-").replace("—", "-")
#                 model_id_safe = re.sub(r'[^a-zA-Z0-9]+', '_', model_id_safe).strip('_')
#
#                 variant_folder = variant_base_dir / sanitized_folder_name
#                 variant_folder.mkdir(exist_ok=True)
#
#                 variant_image_dir = variant_folder / "image"
#                 variant_image_dir.mkdir(exist_ok=True)
#
#                 image_url = variant.get('image')
#                 variant_img = None
#                 if image_url:
#                     uuid_img = download_and_index_file(image_url, variant_image_dir, all_files_index)
#                     variant_img = str(variant_image_dir / uuid_img) if uuid_img else image_url
#
#                 # Set model_id using sanitized version
#                 variant_data = dict(data)
#                 variant_data["model_id"] = f"{safe_name(row[3])}_{model_id_safe}"
#                 variant_data["images"] = [variant_img] if variant_img else []
#                 variant_data["variants"] = []
#
#                 for section in data["product_details"]:
#                     if isinstance(section.get('description'), list):
#                         for desc in section['description']:
#                             img_url = desc.get('image')
#                             if img_url:
#                                 print("img_url::::", img_url)
#                                 uuid_img = download_and_index_file(img_url, image_dir, product_files_index)
#                                 desc['image'] = str(image_dir / uuid_img) if uuid_img else img_url
#
#                 print("data:::", data)
#                 # Save variant data
#                 with open(variant_folder / "data.json", "w", encoding="utf-8") as f:
#                     json.dump(variant_data, f, ensure_ascii=False, indent=2)
#
#                 variant["image"] = variant_img
#         else:
#             # Update product_details images
#             for section in data["product_details"]:
#                 if isinstance(section.get('description'), list):
#                     for desc in section['description']:
#                         img_url = desc.get('image')
#                         if img_url:
#                             uuid_img = download_and_index_file(img_url, image_dir, product_files_index)
#                             desc['image'] = str(image_dir / uuid_img) if uuid_img else img_url
#             # Write product data.json
#             with open(product_dir / "data.json", "w", encoding="utf-8") as f:
#                 json.dump(data, f, ensure_ascii=False, indent=2)
#
#             # Update DB
#             # conn = database_connect()
#             # cursor = conn.cursor()
#             # cursor.execute(f"UPDATE `{url_table}` SET scraped=%s, file=%s WHERE id=%s",
#             #                ('1', json.dumps(product_files_index["files"]), row[0]))
#             # conn.commit()
#             # conn.close()
#
#     except Exception as e:
#         print(f"Error processing row {row[0]}: {e}")
#
# def get_list(current, total):
#     conn = database_connect()
#     cursor = conn.cursor()
#     cursor.execute(f"SELECT * FROM {url_table} WHERE scraped='0' ORDER BY id")
#     rows = cursor.fetchall()
#     conn.close()
#
#     total_len = len(rows)
#     start = (current - 1) * (total_len // total)
#     end = start + (total_len // total)
#     return rows[start:end]
#
# if __name__ == "__main__":
#     url_list = get_list(1, 1)
#     all_files_index = {"files": []}
#
#     for row in url_list:
#         get_data(row, all_files_index)
#
#     with open(FILES_INDEX_PATH, "w", encoding="utf-8") as f:
#         json.dump(all_files_index, f, ensure_ascii=False, indent=2)
#
#     print(f"✅ Completed processing. Files index saved to {FILES_INDEX_PATH}")



# # import os
# # import json
# # import pymysql
# # import requests
# # import hashlib
# # from concurrent.futures import ThreadPoolExecutor, as_completed
# #
# # # Base folder to save output
# # BASE_DIR = r"D:\Prutha\OEM\Kaeser"
# #
# # # DB config
# # db_config = {
# #     "host": "localhost",
# #     "user": "root",
# #     "password": "actowiz",
# #     "database": "Kaeser",
# #     "port": 3306,
# #     "charset": "utf8mb4"
# # }
# #
# # PRODUCT_FIELDS = [
# #     "id", "part_number", "name", "url",
# #     "identifiers", "manufacturer", "description", "breadcrumbs", "short_description", "technical_specifications",
# #     "features_and_benefits",
# #     "manuals", "images", "attachments", "parts", "variants", "available_models", "product_details"
# # ]
# #
# # JSON_FIELDS = [
# #     "identifiers", "manufacturer", "breadcrumbs", "technical_specifications", "features_and_benefits",
# #     "manuals", "images", "attachments", "parts", "variants", "available_models", "product_details"
# # ]
# #
# #
# # def sanitize(text):
# #     invalid_chars = '<>:"/\\|?*'
# #     replace_map = {':': '-', '/': '-', '\\': '-', '|': '-', '?': '', '*': ''}
# #     for ch in invalid_chars:
# #         text = text.replace(ch, replace_map.get(ch, ''))
# #     return text.strip()
# #
# # def reorder_manufacturer(manu):
# #     reordered = {}
# #     # Order the fields as required
# #     if "name" in manu:
# #         reordered["name"] = manu["name"]
# #     if "description" in manu:
# #         reordered["description"] = manu["description"]
# #     if "website" in manu:
# #         reordered["website"] = manu["website"]
# #     if "logo_url" in manu:
# #         reordered["logo_url"] = manu["logo_url"]
# #     if "tags" in manu:
# #         reordered["tags"] = manu["tags"]
# #     if "founded_year" in manu:
# #         reordered["founded_year"] = manu["founded_year"]
# #     if "headquarters" in manu:
# #         reordered["headquarters"] = manu["headquarters"]
# #     return reordered
# #
# #
# # def reorder_productdetails_component(comp):
# #     reordered = {}
# #     if "name" in comp:
# #         reordered["name"] = comp["name"]
# #     if "image" in comp:
# #         reordered["image"] = comp["image"]
# #     if "description" in comp:
# #         reordered["description"] = comp["description"]
# #     return reordered
# #
# #
# # def reorder_manual(item):
# #     reordered = {}
# #     if "name" in item:
# #         reordered["name"] = item["name"]
# #     if "url" in item:
# #         reordered["url"] = item["url"]
# #     # Add more fields if needed
# #     for key, value in item.items():
# #         if key not in reordered:
# #             reordered[key] = value
# #     return reordered
# #
# #
# # def reorder_image(item):
# #     reordered = {}
# #     if "name" in item:
# #         reordered["name"] = item["name"]
# #     if "url" in item:
# #         reordered["url"] = item["url"]
# #     # Add more fields if needed
# #     for key, value in item.items():
# #         if key not in reordered:
# #             reordered[key] = value
# #     return reordered
# #
# #
# # def download_image(url, images_dir):
# #     if not url:
# #         return url
# #     try:
# #         ext = os.path.splitext(url.split("?")[0])[1] or ".jpg"
# #         url_hash = hashlib.md5(url.encode()).hexdigest()
# #         filename = f"{url_hash}{ext}"
# #         full_path = os.path.join(images_dir, filename)
# #
# #         relative_path = os.path.relpath(full_path, BASE_DIR).replace("\\", "/")
# #         prefixed_path = f"kaeser/{relative_path}"
# #
# #         if os.path.isfile(full_path):
# #             return prefixed_path
# #
# #         headers = {"User-Agent": "Mozilla/5.0"}
# #         resp = requests.get(url, headers=headers, timeout=10)
# #         if resp.status_code == 200:
# #             with open(full_path, "wb") as f:
# #                 f.write(resp.content)
# #             return prefixed_path
# #     except Exception as e:
# #         print(f"❌ Failed to download {url}: {e}")
# #     return url
# #
# #
# # def replace_images_recursive(data, images_path):
# #     if isinstance(data, dict):
# #         for k, v in data.items():
# #             if k == "image" and isinstance(v, str) and v.startswith("http"):
# #                 data[k] = download_image(v, images_path)
# #             elif k == "images" and isinstance(v, list):
# #                 for item in v:
# #                     if isinstance(item, dict) and "url" in item and isinstance(item["url"], str) and item["url"].startswith("http"):
# #                         item["url"] = download_image(item["url"], images_path)
# #             elif isinstance(v, (dict, list)):
# #                 replace_images_recursive(v, images_path)
# #     elif isinstance(data, list):
# #         for item in data:
# #             replace_images_recursive(item, images_path)
# #
# #
# # def replace_pdf_recursive(data, pdf_map):
# #     if isinstance(data, list):
# #         for item in data:
# #             replace_pdf_recursive(item, pdf_map)
# #     elif isinstance(data, dict):
# #         for k, v in data.items():
# #             if k == "url" and isinstance(v, str) and v.startswith("http"):
# #                 mapped = pdf_map.get(v)
# #                 if mapped:
# #                     data[k] = mapped
# #             elif isinstance(v, (dict, list)):
# #                 replace_pdf_recursive(v, pdf_map)
# #
# #
# # def process_product(row):
# #     path_string, product_id, product_url = row
# #     conn = pymysql.connect(**db_config)
# #     cursor = conn.cursor()
# #
# #     try:
# #         folder_parts = [sanitize(p) for p in path_string.split("|||")]
# #
# #         cursor.execute(f"""
# #             SELECT {', '.join(PRODUCT_FIELDS)}
# #             FROM product_details
# #             WHERE product_id = %s
# #             LIMIT 1
# #         """, (product_id,))
# #         product_row = cursor.fetchone()
# #         if not product_row:
# #             return
# #
# #         raw_data = dict(zip(PRODUCT_FIELDS, product_row))
# #         product_data = {key: raw_data[key] for key in PRODUCT_FIELDS}
# #
# #         for field in JSON_FIELDS:
# #             value = product_data.get(field)
# #             if isinstance(value, str):
# #                 try:
# #                     product_data[field] = json.loads(value)
# #                 except json.JSONDecodeError:
# #                     pass
# #
# #         product_name = sanitize(product_data.get("breadcrumbs")[-1]) if isinstance(product_data.get("breadcrumbs"),list) else sanitize(product_data.get("name"))
# #
# #         full_path = os.path.join(BASE_DIR, *folder_parts, product_name)
# #         images_path = os.path.join(full_path, "images")
# #         os.makedirs(images_path, exist_ok=True)
# #
# #         # Reorder product_details field
# #         if isinstance(product_data.get("product_details"), list):
# #             for section in product_data["product_details"]:
# #                 if isinstance(section.get("name"), list):
# #                     section["name"] = [reorder_productdetails_component(c) for c in section["name"]]
# #
# #         # Reorder manufacturer field
# #         if isinstance(product_data.get("manufacturer"), list):
# #             product_data["manufacturer"] = [reorder_manufacturer(m) for m in product_data["manufacturer"]]
# #
# #         # Reorder manuals
# #         if isinstance(product_data.get("manuals"), list):
# #             product_data["manuals"] = [reorder_manual(m) for m in product_data["manuals"] if isinstance(m, dict)]
# #
# #         # Reorder images
# #         if isinstance(product_data.get("images"), list):
# #             product_data["images"] = [reorder_image(img) for img in product_data["images"] if isinstance(img, dict)]
# #
# #         replace_images_recursive(product_data, images_path)
# #         pdf_mapping_path = os.path.join(BASE_DIR, "file.json")
# #         if os.path.exists(pdf_mapping_path):
# #             with open(pdf_mapping_path, "r", encoding="utf-8") as f:
# #                 file_records = json.load(f)
# #             pdf_map = {
# #                 file["original_url"]: f"kaeser/files/{file['file_uuid']}.pdf"
# #                 for file in file_records if "original_url" in file and "file_uuid" in file
# #             }
# #             replace_pdf_recursive(product_data.get("manuals", []), pdf_map)
# #         else:
# #             print("⚠️ file.json not found, skipping PDF replacement")
# #
# #         with open(os.path.join(full_path, "data.json"), "w", encoding="utf-8") as f:
# #             json.dump(product_data, f, ensure_ascii=False, indent=4)
# #
# #         print(f"✅ Saved: {full_path}/data.json")
# #
# #     except Exception as e:
# #         print(f"❌ Error processing product_id={product_id}: {e}")
# #     finally:
# #         cursor.close()
# #         conn.close()
# #
# #
# # if __name__ == '__main__':
# #     conn = pymysql.connect(**db_config)
# #     cursor = conn.cursor()
# #
# #     cursor.execute("""
# #         WITH RECURSIVE category_path AS (
# #             SELECT id, name, parent_id, CAST(name AS CHAR) AS path
# #             FROM categories
# #             WHERE parent_id IS NULL
# #             UNION ALL
# #             SELECT c.id, c.name, c.parent_id, CONCAT(cp.path, '|||', c.name)
# #             FROM categories c
# #             JOIN category_path cp ON cp.id = c.parent_id
# #         )
# #         SELECT category_path.path, products.id AS product_id, products.product_url
# #         FROM category_path
# #         JOIN products ON products.category_id = category_path.id
# #     """)
# #     rows = cursor.fetchall()
# #
# #     cursor.close()
# #     conn.close()
# #
# #     thread_pool_size = 10
# #     with ThreadPoolExecutor(max_workers=thread_pool_size) as executor:
# #         futures = [executor.submit(process_product, row) for row in rows]
# #         for future in as_completed(futures):
# #             try:
# #                 future.result()
# #             except Exception as e:
# #                 print(f"❌ Exception in thread: {e}")
# #
#

import os
import uuid
import hashlib
import shutil
from collections import OrderedDict
import requests
import pandas as pd
from datetime import datetime
from urllib.parse import urlparse
from pathlib import Path
import time
import json
import mysql.connector
import re
from PyPDF2 import PdfReader


# Configuration
url_table = "product_details"
OEM = "kaeser"
FILES_DIR = Path(f"./{OEM}/files")
FILES_INDEX_PATH = Path(f"./{OEM}/files.json")

def remove_whitespace(text):
    symbols_to_replace = ['™', '®', '©', '*', '•', '\xa0', '\n', '\u00b0', '\\u', '\u00d7']
    try:
        cleantext = re.sub(r"[\t\n\s]+", " ", text)
    except:
        cleantext = text

    if type(cleantext) is str:
        cleantext = cleantext.strip()
        while cleantext.startswith(' ') or cleantext.startswith('|'):
            cleantext = cleantext[1:]
        while "||" in cleantext or "| |" in cleantext:
            cleantext = cleantext.strip().replace('||', '|').replace('| |', '|').strip().strip(' |').strip()
        cleantext = cleantext.rstrip('| ').lstrip('| ')
        # print(cleantext[0])
        for symbol in symbols_to_replace:
            cleantext = re.sub(re.escape(symbol), '', cleantext)
    return cleantext


# EXCEL_PATH = fr"kaercher_data.xlsx"

# Create necessary directories
FILES_DIR.mkdir(parents=True, exist_ok=True)


# Load Excel file
# df = pd.read_excel(EXCEL_PATH).head(7)
# Load existing files index if exists
# if FILES_INDEX_PATH.exists() and FILES_INDEX_PATH.stat().st_size > 0:
#     with open(FILES_INDEX_PATH, "r", encoding="utf-8") as f:
#         files_index = json.load(f)
# else:
#     # If the file doesn't exist or is empty, initialize files_index
#     files_index = {"files": []}


# Connect to MySQL
def database_connect():
    try:
        conn = mysql.connector.connect(host="localhost", user="root", password="actowiz", database="kaeser")
        return conn
    except:
        print("database connection Error")
        return False


headers = {
    'Upgrade-Insecure-Requests': '1',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
    'sec-ch-ua': '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
}


def calculate_file_hash(file_path):
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


CONTENT_TYPE_EXTENSION_MAP = {
    'image/jpeg': '.jpg',
    'image/png': '.png',
    'image/gif': '.gif',
    'image/webp': '.webp',
    'application/pdf': '.pdf',
    'image/svg+xml': '.svg',
}


def download_and_index_file(url, path, files_index, max_retries=5):
    if pd.isna(url):
        return None

    attempt = 0
    while attempt < max_retries:
        try:
            response = requests.get(url, headers=headers)
            response.raise_for_status()

            content_type = response.headers.get('Content-Type', '').split(';')[0].lower()
            if 'text/html' in content_type:
                raise Exception(f"URL {url} returned HTML instead of a file.")

            # Determine file extension
            extension = CONTENT_TYPE_EXTENSION_MAP.get(content_type)

            # Fallback to file extension in URL
            if not extension:
                extension = Path(urlparse(url).path).suffix

            # Default to .bin if no extension found
            if not extension:
                extension = '.bin'

            # Generate file paths
            original_name = os.path.basename(urlparse(url).path) or f"file{extension}"
            temp_path = path / f"temp_{original_name}"

            with open(temp_path, "wb") as f:
                f.write(response.content)

            file_hash = calculate_file_hash(temp_path)

            # Check for duplicates
            for entry in files_index["files"]:
                if entry["file_hash"] == file_hash:
                    temp_path.unlink()
                    return entry["file_uuid"]

            file_uuid = f"{uuid.uuid4()}{extension}"
            stored_path = path / file_uuid
            shutil.move(temp_path, stored_path)

            file_entry = {
                "file_name": original_name,
                "file_hash": file_hash,
                "file_uuid": file_uuid,
                "original_url": url,
                "extraction_time": datetime.utcnow().isoformat(),
                "file_size_bytes": os.path.getsize(stored_path),
            }

            if extension.lower() == ".pdf":
                try:
                    reader = PdfReader(stored_path)
                    file_entry["page_count"] = len(reader.pages)
                except Exception as e:
                    print(f"⚠️ Failed to get page count for {stored_path}: {e}")
                    file_entry["page_count"] = None

            files_index["files"].append(file_entry)

            return file_uuid

        except Exception as e:
            attempt += 1
            print(f"[Retry {attempt}/{max_retries}] Error downloading {url}: {e}")
            time.sleep(1)

def safe_name(name):
    # Replace any illegal characters for Windows
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    # Remove trailing/leading spaces and dots
    return name.strip().strip('.')

def safe_name_variants(name):
    # Replace hyphens (normal and en/em dash) with space
    name = re.sub(r'[-–—]', ' ', name)
    # Remove illegal filesystem characters
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    # Remove other unwanted punctuation except alphanumerics and space
    name = re.sub(r'[^\w\s]', '', name)
    # Collapse multiple spaces to a single space
    name = re.sub(r'\s+', ' ', name)
    # Strip leading/trailing spaces and dots
    return name.strip(' .')

# Process each row in the Excel
# for _, row in df.iterrows():
def get_data(row, all_files_index):
    try:
        has_variants = False

        try:
            variants_data = json.loads(row[15])
            has_variants = bool(variants_data)
        except Exception as e:
            print(f"❌ Error parsing variants: {e}")
            variants_data = []

        breadcrumbs = json.loads(row[8])
        breadcrumb_parts = [safe_name(remove_whitespace(b)) for b in breadcrumbs]
        product_name = safe_name(remove_whitespace(row[3]))

        folder_parts = breadcrumb_parts + ([product_name] if not breadcrumb_parts or breadcrumb_parts[-1] != product_name else [])
        product_dir_base = Path(f"./{OEM}", *folder_parts)
        product_dir_base.mkdir(parents=True, exist_ok=True)

        image_path = product_dir_base / "image"
        image_path.mkdir(parents=True, exist_ok=True)

        Product_Image = []
        Documents = []

        # ========== VARIANT PROCESSING ==========
        if has_variants:
            for variant in variants_data:
                variant_name = safe_name(variant.get('name', f"variant_{uuid.uuid4().hex[:6]}"))
                product_dir = product_dir_base / variant_name
                product_dir.mkdir(parents=True, exist_ok=True)

                variant_image_path = product_dir / "image"
                variant_image_path.mkdir(parents=True, exist_ok=True)

                url = variant.get('image')
                if url:
                    image_uuid = download_and_index_file(url, variant_image_path, all_files_index)
                    Product_Image.append(str(variant_image_path / image_uuid) if image_uuid else url)

                # Manuals
                try:
                    manuals_data = json.loads(row[11])
                except:
                    manuals_data = []

                for manual in manuals_data:
                    url = manual.get('url')
                    manual_name = manual.get('name')
                    metadata = OrderedDict([
                        ("collected_at", datetime.now().isoformat()),
                        ("data_source_url", url)
                    ])
                    if url:
                        manual_uuid = download_and_index_file(url, FILES_DIR, all_files_index)
                        file_path = str(FILES_DIR / manual_uuid) if manual_uuid else url
                        try:
                            reader = PdfReader(file_path)
                            page_count = len(reader.pages)
                            file_size = os.path.getsize(file_path)
                        except Exception as e:
                            print(f"⚠️ Failed to read {file_path}: {e}")
                            page_count = None
                            file_size = None

                        Documents.append({
                            "id": manual_uuid,
                            "name": manual_name,
                            "description": None,
                            "manufacturer": None,
                            "file_path": file_path,
                            "file_size_bytes": file_size,
                            "language": "en",
                            "publication_date": None,
                            "version": None,
                            "page_count": page_count,
                            "metadata": metadata
                        })

                product_details_data = json.loads(row[17])
                for section in product_details_data:
                    if 'description' in section and isinstance(section['description'], list):
                        for desc_item in section['description']:
                            image_url = desc_item.get('image')
                            if image_url:
                                image_uuid = download_and_index_file(image_url, variant_image_path, all_files_index)
                                desc_item['image'] = str(variant_image_path / image_uuid) if image_uuid else image_url

                variant_clean_name = re.sub(r'[^a-zA-Z0-9]+', '_', variant_name).strip('_')
                model_id = f'{product_name}_{variant_clean_name}'

                data = {
                    "id": row[2],
                    "name": row[3],
                    "model_id": model_id,
                    "secondary_identifiers": json.loads(row[5]),
                    "manufacturer": json.loads(row[6]),
                    "description": row[7],
                    "categories": json.loads(row[8]),
                    "short_description": row[9],
                    "technical_specs": json.loads(row[10]),
                    "manuals": Documents,
                    "images": Product_Image,
                    "attachments": json.loads(row[13]),
                    "bom": json.loads(row[14]),
                    "available_models": json.loads(row[16]),
                    "product_details": product_details_data,
                    "metadata": json.loads(row[18])
                }

                with open(product_dir / "data.json", "w", encoding="utf-8") as d:
                    json.dump(data, d, ensure_ascii=False, indent=2)

        # ========== NO VARIANTS ==========
        else:
            try:
                product_images_data = json.loads(row[12])
                for img in product_images_data:
                    url = img.get('url')
                    if url:
                        image_uuid = download_and_index_file(url, image_path, all_files_index)
                        Product_Image.append(str(image_path / image_uuid) if image_uuid else url)
            except:
                pass

            try:
                manuals_data = json.loads(row[11])
                for manual in manuals_data:
                    url = manual.get('url')
                    name = manual.get('name')
                    metadata = OrderedDict([
                        ("collected_at", datetime.now().isoformat()),
                        ("data_source_url", url)
                    ])
                    if url:
                        manual_uuid = download_and_index_file(url, FILES_DIR, all_files_index)
                        file_path = str(FILES_DIR / manual_uuid) if manual_uuid else url
                        try:
                            reader = PdfReader(file_path)
                            page_count = len(reader.pages)
                        except Exception as e:
                            print(f"⚠️ Failed to get page count for {file_path}: {e}")
                            page_count = None

                        Documents.append({
                            "id": manual_uuid,
                            "name": name,
                            "description": None,
                            "manufacturer": None,
                            "file_path": file_path,
                            "file_size_bytes": os.path.getsize(file_path),
                            "language": "en",
                            "publication_date": None,
                            "version": None,
                            "page_count": page_count,
                            "metadata": metadata
                        })
            except:
                pass

            try:
                product_details_data = json.loads(row[17])
                for section in product_details_data:
                    if 'description' in section and isinstance(section['description'], list):
                        for desc_item in section['description']:
                            image_url = desc_item.get('image')
                            if image_url:
                                image_uuid = download_and_index_file(image_url, image_path, all_files_index)
                                desc_item['image'] = str(image_path / image_uuid) if image_uuid else image_url
            except:
                product_details_data = []

            data = {
                "id": row[2],
                "name": row[3],
                "model_id": row[4],
                "secondary_identifiers": json.loads(row[5]),
                "manufacturer": json.loads(row[6]),
                "description": row[7],
                "categories": json.loads(row[8]),
                "short_description": row[9],
                "technical_specs": json.loads(row[10]),
                "manuals": Documents,
                "images": Product_Image,
                "attachments": json.loads(row[13]),
                "bom": json.loads(row[14]),
                "available_models": json.loads(row[16]),
                "product_details": product_details_data,
                "metadata": json.loads(row[18])
            }

            with open(product_dir_base / "data.json", "w", encoding="utf-8") as d:
                json.dump(data, d, ensure_ascii=False, indent=2)

        # ========== UPDATE DB ==========
        try:
            conn = database_connect()
            if conn:
                mycursor = conn.cursor(buffered=True)
                mycursor.execute(f"UPDATE `{url_table}` SET scraped = %s, file = %s WHERE id = %s",
                                 ('1', json.dumps(all_files_index["files"]), row[0]))
                conn.commit()
                print(f"✅ DB updated for ID {row[0]}")
        except Exception as e:
            print(f"❌ DB update failed for row {row[0]}: {e}")
        finally:
            if conn:
                conn.close()

    except Exception as e:
        print(f"❌ get_data failed for row {row[0]}: {e}")



# get all url from database
def get_list(current_instances, total_instances):
    conn = database_connect()
    cursor = conn.cursor()
    cursor.execute(f"select * from {url_table} WHERE scraped ='0'ORDER BY id")
    combo_list = cursor.fetchall()
    total_product_urls_no = len(combo_list)
    conn.commit()
    conn.close()
    print("total_product_urls_no========>", len(combo_list))
    top_index = (current_instances - 1) * int(total_product_urls_no / total_instances)
    end_index = top_index + int(total_product_urls_no / total_instances)
    print(total_product_urls_no, top_index, end_index)

    urlList = [row for row in combo_list[top_index:end_index]]
    del combo_list
    return urlList


if __name__ == "__main__":
    start_time = time.time()
    url_list = get_list(1, 1)
    all_files_index = {"files": []}
    for idx,row in enumerate(url_list):
        print(f"fetching for category::::{idx}")
        get_data(row, all_files_index)

    with open(FILES_INDEX_PATH, "w", encoding="utf-8") as f:
        json.dump(all_files_index, f, ensure_ascii=False, indent=2)
    print(f"✅ Saved file index to {FILES_INDEX_PATH}")
    end_time = time.time()
    elapsed_time = end_time - start_time
    print("elapsed_time::::::",elapsed_time)

    # p = Pool(1)
    # a = p.map(get_data, url_list)
    # files =[]
    # for i in a:
    #     files.extend(i)
    # files_index['files'] = list(set(files))
#     conn = database_connect()
#     mycursor = conn.cursor(buffered=True)
#     mycursor.execute("SELECT `FILE` FROM `kaercher` WHERE `scraped`='1' AND `file`!=''")
#     combo_list = mycursor.fetchall()
#     for i in combo_list:
#         data = json.loads(i[0])[0]
#         print(data)
#         files.append(data)

#     # if FILES_INDEX_PATH.exists():
#     #     with open(FILES_INDEX_PATH, "r", encoding="utf-8") as f:
#     #         files_index = json.load(f)
#     with open(FILES_INDEX_PATH, "w", encoding="utf-8") as f:
#         f.write(json.dumps(files))
#     print("✅ Completed processing the Excel file and generating the structured output.")
# #Write the updated files index
