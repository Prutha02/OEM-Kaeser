import json
import re
import time
from datetime import datetime
from io import StringIO
import pandas as pd
import requests
from lxml import html
from parsel import Selector
from Commons.utils import get_connection, save_product_page
import hashlib


def compute_hash(n: str) -> str:
    encoded = n.encode('utf-8')
    sha256_hash = hashlib.sha256(encoded).digest()
    hex_string = ''.join(f'{b:02x}' for b in sha256_hash)
    return hex_string

def get_download_links(codes, hash_key):
    headers = {
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
    }
    url = 'https://www.kaeser.com/int-en/api/GetDownloadLinkListData'
    params = {'compIds': codes, 'hash': hash_key}

    for attempt in range(3):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=10)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            print(f"Attempt {attempt + 1}/3 ❌ Failed to fetch download links: {e}")
            if attempt < 2:
                time.sleep(2 ** attempt)  # Backoff: 1s, 2s
            else:
                print("⚠️ All retries failed.")
    return None

# def insert_product_detail(product_id, product_data):
#     conn = get_connection()
#     cursor = conn.cursor()
#
#     sql = """
#     INSERT INTO product_details (
#         product_id,
#         part_number,
#         name,
#         url,
#         identifiers,
#         manufacturer,
#         description,
#         categories,
#         short_description,
#         technical_specifications,
#         features_and_benefits,
#         manuals,
#         images,
#         attachments,
#         parts,
#         variants,
#         available_models,
#         product_details
#     ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
#     ON DUPLICATE KEY UPDATE
#         part_number=VALUES(part_number),
#         name=VALUES(name),
#         url=VALUES(url),
#         identifiers=VALUES(identifiers),
#         manufacturer=VALUES(manufacturer),
#         description=VALUES(description),
#         categories=VALUES(categories),
#         short_description=VALUES(short_description),
#         technical_specifications=VALUES(technical_specifications),
#         features_and_benefits=VALUES(features_and_benefits),
#         manuals=VALUES(manuals),
#         images=VALUES(images),
#         attachments=VALUES(attachments),
#         parts=VALUES(parts),
#         variants=VALUES(variants),
#         available_models=VALUES(available_models),
#         product_details=VALUES(product_details)
#     """
#
#     cursor.execute(sql, (
#         product_id,
#         product_data["part_number"],
#         product_data["name"],
#         product_data["url"],
#         json.dumps(product_data["identifiers"]),
#         json.dumps(product_data["manufacturer"]),
#         product_data["description"],
#         json.dumps(product_data["categories"]),
#         product_data["short_description"],
#         json.dumps(product_data["technical_specifications"]),
#         json.dumps(product_data["features_and_benefits"]),
#         json.dumps(product_data["manuals"]),
#         json.dumps(product_data["images"]),
#         json.dumps(product_data["attachments"]),
#         json.dumps(product_data["parts"]),
#         json.dumps(product_data["variants"]),
#         json.dumps(product_data["available_models"]),
#         json.dumps(product_data["product_details"]),
#     ))
#
#     cursor.execute("UPDATE kaeser.products SET status = 'done' WHERE id = %s", (product_id,))
#
#     conn.commit()
#     conn.close()

