import os
import json
import time
import requests

CACHE_DIR = "cache"
RAW_FILE = os.path.join(CACHE_DIR, "openalex_raw.jsonl")
CURSOR_FILE = os.path.join(CACHE_DIR, "cursor.txt")

BASE_URL = "https://api.openalex.org/works"


# ----------------------------
# Build filter
# ----------------------------

year_ranges = [
    (2020, 2025),
    (2015, 2019),
    (2010, 2014),
    (2005, 2009),
    (2000, 2004),
    (1995, 1999),
    (1990, 1994),
    (1985, 1989),
    (1980, 1984),
]

def build_filter(institution_ids, start_year, end_year, work_type='article'):
    institution_filter = "|".join(institution_ids)

    filters = [
        f"institutions.id:{institution_filter}",
        f"publication_year:{start_year}-{end_year}",
        f"type:{work_type}",
        "language:en",
        "open_access.is_oa:true",
        "primary_topic.field.id:17", # Computer Science
    ]

    return ",".join(filters)

INSTITUTION_IDS = ["I202697423", "I35440088"]
filter_str = build_filter(
    institution_ids=INSTITUTION_IDS,
    start_year=2020,
    end_year=2025
)

# ----------------------------
# Load cursor
# ----------------------------
def load_cursor():
    if not os.path.exists(CURSOR_FILE):
        return "*"

    with open(CURSOR_FILE, "r") as f:
        return f.read().strip()


# ----------------------------
# Save cursor
# ----------------------------
def save_cursor(cursor):
    with open(CURSOR_FILE, "w") as f:
        f.write(cursor)


# ----------------------------
# Load seen IDs
# ----------------------------
def load_seen_ids():
    seen = set()

    if not os.path.exists(RAW_FILE):
        return seen

    with open(RAW_FILE, "r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
                pid = obj.get("id")
                if pid:
                    seen.add(pid)
            except:
                continue

    return seen


# ----------------------------
# Fetch loop
# ----------------------------
def run_api(max_pages=10, per_page=50):

    print("=== OPENALEX FETCH START ===")

    os.makedirs(CACHE_DIR, exist_ok=True)

    cursor = load_cursor()
    seen_ids = load_seen_ids()

    print(f"[CURSOR] {cursor}")
    print(f"[RESUME] Already stored: {len(seen_ids)}")

    new_count = 0

    with open(RAW_FILE, "a", encoding="utf-8") as f:

        for page in range(max_pages):

            print(f"\n[PAGE {page+1}] Fetching...")

            params = {
                "filter": filter_str,
                "per-page": per_page,
                "cursor": cursor
            }

            try:
                res = requests.get(BASE_URL, params=params)
                res.raise_for_status()
                data = res.json()
            except Exception as e:
                print(f"[ERROR] API request failed: {e}")
                break

            works = data.get("results", [])
            print(f"[INFO] Retrieved {len(works)} works")

            if not works:
                print("[STOP] No more results")
                break

            for work in works:
                pid = work.get("id")

                if not pid or pid in seen_ids:
                    continue

                f.write(json.dumps(work, ensure_ascii=False) + "\n")
                seen_ids.add(pid)
                new_count += 1

            # update cursor
            cursor = data.get("meta", {}).get("next_cursor")
            if not cursor:
                print("[STOP] No next cursor")
                break

            save_cursor(cursor)

            print(f"[PROGRESS] Total new saved: {new_count}")

            time.sleep(1)

    print(f"\n[DONE] Total new papers: {new_count}")
    return new_count


if __name__ == "__main__":

    for start, end in year_ranges:

        print(f"\n=== {start}-{end} ===")

        # cursor reset
        if os.path.exists(CURSOR_FILE):
            os.remove(CURSOR_FILE)

        filter_str = build_filter(
            institution_ids=INSTITUTION_IDS,
            start_year=start,
            end_year=end
        )

        while True:

            try:
                new_count = run_api(max_pages=5, per_page=50)

                if new_count == 0:
                    print(f"[DONE RANGE] {start}-{end}")
                    break

                print("[WAIT] 60 sec...")
                time.sleep(60)

            except KeyboardInterrupt:
                print("Stopped by user")
                break

            except Exception as e:
                print(f"[ERROR] {e}")
                print("[RECOVERY] Sleep 5 min...")
                time.sleep(300)