# ScholarGraph (Part A) — Parsing & Chunking

This module processes academic papers from OpenAlex into RAG-ready chunks for downstream retrieval.

It converts:
- Raw OpenAlex API responses  
→ Structured metadata + abstract  
→ Parsed full-text sections (via GROBID)  
→ Final chunked documents ready for vector DB ingestion  


# Pipeline Overview

1. fetch_openalex.py  
2. clean_openalex.py  
3. parse_papers.py  
4. postprocess_parse.py  
5. chunk_papers.py  
6. [TODO] ingest_chunks.py 


# File Descriptions

## 1. fetch_openalex.py
- Calls OpenAlex API
- Collects raw paper data:
    - Institution: UZH, ETH
    - Year: 1980 - 2025
    - Worktype: article
    - Language: English
    - Open access: True
    - Field: computer science`

- Output: cache/openalex_raw.jsonl

## 2. clean_openalex.py
- Extracts usable metadata
- Recovers abstract from abstract_inverted_index
- Collects all PDF candidate URLs
- Output: cache/openalex_cleaned.jsonl

## 3. parse_papers.py
- Downloads PDFs
- Sends to GROBID
- Converts PDF into structured sections
- Output: output/parsed_results.jsonl

## 4. postprocess_parse.py
- Adds abstract into:
  - metadata
  - sections (as first section)
- Fixes section hierarchy (section_index)
- Output: output/final_parsed.jsonl

## 5. chunk_papers.py
- Splits sections into chunks
- Adds structural and metadata context
- Produces final RAG-ready dataset
- Output: output/chunked_results.jsonl

# Final Output Schema (Chunk Format)

Each line in chunked_results.jsonl represents one chunk.

## Example

```{
  "chunk_id": "d2627300-b1bd-4114-b638-cfada6c8bddc",
  "paper_id": "https://openalex.org/W3175515048",
  "text": "...",

  "section_title": "abstract",
  "section_type": "abstract",
  "section_index": 0,
  "chunk_index": 0,
  "position": 0,
  "is_abstract": true,

  "title": "PVT v2: Improved baselines with pyramid vision transformer",
  "year": 2022,
  "authors": [...],
  "domain": "Physical Sciences",
  "field": "Computer Science",
  "subfield": "Computer Vision and Pattern Recognition",
  "citations": 2060,
  "doi": "https://doi.org/..."
}
```


## Field Definitions
[Chunk information]
- chunk_id: unique chunk ID (UUID)
- paper_id: OpenAlex paper ID
- text: chunk text (title + section + content)

- section_title: section name (e.g., “methodology > attention”)
- section_type: normalized section type (abstract, method, result, etc.)
- section_index: section order in document (0-based)
- chunk_index: chunk order within section (0-based)
- position: global chunk order in document (0-based)
- is_abstract: whether chunk is from abstract

[Metadata]
- title: paper title
- year: publication year
- authors: list of authors
- domain: high-level domain
- field: research field
- subfield: specific subfield
- citations: citation count
- doi: paper DOI (optional paper identifier)

# Status
Total papers processed: 4,834  
Parsing success: 2,612  
Chunking completed  
