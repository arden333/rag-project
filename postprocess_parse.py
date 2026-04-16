import json

CLEANED_FILE = "cache/openalex_cleaned.jsonl"
PARSED_FILE = "output/parsed_results.jsonl"
OUTPUT_FILE = "output/final_parsed.jsonl"


# ----------------------------
# 1. Load abstract map
# ----------------------------
def load_abstracts():
    abstracts = {}

    with open(CLEANED_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                pid = obj.get("paper_id")
                abstract = obj.get("abstract")

                if pid and abstract:
                    abstracts[pid] = abstract
            except:
                continue

    print(f"[INFO] Loaded abstracts: {len(abstracts)}")
    return abstracts


# ----------------------------
# 2. Fix section index
# ----------------------------
def fix_section_index(doc):

    sections = doc.get("sections", [])

    top_map = {}
    current_idx = -1

    for sec in sections:
        title = sec.get("section_title", "")
        top = title.split(">")[0].strip()

        if top not in top_map:
            current_idx += 1
            top_map[top] = current_idx

        sec["section_index"] = top_map[top]

    return doc


# ----------------------------
# 3. Merge abstract into parsed doc
# ----------------------------
def merge_abstract(doc, abstracts, stats):

    pid = doc.get("metadata", {}).get("paper_id")
    abstract = abstracts.get(pid)

    if not abstract:
        return doc

    # ----------------------------
    # add metadata
    # ----------------------------
    if "abstract" not in doc["metadata"]:
        doc["metadata"]["abstract"] = abstract
        stats["meta"] += 1

    # ----------------------------
    # add section
    # ----------------------------
    sections = doc.get("sections", [])

    has_abstract = (
        len(sections) > 0 and
        sections[0].get("section_title") == "abstract"
    )

    if not has_abstract:
        sections.insert(0, {
            "section_title": "abstract",
            "text": abstract
        })
        stats["section"] += 1

    return doc


# ----------------------------
# 4. Main
# ----------------------------
def run():

    print("=== POSTPROCESSING START ===")

    abstracts = load_abstracts()

    stats = {
        "total": 0,
        "meta": 0,
        "section": 0
    }

    with open(PARSED_FILE, "r", encoding="utf-8") as fin, \
         open(OUTPUT_FILE, "w", encoding="utf-8") as fout:

        for line in fin:
            stats["total"] += 1

            try:
                doc = json.loads(line)
                doc = merge_abstract(doc, abstracts, stats)
                doc = fix_section_index(doc)

                fout.write(json.dumps(doc, ensure_ascii=False) + "\n")

            except:
                continue

    print("\n=== DONE ===")
    print(f"Total docs: {stats['total']}")
    print(f"Abstract added (metadata): {stats['meta']}")
    print(f"Abstract added (section): {stats['section']}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    run()