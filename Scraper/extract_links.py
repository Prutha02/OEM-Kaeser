import requests
from parsel import Selector
from Commons.utils import get_connection

# DB connection
conn = get_connection()
cursor = conn.cursor()


def insert_category(name, url, level, parent_id=None):
    query = """
        SELECT id FROM categories
        WHERE name = %s AND (parent_id = %s OR (parent_id IS NULL AND %s IS NULL))
    """
    cursor.execute(query, (name.strip(), parent_id, parent_id))
    existing = cursor.fetchone()
    if existing:
        return existing[0]

    # Insert new category
    insert_query = """
        INSERT INTO categories (name, url, level, parent_id)
        VALUES (%s, %s, %s, %s)
    """
    cursor.execute(insert_query, (name.strip(), url, level, parent_id))
    conn.commit()
    return cursor.lastrowid


def insert_product(category_id, product_url):
    cursor.execute("""
        SELECT id FROM products WHERE product_url = %s
    """, (product_url,))
    if cursor.fetchone():
        return  # Skip if already exists

    cursor.execute("""
        INSERT INTO products (category_id, product_url)
        VALUES (%s, %s)
    """, (category_id, product_url))
    conn.commit()


def fetch_first_level_urls(html_content, base_url):
    selector = Selector(text=html_content)
    first_level_urls = selector.xpath(".//div[@class='half-width-component']/div/a/@href").getall()
    first_level_categories = selector.xpath(".//div[@class='item-block__img-content__title']/text()").getall()

    for idx, (url, name) in enumerate(zip(first_level_urls, first_level_categories), start=1):
        name = name.strip()
        full_url = f"{base_url}{url}"
        print(f"Main Category {idx}: {name}: {full_url}")

        # Insert level 1 category
        category_id = insert_category(name, full_url, level=1, parent_id=None)

        # Begin recursive parsing
        fetch_categories_recursively(full_url, base_url=base_url, parent_id=category_id, level=2)


def fetch_categories_recursively(current_url, base_url, parent_id=None, level=1):
    headers = {
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
    }

    try:
        response = requests.get(current_url, headers=headers, timeout=10)
        response.raise_for_status()
        selector = Selector(text=response.text)

        # blocks = selector.xpath('//div[@class="item-block catg-block full-width-component"]')
        blocks = selector.xpath('//div[@class="item-block catg-block"]')
        if blocks:
            category_urls = blocks.xpath('./a/@href').getall()
            category_names = blocks.xpath(".//div[@class='item-block__img-content__title']/text()").getall()
            for idx, (url, name) in enumerate(zip(category_urls, category_names), start=1):
                name = name.strip()
                # name = url.split("/")[-1]
                full_url = f"{base_url}{url}"
                try:
                    sub_resp = requests.get(full_url, headers=headers, timeout=10)
                    sub_resp.raise_for_status()
                    sub_sel = Selector(text=sub_resp.text)
                    # deeper_blocks = sub_sel.xpath('//div[@class="item-block catg-block full-width-component"]')
                    deeper_blocks = sub_sel.xpath('//div[@class="item-block catg-block"]')
                    if deeper_blocks:
                        print(name, full_url, level, parent_id)
                        category_id = insert_category(name, full_url, level=level, parent_id=parent_id)
                        print(f"{'  ' * level}↳ Level {level}: {name} ({full_url})")
                        fetch_categories_recursively(full_url, base_url=base_url, parent_id=category_id,
                                                     level=level + 1)
                    else:
                        print(f"{'  ' * level}📦 Product Page: {full_url}")
                        insert_product(parent_id, full_url)

                except requests.RequestException as sub_err:
                    print(f"{'  ' * level}⚠️ Failed subcategory URL: {full_url} | {sub_err}")
        else:
            print(f"{'  ' * level}📦 Final Product Page: {current_url}")
            insert_product(parent_id, current_url)

    except requests.RequestException as err:
        print(f"{'  ' * level}❌ Error fetching URL: {current_url} | {err}")


if __name__ == '__main__':
    base_url = "https://www.kaeser.com"
    start_url = f"{base_url}/int-en/products/"

    response = requests.get(start_url, headers={
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'
    })
    response.raise_for_status()

    fetch_first_level_urls(response.text, base_url=base_url)
