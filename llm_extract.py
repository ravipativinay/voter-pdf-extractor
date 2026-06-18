from google import genai
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import os
import json
import time
import pandas as pd
import fitz

load_dotenv()

# ---------------- BASE DIR ---------------- #
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ---------------- CLIENT ---------------- #
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

# ---------------- PROMPT ---------------- #
PROMPT = """
Extract ALL voter records from the provided PDF.
Extract ALL voter records from the provided PDF.
This PDF contains voter information.
These are multiple pages in the voter list. Each page has voter information.. Maximum number of voter per page is 30
I want to extract the voter information from here and planning to use for analysis
So, Extract all information from this page. I want you to create json having the Name, Father Name or Husband Name, Age, Gender, House Number, Voter ID, S.No
So, For your kind information voter ID may be starts with the Y or G .. Remember that you should give me entire voters information for all the pages from the pdf....
So, for your information 1st and 2nd page may conatins the overall details and google map view
Extract all voter records.

Return ONLY valid JSON ARRAY:
[
  {
    "S.No": "",
    "Name": "",
    "Father Name or Husband Name": "",
    "Age": "",
    "Gender": "",
    "House Number": "",
    "Voter ID": ""
  }
]

No markdown, no explanations.
"""


# ---------------- HELPERS ---------------- #
def timestamp():
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}")


def make_dirs(base_name):
    paths = {
        "split": os.path.join(BASE_DIR, "intermediate_pdf", base_name),
        "json": os.path.join(BASE_DIR, "intermediate_json", base_name),
        "final_json": os.path.join(BASE_DIR, "final_json"),
        "excel": os.path.join(BASE_DIR, "output_excel")
    }

    for p in paths.values():
        os.makedirs(p, exist_ok=True)

    return paths


# ---------------- SAFE JSON ---------------- #
def safe_json(text):
    try:
        text = text.replace("```json", "").replace("```", "").strip()
        data = json.loads(text)

        if isinstance(data, list):
            return data

        if isinstance(data, dict):
            for key in ["voters", "data", "records", "output"]:
                if key in data and isinstance(data[key], list):
                    return data[key]

            for v in data.values():
                if isinstance(v, list):
                    return v

        raise Exception("Unknown JSON structure")

    except Exception as e:
        raise Exception(f"JSON parse error: {e}")


# ---------------- LLM PROCESS ---------------- #
def process_chunk(pdf_path, json_folder):

    try:
        log(f"Uploading: {pdf_path}")
        uploaded = client.files.upload(file=pdf_path)

    except Exception as e:
        log(f"Upload failed: {pdf_path} -> {e}")
        return []

    for attempt in range(4):

        try:
            log(f"Processing {pdf_path} attempt {attempt+1}")

            response = client.models.generate_content(
                model="gemini-3.1-flash-lite",
                contents=[uploaded, PROMPT]
            )

            if not response or not response.text:
                raise Exception("Empty response")

            data = safe_json(response.text)

            if not data:
                raise Exception("Empty extraction")

            # Save intermediate JSON
            try:
                chunk_name = os.path.basename(pdf_path).replace(".pdf", ".json")
                json_path = os.path.join(json_folder, chunk_name)

                with open(json_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=4)

            except Exception as e:
                log(f"JSON save failed: {e}")

            return data

        except Exception as e:
            log(f"FAILED {pdf_path}: {e}")

            if attempt < 3:
                wait = min(60, 2 ** attempt)
                log(f"Retrying after {wait}s...")
                time.sleep(wait)
            else:
                return []


# ---------------- PIPELINE ---------------- #
def run_pipeline(input_pdf):

    if not os.path.exists(input_pdf):
        raise Exception("Input PDF not found")

    base_name = os.path.splitext(os.path.basename(input_pdf))[0]
    paths = make_dirs(base_name)

    log(f"PIPELINE STARTED: {base_name}")

    # ---------------- SPLIT PDF ---------------- #
    doc = fitz.open(input_pdf)
    chunk_size = 6
    chunk_paths = []

    for i in range(0, len(doc), chunk_size):

        new_doc = fitz.open()
        end = min(i + chunk_size, len(doc))

        for j in range(i, end):
            new_doc.insert_pdf(doc, from_page=j, to_page=j)

        chunk_file = f"chunk_{i//chunk_size + 1}.pdf"
        path = os.path.join(paths["split"], chunk_file)

        new_doc.save(path)
        chunk_paths.append(path)

    log(f"Chunks created: {len(chunk_paths)}")

    # ---------------- LLM PARALLEL ---------------- #
    all_records = []

    with ThreadPoolExecutor(max_workers=3) as executor:

        futures = {
            executor.submit(process_chunk, p, paths["json"]): p
            for p in chunk_paths
        }

        for future in as_completed(futures):

            pdf = futures[future]

            try:
                records = future.result()

                if records and isinstance(records, list):
                    all_records.extend(records)

                log(f"Completed: {pdf} -> {len(records)} records")

            except Exception as e:
                log(f"Thread error {pdf}: {e}")

    # ---------------- FINAL OUTPUT ---------------- #
    ts = timestamp()

    clean_records = [
        r for r in all_records
        if isinstance(r, dict) and r
    ]
    # ---------------- ADD THIS SORT ---------------- #
    clean_records = sorted(
        clean_records,
        key=lambda x: int(x.get("S.No", 0)) if str(x.get("S.No", "")).isdigit() else float("inf")
    )
    final_json_path = os.path.join(
        paths["final_json"],
        f"{base_name}_{ts}.json"
    )

    with open(final_json_path, "w", encoding="utf-8") as f:
        json.dump(clean_records, f, indent=4)

    excel_path = os.path.join(
        paths["excel"],
        f"{base_name}_{ts}.xlsx"
    )

    pd.DataFrame(clean_records).to_excel(excel_path, index=False)

    log(f"FINAL JSON: {final_json_path}")
    log(f"EXCEL: {excel_path}")
    log(f"TOTAL RECORDS: {len(clean_records)}")

    return {
        "records": clean_records,
        "excel_path": excel_path,
        "json_path": final_json_path
    }


# ---------------- ENTRY ---------------- #
if __name__ == "__main__":

    import sys

    if len(sys.argv) < 2:
        print("Usage: python backend_pipeline.py <pdf_path>")
        exit(1)

    input_file = sys.argv[1]

    if not os.path.exists(input_file):
        raise Exception("Input PDF not found")

    run_pipeline(input_file)


