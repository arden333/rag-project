import os
import json
import queue
import threading
import requests
import xml.etree.ElementTree as ET
import re
import time

INPUT_FILE = "cache/openalex_cleaned.jsonl"
OUTPUT_FILE = "output/parsed_results.jsonl"
FAILED_FILE = "output/failed_ids.jsonl"

GROBID_URL = "http://localhost:8070/api/processFulltextDocument"
NUM_WORKERS = 2


# ----------------------------
# Resume helpers
# ----------------------------
def load_processed_ids():
    processed = set()

    if not os.path.exists(OUTPUT_FILE):
        return processed

    with open(OUTPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                pid = obj.get("metadata", {}).get("paper_id")
                if pid:
                    processed.add(pid)
            except:
                continue

    return processed


def load_failed_ids():
    failed = set()

    if not os.path.exists(FAILED_FILE):
        return failed

    with open(FAILED_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                pid = obj.get("paper_id")
                if pid:
                    failed.add(pid)
            except:
                continue

    return failed


# ----------------------------
# Thread-safe write
# ----------------------------
write_lock = threading.Lock()


def safe_write(obj):
    with write_lock:
        with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def log_failed(paper_id):
    with write_lock:
        with open(FAILED_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps({"paper_id": paper_id}) + "\n")


# ----------------------------
# TEI parsing
# ----------------------------
def parse_tei_xml(xml_string):

    try:
        root = ET.fromstring(xml_string)
    except:
        return []

    ns = {"tei": "http://www.tei-c.org/ns/1.0"}

    def clean_text(t):
        return " ".join(t.split())

    def clean_title(t):
        if not t:
            return None

        t = clean_text(t)

        t = t.lower()

        # remove roman numerals(I. II. III.)
        t = re.sub(r"^[ivx]+\.\s*", "", t)

        # remove numbered prefixes(1. 1.1. 1.1.1.)
        t = re.sub(r"^\d+(\.\d+)*\.?\s*", "", t)

        return t.strip()

    def parse_n(n):
        if not n:
            return None
        return [int(p) for p in n.strip(".").split(".") if p.isdigit()]

    def extract_paragraphs(div):
        texts = []
        for p in div.findall("./tei:p", ns):
            text = clean_text("".join(p.itertext()))
            if len(text.split()) > 5:
                texts.append(text)
        return texts

    sections = []

    for div in root.findall(".//tei:div", ns):
        head = div.find("tei:head", ns)
        if head is None:
            continue

        title = clean_title("".join(head.itertext()))
        if not title:
            continue

        sections.append({
            "title": title,
            "n": parse_n(head.attrib.get("n")),
            "paras": extract_paragraphs(div)
        })

    structured = []
    stack = []

    for sec in sections:

        if sec["n"]:
            while stack and len(stack[-1]["n"]) >= len(sec["n"]):
                stack.pop()

            if stack:
                full = stack[-1]["full"] + " > " + sec["title"]
            else:
                full = sec["title"]

            sec["full"] = full
            stack.append(sec)

        else:
            full = stack[-1]["full"] if stack else sec["title"]

        text = " ".join(sec["paras"])
        text = re.sub(r"\[[0-9,\s]+\]", "", text)
        if len(text.split()) < 5:
            continue

        structured.append({
            "section_title": full,
            "text": text
        })

    return structured


# ----------------------------
# IO helpers
# ----------------------------
def download_pdf(url):
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/pdf,application/xhtml+xml,text/html;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://scholar.google.com/",
        "Connection": "keep-alive"
    }

    try:
        res = requests.get(url, headers=headers, timeout=30, allow_redirects=True)

        if res.status_code != 200:
            return None

        content_type = res.headers.get("Content-Type", "").lower()
        if "pdf" not in content_type:
            return None

        content = res.content

        if not content.startswith(b"%PDF"):
            return None

        return content

    except:
        return None


def run_grobid(pdf_bytes):
    try:
        time.sleep(0.3)  

        files = {"input": ("paper.pdf", pdf_bytes, "application/pdf")}
        r = requests.post(GROBID_URL, files=files, timeout=90)

        return r.text if r.status_code == 200 else None
    except:
        return None


def parse_with_xml(xml_url):
    if not xml_url:
        return None
    try:
        r = requests.get(xml_url, timeout=20)
        r.raise_for_status()
        return parse_tei_xml(r.text)
    except:
        return None


def parse_with_pdf(pdf_url):
    pdf = download_pdf(pdf_url)
    if not pdf:
        return None
    xml = run_grobid(pdf)
    if not xml:
        return None
    return parse_tei_xml(xml)


def parse_with_candidates(candidates):
    for url in candidates:
        res = parse_with_pdf(url)
        if res:
            return res
    return None


# ----------------------------
# Worker
# ----------------------------
def worker(q, stats):

    while True:
        try:
            paper = q.get(timeout=3)
        except queue.Empty:
            return

        pid = paper.get("paper_id")

        xml = paper.get("grobid_xml_url")
        pdf = paper.get("pdf_url")
        candidates = paper.get("pdf_candidates", [])

        sections = parse_with_xml(xml)

        if not sections:
            sections = parse_with_pdf(pdf)

        if not sections:
            sections = parse_with_candidates(candidates)

        if sections:
            safe_write({
                "metadata": paper,
                "sections": sections
            })

            with stats["lock"]:
                stats["success"] += 1
        else:
            log_failed(pid)
            with stats["lock"]:
                stats["failed"] += 1

        with stats["lock"]:
            stats["processed"] += 1
            if stats["processed"] % 50 == 0:
                print(f"[PROGRESS] {stats['processed']}")

        q.task_done()


# ----------------------------
# Main
# ----------------------------
def run():

    print("=== PARSING START ===")

    os.makedirs("output", exist_ok=True)

    processed_ids = load_processed_ids()
    failed_ids = load_failed_ids()

    print(f"[RESUME] already done: {len(processed_ids)}")
    print(f"[RETRY] failed before: {len(failed_ids)}")

    q = queue.Queue()

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                paper = json.loads(line)
                pid = paper.get("paper_id")

                if pid in processed_ids:
                    continue

                if pid in failed_ids:
                    continue

                q.put(paper)

            except:
                continue

    print(f"[QUEUE] {q.qsize()} tasks")

    stats = {
        "processed": 0,
        "success": 0,
        "failed": 0,
        "lock": threading.Lock()
    }

    threads = []
    for _ in range(NUM_WORKERS):
        t = threading.Thread(target=worker, args=(q, stats))
        t.start()
        threads.append(t)

    for t in threads:
        t.join()

    print("\n=== DONE ===")
    print(stats)


if __name__ == "__main__":
    run()