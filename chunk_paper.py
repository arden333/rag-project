import os
import json
import uuid
import nltk

nltk.download('punkt_tab', quiet=True)
from nltk.tokenize import sent_tokenize


INPUT_FILE = "output/final_parsed.jsonl"
OUTPUT_FILE = "output/chunked_results.jsonl"


# ----------------------------
# 1. Section Type Tagging
# ----------------------------
def classify_section(section_title):

    if not section_title:
        return "other"

    title = section_title.lower()

    if "abstract" in title:
        return "abstract"
    elif "introduction" in title:
        return "introduction"
    elif "method" in title or "approach" in title:
        return "method"
    elif "experiment" in title or "result" in title:
        return "result"
    elif "discussion" in title:
        return "discussion"
    elif "limitation" in title or "future work" in title:
        return "limitation"
    elif "conclusion" in title or "summary" in title:
        return "conclusion"
    elif "related" in title or "background" in title:
        return "related_work"
    else:
        return "other"


# ----------------------------
# 2. Split text into chunks
# ----------------------------
def split_into_chunks(text, chunk_size=300, overlap=80):

    sentences = sent_tokenize(text)
    chunks = []
    current_words = []

    for sent in sentences:
        sent_words = sent.split()

        if len(current_words) + len(sent_words) > chunk_size:
            if current_words:
                chunks.append(" ".join(current_words))

            overlap_words = current_words[-overlap:]
            current_words = overlap_words + sent_words

            while len(current_words) > chunk_size:
                chunks.append(" ".join(current_words[:chunk_size]))
                current_words = current_words[chunk_size - overlap:]
        else:
            current_words.extend(sent_words)

    if current_words:
        chunks.append(" ".join(current_words))

    return chunks


# ----------------------------
# 3. Create chunk objects
# ----------------------------
def create_chunks_from_sections(sections, metadata):

    all_chunks = []
    paper_title = metadata.get("title", "")

    global_position = 0  

    for sec_idx, section in enumerate(sections):

        section_title = section.get("section_title")
        text = section.get("text")

        if not text:
            continue

        section_type = classify_section(section_title)

        # except for abstract
        if section_type == "abstract":
            chunk_texts = [text]
        else:
            chunk_texts = split_into_chunks(text)

        for idx, chunk_text in enumerate(chunk_texts):

            # add context prefix
            prefix = f"{paper_title}\n{section_title}"
            chunk_text = f"{prefix}\n{chunk_text}"

            if len(chunk_text.split()) < 30:
                continue

            chunk = {
                # -------- core --------
                "chunk_id": str(uuid.uuid4()),
                "paper_id": metadata.get("paper_id"),
                "text": chunk_text,

                # -------- structure --------
                "section_title": section_title,
                "section_type": section_type,
                "section_index": sec_idx,
                "chunk_index": idx,
                "position": global_position, 

                "is_abstract": section_type == "abstract",

                # -------- metadata --------
                "title": metadata.get("title"),
                "year": metadata.get("year"),
                "authors": metadata.get("authors"),
                "domain": metadata.get("domain"),
                "field": metadata.get("field"),
                "subfield": metadata.get("subfield"),
                "citations": metadata.get("citations"),
                "doi": metadata.get("doi")
            }

            all_chunks.append(chunk)
            global_position += 1  

    return all_chunks


# ----------------------------
# 4. Process one document
# ----------------------------
def process_document(doc):

    metadata = doc.get("metadata", {})
    sections = doc.get("sections", [])

    chunks = create_chunks_from_sections(sections, metadata)

    return chunks


# ----------------------------
# 5. Main chunking loop
# ----------------------------
def run_chunking():

    print("=== CHUNKING START ===")

    os.makedirs("output", exist_ok=True)

    total_docs = 0
    total_chunks = 0

    with open(INPUT_FILE, "r", encoding="utf-8") as fin, \
         open(OUTPUT_FILE, "w", encoding="utf-8") as fout:

        for line in fin:
            total_docs += 1

            try:
                doc = json.loads(line)
            except:
                continue

            chunks = process_document(doc)

            for chunk in chunks:
                fout.write(json.dumps(chunk, ensure_ascii=False) + "\n")

            total_chunks += len(chunks)

            if total_docs % 100 == 0:
                print(f"[PROGRESS] docs: {total_docs}, chunks: {total_chunks}")

    print("\n=== DONE ===")
    print(f"Total docs: {total_docs}")
    print(f"Total chunks: {total_chunks}")
    print(f"Saved to: {OUTPUT_FILE}")



if __name__ == "__main__":
    run_chunking()