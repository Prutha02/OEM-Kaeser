import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
from Commons.utils import fetch_product_urls, save_product_page, fetch_category_hierarchy
from Parser.parse_data import get_product_details

product_urls = fetch_product_urls()
product_data_lst=[]
def process_product(product_id, product_url):
    return get_product_details(product_id, product_url)

with ThreadPoolExecutor(max_workers=1) as executor:
    # Submit tasks
    futures = {
        executor.submit(process_product, product_id, product_url): (product_id, product_url)
        for product_id, product_url in product_urls
    }

    for future in as_completed(futures):
        product_id, product_url = futures[future]
        try:
            product_data = future.result()
            if product_data:
                product_data_lst.extend(product_data)
        except Exception as e:
            print(f"Error processing {product_url}: {e}")

# Save to JSON
with open("data.json", "w", encoding="utf-8") as json_file:
    json.dump(product_data_lst, json_file, ensure_ascii=False, indent=4)

quit()

# # product_urls = [(1,"https://www.kaeser.com/int-en/products/reciprocating-compressors/oem")]
# for product_id,product_url in product_urls:
#     # request and save page
#     # with open(filename, "r", encoding="utf-8") as f:
#     #     html_content = f.read()
#
#     # fetch category
#     # get_categories = fetch_category_hierarchy(product_id=product_id)
#
#     # get product details
#     product_data = get_product_details(product_id, product_url)
#     if product_data:
#         product_data_lst.extend(product_data)


def safe_json_dumps(value):
    try:
        if isinstance(value, (list, dict)):
            return json.dumps(value, ensure_ascii=False)
        return value
    except Exception:
        return str(value)

with open("data.json", "r", encoding="utf-8") as f:
    data = json.load(f)
    df = pd.DataFrame(data)

    # Add an 'id' column at the front
    df.insert(0, "id", [str(i + 1) for i in range(len(df))])

    # Convert any list/dict columns to JSON strings
    for col in df.columns:
        df[col] = df[col].apply(safe_json_dumps)

    # Save to Excel
    df.to_excel("Kaeser_products.xlsx", index=False)
    print("✅ Excel saved as Kaeser_products.xlsx")
