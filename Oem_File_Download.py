import time
import pymysql
import requests
import os
import mimetypes
from urllib.parse import urlparse
import ast
import uuid
import threading
import hashlib
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
import json

class FileDownloader:
    def __init__(self, start: int, end: int):
        self.start = start
        self.end = end

        self.db_config = {
            "host": "localhost",
            "user": "root",
            "password": "actowiz",
            "database": "Kaeser",
            "port": 3306,
            "charset": "utf8mb4"
        }

        self.file_download_column_name = "manuals"
        self.oem_name = 'kaeser'
        self.table_name = "product_details"
        self.base_output_folder = r'D:\Prutha\OEM'

        self.document_label='name'
        self.document_link='url'

        self.lock = threading.Lock()
        self.json_lock = threading.Lock()
        self.downloaded_hashes = set()  # Track downloaded URLs by SHA-256 hash
        self.file_json_path = os.path.join(self.base_output_folder,self.oem_name, "file.json")

    def sha256_hash(self, input_str):
        return hashlib.sha256(input_str.encode("utf-8")).hexdigest()

    def save_to_file_json(self, file_info):
        with self.json_lock:
            data = []
            if os.path.exists(self.file_json_path):

                with open(self.file_json_path, "r", encoding="utf-8") as f:
                    try:
                        data = json.load(f)
                    except:
                        data = []

            data.append(file_info)

            with open(self.file_json_path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)

    def download_and_update(self, oem_name, urls, row_id):
        failed = False
        valid_url_found = False

        for url_entry in urls:
            if isinstance(url_entry, dict):
                url = url_entry.get(f"{self.document_link}") or url_entry.get("original_url") or ""
                file_name = url_entry.get(f'{self.document_label}') or url_entry.get("file_name") or "unknown"
            else:
                url = url_entry
                file_name = "unknown"

            if not url or url == "N/A":
                continue

            valid_url_found = True
            url_hash = self.sha256_hash(url)

            with self.lock:
                if url_hash in self.downloaded_hashes:
                    print(f"Skipping already downloaded URL: {url}")
                    continue
                self.downloaded_hashes.add(url_hash)

            # Prepare output path and file details
            content_type = None
            ext = '.pdf'
            try:
                head = requests.head(url, timeout=5, allow_redirects=True)
                content_type = head.headers.get('content-type')
            except:
                pass

            if content_type:
                guessed_ext = mimetypes.guess_extension(content_type)
                if guessed_ext:
                    ext = guessed_ext
            else:
                parsed_ext = os.path.splitext(urlparse(url).path)[1]
                if parsed_ext:
                    ext = parsed_ext

            filename = f"{uuid.uuid1()}{ext}"
            save_folder = os.path.join(self.base_output_folder, oem_name, "files")
            os.makedirs(save_folder, exist_ok=True)
            output_path = os.path.join(save_folder, filename)

            # Retry logic
            max_retries = 5
            attempt = 0
            while attempt < max_retries:
                try:
                    response = requests.get(url, stream=True, timeout=10)
                    response.raise_for_status()
                    with open(output_path, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)
                    print(f"Downloaded: {output_path}")

                    # Save metadata
                    file_info = {
                        "file_name": file_name,
                        "file_hash": url_hash,
                        "file_uuid": filename.split('.')[0],
                        "original_url": url,
                        "extraction_time": datetime.now().isoformat(),
                        "file_size_bytes": os.path.getsize(output_path)
                    }
                    self.save_to_file_json(file_info)
                    break  # Success
                except Exception as e:
                    print(f"[Retry {attempt + 1}/{max_retries}] Failed to download {url}: {e}")
                    attempt += 1
                    time.sleep(3)  # Wait 3 seconds before retry
                    if attempt == max_retries:
                        failed = True
                        with self.lock:
                            self.downloaded_hashes.remove(url_hash)

        if valid_url_found and not failed:
            conn = pymysql.connect(**self.db_config)
            try:
                with conn.cursor() as cursor:
                    update_sql = f"UPDATE {self.table_name} SET scraped = %s WHERE id = %s"
                    cursor.execute(update_sql, (1, row_id))
                conn.commit()
            finally:
                conn.close()

    def run(self):
        limit_offset = self.start
        limit_count = self.end - self.start

        main_conn = pymysql.connect(**self.db_config)

        try:
            with main_conn.cursor() as cursor:
                sql = f"""
                    SELECT id, Manufacturer, {self.file_download_column_name}
                    FROM {self.table_name}
                    WHERE scraped = 0
                    LIMIT {limit_offset}, {limit_count}
                """
                cursor.execute(sql)
                rows = cursor.fetchall()

            with ThreadPoolExecutor(max_workers=10) as executor:
                for row in rows:
                    row_id = row[0]
                    oem_name = "Kaeser"
                    doc_list_raw = row[2]
                    if doc_list_raw:
                        if isinstance(doc_list_raw, str):
                            doc_list = ast.literal_eval(doc_list_raw)
                        else:
                            doc_list = doc_list_raw

                        executor.submit(self.download_and_update, oem_name, doc_list, row_id)

        finally:
            main_conn.close()


if __name__ == "__main__":
    downloader = FileDownloader(start=0, end=60)
    downloader.run()
