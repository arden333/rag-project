import os
import json

INPUT_FILE = "cache/openalex_raw.jsonl"
OUTPUT_FILE = "cache/openalex_cleaned.jsonl"


# ----------------------------
# Reconstruct abstract
# ----------------------------
def reconstruct_abstract(inv_index):
    if not inv_index:
        return None

    pos_map = {}

    for word, positions in inv_index.items():
        for pos in positions:
            pos_map[pos] = word

    words = [pos_map[i] for i in sorted(pos_map.keys())]

    text = " ".join(words)

    text = text.replace(" .", ".")
    text = text.replace(" ,", ",")
    text = text.replace(" ;", ";")
    text = text.replace(" :", ":")

    return text.strip()


# ----------------------------
# Extract ALL PDF URLs
# ----------------------------
def extract_all_pdf_urls(work):

    urls = set()

    # 1. content_urls
    content = work.get("content_urls") or {}
    if content.get("pdf"):
        urls.add(content.get("pdf"))

    # 2. best_oa_location
    best = work.get("best_oa_location") or {}
    if best.get("pdf_url"):
        urls.add(best.get("pdf_url"))

    # 3. primary_location
    primary = work.get("primary_location") or {}
    if primary.get("pdf_url"):
        urls.add(primary.get("pdf_url"))

    # 4. locations fallback
    for loc in work.get("locations", []):
        if loc.get("pdf_url"):
            urls.add(loc.get("pdf_url"))

    return list(urls)


# ----------------------------
# Select best PDF URL
# ----------------------------
def select_best_pdf(urls):

    if not urls:
        return None

    # 1. arXiv 
    for u in urls:
        if "arxiv.org" in u:
            return u

    # 2. direct PDF
    for u in urls:
        if u.endswith(".pdf"):
            return u

    # 3. fallback
    return urls[0]


# ----------------------------
# Extract XML URL
# ----------------------------
def extract_xml_url(work):
    content = work.get("content_urls") or {}
    return content.get("grobid_xml")


# ----------------------------
# Clean one work
# ----------------------------
def clean_work(work):

    pdf_candidates = extract_all_pdf_urls(work)
    xml_url = extract_xml_url(work)


    abstract = reconstruct_abstract(
        work.get("abstract_inverted_index")
    )

    if not pdf_candidates and not xml_url:
        return None

    primary_pdf = select_best_pdf(pdf_candidates)

    return {
        "paper_id": work.get("id"),
        "title": work.get("title"),
        "doi": work.get("doi"),
        "year": work.get("publication_year"),

        "authors": [
            a.get("author", {}).get("display_name")
            for a in work.get("authorships", [])
        ],

        "abstract": abstract,

        "pdf_url": primary_pdf,
        "pdf_candidates": pdf_candidates,
        "grobid_xml_url": xml_url,

        "citations": work.get("cited_by_count"),

        "field": (
            work.get("primary_topic", {})
            .get("field", {})
            .get("display_name")
        ),

        "subfield": (
            work.get("primary_topic", {})
            .get("subfield", {})
            .get("display_name")
        ),

        "domain": (
            work.get("primary_topic", {})
            .get("domain", {})
            .get("display_name")
        )
    }


# ----------------------------
# Main cleaning loop
# ----------------------------
def run_cleaning():

    print("=== CLEANING START ===")

    os.makedirs("cache", exist_ok=True)

    total = 0
    kept = 0
    skipped = 0

    with open(INPUT_FILE, "r", encoding="utf-8") as fin, \
         open(OUTPUT_FILE, "w", encoding="utf-8") as fout:

        for line in fin:
            total += 1

            try:
                work = json.loads(line)
            except:
                skipped += 1
                continue

            cleaned = clean_work(work)

            if not cleaned:
                skipped += 1
                continue

            fout.write(json.dumps(cleaned, ensure_ascii=False) + "\n")

            kept += 1

            if kept % 100 == 0:
                print(f"[PROGRESS] cleaned: {kept}")

    print("\n=== CLEANING DONE ===")
    print(f"Total raw: {total}")
    print(f"Kept (usable): {kept}")
    print(f"Skipped: {skipped}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    run_cleaning()