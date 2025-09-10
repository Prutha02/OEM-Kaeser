import os
import datetime
import json
from collections import OrderedDict

BASE_DIR = r"D:\Prutha\OEM\Commons\kaeser"

FILES_INDEX_PATH = os.path.join(BASE_DIR, "files.json")
with open(FILES_INDEX_PATH, "r", encoding="utf-8") as f:
    files_data = json.load(f)

files_index = {file["file_uuid"]: file for file in files_data.get("files", [])}

def extract_descriptions(desc_list, attachments):
    extracted = []

    for item in desc_list:
        if not isinstance(item, dict):
            continue

        image = item.get("image")
        if image:
            attachments.append(image)

        name = item.get("name", "")
        desc = item.get("description", "")

        if isinstance(desc, str):
            desc = desc.strip()
            if name and name.strip().lower() != "none":
                extracted.append(f"{name.strip()}:\n{desc}")
            else:
                extracted.append(desc)

        elif isinstance(desc, list) and all(isinstance(d, dict) for d in desc):
            for block in desc:
                lines = []
                for k, v in block.items():
                    if k.lower() == "image":
                        attachments.append(v)
                        continue
                    lines.append(f"{k}: {v}")
                block_text = "\n".join(lines)
                if block_text.strip():
                    extracted.append(block_text)

        elif isinstance(desc, list):
            nested = extract_descriptions(desc, attachments)
            nested_text = "\n\n".join(nested).strip()
            if name and name.strip().lower() != "none":
                extracted.append(f"{name.strip()}:\n{nested_text}")
            else:
                extracted.append(nested_text)

    return extracted

for root, _, files in os.walk(BASE_DIR):
    for file in files:
        if file.lower().endswith(".json") and file != "files.json":
            file_path = os.path.join(root, file)

            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                attachments = []
                available_models = data.pop("available_models", None)
                # Process available_models first and remove key
                if available_models and isinstance(available_models, list) and len(available_models) > 0:
                    models_texts = []
                    for model_info in available_models:
                        lines = []
                        for key, value in model_info.items():
                            lines.append(f"{key}: {value}")
                        models_texts.append("\n".join(lines))
                    available_models_text = "\n\n".join(models_texts).strip()

                    if isinstance(data.get("description"), str) and data["description"].strip():
                        data["description"] += "\n\nAvailable Models:\n\n" + available_models_text
                    else:
                        data["description"] = "Available Models:\n\n" + available_models_text

                # Then process product_details and remove key
                product_details = data.pop("product_details", None)
                if product_details and isinstance(product_details, list) and len(product_details) > 0:
                    combined_descriptions = []

                    for product in product_details:
                        outer_name = product.get("name", "")
                        desc_items = product.get("description", [])
                        descriptions = extract_descriptions(desc_items, attachments)
                        joined_desc = "\n\n".join(descriptions).strip()

                        if outer_name and outer_name.strip().lower() != "none":
                            combined_text = f"{outer_name.strip()}:\n{joined_desc}" if joined_desc else outer_name.strip()
                        else:
                            combined_text = joined_desc

                        if combined_text:
                            combined_descriptions.append(combined_text)

                    combined_text_all = "\n\n".join(combined_descriptions).strip()

                    if combined_text_all:
                        if isinstance(data.get("description"), str) and data["description"].strip():
                            data["description"] += "\n\nProduct details:\n\n" + combined_text_all
                        else:
                            data["description"] = "Product details:\n\n" + combined_text_all

                # Build attachments list with metadata
                detailed_attachments = []
                for att_path in attachments:
                    file_uuid = att_path.replace("\\", "/").split("/")[-1]
                    file_meta = files_index.get(file_uuid)

                    metadata = OrderedDict([
                        ("collected_at", datetime.datetime.now().isoformat()),
                        ("data_source_url", file_meta.get("original_url", "") if file_meta else "")
                    ])

                    attachment = {
                        'id': file_meta.get("file_uuid", "") if file_meta else '',
                        'name': file_meta.get("file_name", "") if file_meta else '',
                        'description': None,
                        'file_path': att_path,
                        'file_type': 'image',
                        'file_size_bytes': file_meta.get("file_size_bytes", "") if file_meta else '',
                        'creation_date': file_meta.get("extraction_time", "") if file_meta else '',
                        'meta_data': metadata
                    }

                    detailed_attachments.append(attachment)

                data["attachments"] = detailed_attachments

                # product_details = data.pop("product_details", None)

                # Save back to file
                with open(file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)

                print(f"✅ Processed and updated: {file_path}")

            except Exception as e:
                print(f"❌ Error processing {file_path}: {e}")