def insert_product_detail(product_id, product_data):
    conn = get_connection()
    cursor = conn.cursor()

    # 1️⃣ Try to update first
    update_sql = """
    UPDATE product_details
    SET
        product_id=%s, 
        part_number=%s,
        name=%s,
        model_id=%s,
        secondary_identifiers=%s,
        manufacturer=%s,
        description=%s,
        categories=%s,
        short_description=%s,
        technical_specs=%s,
        manuals=%s,
        images=%s,
        attachments=%s,
        bom=%s,
        variants=%s,
        available_models=%s,
        product_details=%s,
        metadata=%s
    WHERE id=%s
    """
    update_values = (
        product_data["product_id"],
        product_data["part_number"],
        product_data["name"],
        product_data["model_id"],
        json.dumps(product_data["secondary_identifiers"]),
        json.dumps(product_data["manufacturer"]),
        product_data["description"],
        json.dumps(product_data["categories"]),
        product_data["short_description"],
        json.dumps(product_data["technical_specs"]),
        json.dumps(product_data["manuals"]),
        json.dumps(product_data["images"]),
        json.dumps(product_data["attachments"]),
        json.dumps(product_data["bom"]),
        json.dumps(product_data["variants"]),
        json.dumps(product_data["available_models"]),
        json.dumps(product_data["product_details"]),
        json.dumps(product_data["metadata"]),
        product_id
    )

    cursor.execute(update_sql, update_values)

    # 2️⃣ If no row was updated, do insert
    if cursor.rowcount == 0:
        insert_sql = """
        INSERT INTO product_details (
            product_id, 
            part_number,
            name,
            model_id,
            secondary_identifiers,
            manufacturer,
            description,
            categories,
            short_description,
            technical_specs,
            manuals,
            images,
            attachments,
            bom,
            variants,
            available_models,
            product_details,
            metadata
        ) VALUES (%s,%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        insert_values = (
            product_data["product_id"],
            product_data["part_number"],
            product_data["name"],
            product_data["model_id"],
            json.dumps(product_data["secondary_identifiers"]),
            json.dumps(product_data["manufacturer"]),
            product_data["description"],
            json.dumps(product_data["categories"]),
            product_data["short_description"],
            json.dumps(product_data["technical_specs"]),
            json.dumps(product_data["manuals"]),
            json.dumps(product_data["images"]),
            json.dumps(product_data["attachments"]),
            json.dumps(product_data["bom"]),
            json.dumps(product_data["variants"]),
            json.dumps(product_data["available_models"]),
            json.dumps(product_data["product_details"]),
            json.dumps(product_data["metadata"]),
        )

        cursor.execute(insert_sql, insert_values)

    # 3️⃣ Update status in kaeser.products
    cursor.execute("UPDATE kaeser.products SET status = 'done' WHERE id = %s", (product_id,))

    conn.commit()
    conn.close()

def create_productid(text):
    text = text.lower().strip()
    # Replace non-alphanumeric characters with '-'
    text = re.sub(r'[^a-z0-9]+', '-', text)
    # Remove leading/trailing hyphens
    text = text.strip('-')
    return text

def get_product_details(product_id, product_url):
    all_products_data = []
    try:
        html_content = save_product_page(product_id, product_url)
        if html_content:
            selector = Selector(text=html_content)

            # Product name
            product_name = selector.xpath('//h1[@class="title-1"]/text()').get().replace('\u00a0', ' ').strip()
            # Short description
            product_short_desc = selector.xpath('//h2[@class="paragraph-heading"]/text()').get()

            # Breadcrumbs
            breadcrumb_items = selector.xpath('//ul[contains(@class, "breadcrumb")]/li[position() > 1]')
            breadcrumb = breadcrumb_items.xpath('normalize-space(string())').getall()

            # description
            product_desc = selector.xpath('//div[@class="full-width-component"]/span')[0]
            description_lines = []

            for child in product_desc.xpath('./*'):
                tag = child.root.tag
                if tag == 'p' and child.xpath(
                        './/strong[contains(text(), "Your advantages") or contains(text(), "Your benefits")]'):
                    break
                if tag == 'p':
                    text = ' '.join(child.xpath('.//text()').getall()).strip().replace('\u00a0', ' ')
                    skip_starts = ["available models", "your benefits", "your advantages", "the benefits"]
                    if text and not any(text.lower().startswith(s) for s in skip_starts):
                        description_lines.append(text)
                elif tag == 'ul' and 'bulletlist' in (child.attrib.get('class') or ''):
                    for li in child.xpath('./li'):
                        bullet_text = ' '.join(li.xpath('.//text()').getall()).strip().replace('\u00a0', ' ')
                        if bullet_text:
                            description_lines.append(f"- {bullet_text}")

            product_long_description = '\n'.join(description_lines)

            full_description = f"{product_short_desc.strip()}\n{product_long_description.strip()}" if product_short_desc else product_long_description.strip()

            # Product Image
            product_image = []
            pictures = selector.xpath('//div[@class="carousel-item selected"]/picture')
            img_name = selector.xpath('//div[@class="carousel-item selected"]/div/p/text()').get()
            if img_name:
                img_name = img_name.replace('\xa0', ' ').strip()
            else:
                img_name = None


            if pictures:
                picture_html = pictures[0].get()
                picture_element = html.fromstring(picture_html)
                product_image_list = picture_element.xpath('.//img/@src')
                if product_image_list:
                    prod_image = product_image_list[0]
                    product_image.append({"name":img_name,"url":prod_image})

            # Variants
            variants = []
            variant_tags = selector.xpath("//div[@class='carousel-indicators']/a")
            for variant in variant_tags:
                variant_img_url = variant.xpath(".//img/@src").get()
                variant_desc = variant.xpath("normalize-space(./div/text())").get()
                if variant_desc:
                    variant_desc = variant_desc.replace('\xa0', ' ')
                    variant_desc = re.sub(r'\s+', ' ', variant_desc).strip()
                variants.append({"name": variant_desc or None, "image": variant_img_url})

            # Manuals
            manuals = []
            pdf_links = selector.xpath('//a[contains(@class, "download-text-link")]/@class').getall()
            code_list = [re.search(r'download-text-link-(\d+)', attr).group(1) for attr in pdf_links if
                         re.search(r'download-text-link-(\d+)', attr)]
            codes = ','.join(code_list)
            hash_key = compute_hash(codes)
            if codes:
                download_links = get_download_links(codes, hash_key)
                if download_links:
                    download_links = json.loads(download_links)
                    for item in download_links:
                        href = item.get('LinkUrl')
                        label = item.get('LinkText')
                        if label and href:
                            if ' (PDF' in label:
                                label = label.split(' (PDF')[0].strip()
                            manuals.append({'name': label, 'url': href})

            # Features and benefits
            benefits = []

            ul = selector.xpath('//ul[@class="checklist"]')[0]
            li_items = ul.xpath('./li')
            for li in li_items:
                # Extract key from <strong>
                key = li.xpath('./strong//text()').getall()
                key = ''.join(key).strip().replace(":", "")

                # Extract full text including links and inline elements
                value_parts = li.xpath('.//text()').getall()
                value = ' '.join(value_parts).replace('\xa0', ' ').replace('\n', ' ').strip()
                value = re.sub(r'\s+', ' ', value)  # collapse extra spaces

                # Remove duplicate key prefix from value
                if key and value.lower().startswith(key.lower()):
                    value = value[len(key):].strip(" :-")

                if key:
                    benefits.append({key: value if value else None})

            combined_description = full_description.strip() if full_description else None
            if benefits:
                combined_description += "\n\nFeatures & Benefits:\n"
                for benefit in benefits:
                    combined_description += f"\n{benefit}"

            # Product details
            product_details = []
            accordion_blocks = selector.xpath(
                '((//div[@class="general-content"]/div/*[self::h2 or self::h3])[last()]/ancestor::div[@class="full-width-component"]/ancestor::div[@class="general-content"]/div[starts-with(@id, "accordion")])')
            if not accordion_blocks:
                general_content = selector.xpath('/html/body/div[1]/main/div[2]/div/div/div/div/div/div[3]/div')
                accordion_blocks = general_content.xpath(
                    '//div[contains(@class, "accordion") and contains(@class, "full-width-component")]')

            for accordion in accordion_blocks:
                section_title = accordion.xpath('.//button[contains(@class, "accordion-button")]/text()').get(
                    default="").strip().replace('\xa0', ' ')

                section_data = {"name": section_title, "description": []}

                table_node = accordion.xpath('.//table')
                if table_node:
                    table = table_node[0]
                    # Step 1: Extract headers relative to this table
                    headers = table.xpath('.//thead//tr[1]/*')
                    header_names = [h.xpath('normalize-space(string())').get().replace('\xa0', ' ') for h in headers]

                    # Step 2: Extract rows and data relative to this table
                    table_data = []
                    rows = table.xpath('.//tbody//tr')
                    for row in rows:
                        cells = row.xpath('./th|./td')
                        row_data = {}

                        for i, cell in enumerate(cells):
                            key = header_names[i] if i < len(header_names) else f"Column{i + 1}"
                            val = cell.xpath('normalize-space(string())').get().replace('\xa0', ' ')
                            row_data[key] = val

                        table_data.append(row_data)

                    # table_html = table_node[0].get()
                    # df = pd.read_html(StringIO(table_html))[0]
                    # table_data = df.to_dict(orient="records")
                    # for row in table_data:
                    #     for key in row:
                    #         val = row[key]
                    #         if isinstance(val, float) and math.isnan(val):
                    #             row[key] = ""
                    #         else:
                    #             row[key] = str(val).replace("\xa0", " ").strip()
                    section_data["description"].append({"name": None, "description": table_data})
                else:
                    components = accordion.xpath(
                        './/div[contains(@class, "full-width-component") or contains(@class, "half-width-component")]')
                    for comp in components:
                        title = comp.xpath('.//p[@property="subheading" or @property="paragraphHeading"]/text()').get(
                            default="").strip().replace('\u00a0', ' ')

                        component_entry = {}
                        if title:
                            component_entry["name"] = title

                        # More robust image lookup
                        image = comp.xpath(
                            './/div[contains(@class, "image-content-block") or contains(@class, "contentImage")]//img/@src').get()
                        if image:
                            component_entry["image"] = image.strip()

                        # Ordered description preserving <p>, <ul>, <ol> order
                        content_node = comp.xpath('.//span[@property="content"]')
                        bullets = []

                        for child in content_node.xpath('./*'):
                            tag = child.root.tag.lower()
                            if tag == "p":
                                text = ' '.join(child.xpath('.//text()').getall()).replace('\u00a0', ' ').strip()
                                if text:
                                    bullets.append(text)
                            elif tag in ("ul", "ol"):
                                li_items = child.xpath('./li')
                                for li in li_items:
                                    item = ' '.join(li.xpath('.//text()').getall()).replace('\u00a0', ' ').strip()
                                    if item:
                                        bullets.append(item)

                        if bullets:
                            component_entry["description"] = '\n'.join(bullets)

                        if any(k in component_entry for k in ("name", "image", "description")):
                            section_data["description"].append(component_entry)

                product_details.append(section_data)

            # Available Models
            available_models_data = []
            available_models = selector.xpath(
                '//div[@class="full-width-component"]/span/p[strong[contains(., "Available models:")]]/following-sibling::*[@class="table-responsive"]')
            if available_models:
                available_models_table_html = available_models.get()
                available_models_df = pd.read_html(StringIO(available_models_table_html))[0]
                available_models_data = available_models_df.to_dict(orient="records")

            # get video
            video_js = selector.xpath('//div[@class="video-wrap"]/video-js')
            account_id = video_js.xpath('@data-account').get()
            player_id = video_js.xpath('@data-player').get()
            video_id = video_js.xpath('@data-video-id').get()

            if account_id and player_id and video_id:
                video_url = f"https://players.brightcove.net/{account_id}/{player_id}_default/index.html?videoId={video_id}"
            else:
                video_url = None

            # manufacture details
            manufacturer = [{
                "name": "Kaeser Kompressoren SE",
                "description":None,
                "website": "https://www.kaeser.com",
                "logo_url":"https://d15gaovuyz6h3b.cloudfront.net/image/204664918567/image_bmim9gr4uh75l9iiiuc8b9hb4i/-FPNG-S130x37",
                "tags":None,
                "founded_year": 1919,
                "headquarters":"Carl-Kaeser Straße 26, 96450 Coburg, Germany"
                    }]

            metadata = {
                "collected_at": datetime.now().isoformat(),
                "data_source_url":product_url,
                "scraper_version": None,
                "last_updated":None,
                "confidence_score":None,
                "processing_notes":None
            }

            part_number = create_productid(product_name)
            print("product_id::::::",part_number)
            print("product_name::::::",product_name)
            product_data = {
                "product_id":product_id,
                "part_number":part_number,
                "name": product_name.strip() if product_name else None,
                "model_id": product_name.strip() if product_name else None,
                "secondary_identifiers":[],
                "manufacturer": manufacturer,
                "description": combined_description if combined_description else None,
                "categories": breadcrumb if breadcrumb else [],
                "short_description":None,
                "technical_specs":[],
                # "features_and_benefits": benefits if benefits else [],
                "manuals": manuals if manuals else [],
                "images": product_image if product_image else [],
                # "video_url": video_url,
                "attachments":[],
                "bom":[],
                "variants": variants if variants else [],
                "available_models": available_models_data if available_models_data else [],
                "product_details": product_details if product_details else [],
                "metadata": metadata
            }
            insert_product_detail(product_id, product_data)
            print(f"Inserted product details for product ID: {product_id}")
            all_products_data.append(product_data)

        return all_products_data
    except Exception as e:
        print(f"Error extracting product details: {product_url} ::: {e}")
