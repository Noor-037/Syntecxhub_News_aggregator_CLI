import os
import json
import sqlite3
import argparse
from datetime import datetime
from typing import List, Dict

import sys

DB_FILE = "news.db"
JSON_FILE = "news.json"


def fetch_newsapi(api_key: str, query: str = "news", sources: str = None, from_date: str = None) -> List[Dict]:
    try:
        import requests
    except ImportError:
        raise SystemExit("Missing dependency 'requests'. Install with: pip install requests")

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": query,
        "apiKey": api_key,
        "pageSize": 100,
        "language": "en",
        "sortBy": "publishedAt",
    }
    if sources:
        params["sources"] = sources
    if from_date:
        params["from"] = from_date

    r = requests.get(url, params=params, timeout=20)
    r.raise_for_status()
    data = r.json()

    articles = []
    for a in data.get("articles", []):
        articles.append({
            "source": a["source"]["name"] if a.get("source") else "",
            "author": a.get("author", ""),
            "title": a.get("title", ""),
            "description": a.get("description", ""),
            "url": a.get("url", ""),
            "published_at": a.get("publishedAt", ""),
        })
    return articles


def deduplicate(items: List[Dict]) -> List[Dict]:
    seen = set()
    result = []
    for item in items:
        key = (item.get("title", "").strip().lower(), item.get("url", "").strip().lower())
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def filter_items(items: List[Dict], keyword: str = None, source: str = None, date: str = None) -> List[Dict]:
    out = items
    if keyword:
        k = keyword.lower()
        out = [x for x in out if k in x.get("title", "").lower() or k in x.get("description", "").lower()]
    if source:
        s = source.lower()
        out = [x for x in out if s in x.get("source", "").lower()]
    if date:
        out = [x for x in out if x.get("published_at", "").startswith(date)]
    return out


def save_json(items: List[Dict], path: str = JSON_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)


def save_sqlite(items: List[Dict], db_file: str = DB_FILE):
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS articles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT,
            author TEXT,
            title TEXT UNIQUE,
            description TEXT,
            url TEXT UNIQUE,
            published_at TEXT
        )
    """)
    for x in items:
        cur.execute("""
            INSERT OR IGNORE INTO articles (source, author, title, description, url, published_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (x["source"], x["author"], x["title"], x["description"], x["url"], x["published_at"]))
    conn.commit()
    conn.close()


def export_csv(items: List[Dict], path: str = "news.csv"):
    try:
        import pandas as pd
    except ImportError:
        raise SystemExit("Missing dependency 'pandas'. Install with: pip install pandas")
    pd.DataFrame(items).to_csv(path, index=False)

def export_excel(items: List[Dict], path: str = "news.xlsx"):
    try:
        import pandas as pd
    except ImportError:
        raise SystemExit("Missing dependency 'pandas'. Install with: pip install pandas")

    try:
        pd.DataFrame(items).to_excel(path, index=False)
    except ImportError:
        raise SystemExit("Missing dependency 'openpyxl'. Install with: pip install openpyxl")

def main():
    parser = argparse.ArgumentParser(description="News Aggregator CLI")
    parser.add_argument("--query", default="news", help="Search keyword")
    parser.add_argument("--source", default=None, help="Filter by source")
    parser.add_argument("--date", default=None, help="Filter by date YYYY-MM-DD")
    parser.add_argument("--from-date", default=None, help="Fetch articles from date YYYY-MM-DD")
    parser.add_argument("--api-key", default=None, help="NewsAPI API key")
    parser.add_argument("--export-csv", action="store_true", help="Export results to CSV")
    parser.add_argument("--export-excel", action="store_true", help="Export results to Excel")
    parser.add_argument("--json-out", default=JSON_FILE, help="JSON output file")
    parser.add_argument("--sqlite-out", default=DB_FILE, help="SQLite DB file")
    args = parser.parse_args()

    if not args.api_key:
        args.api_key = input("Enter your NewsAPI Key: ").strip()

    if not args.api_key:
        print("API Key is required!")
        exit()


    items = fetch_newsapi(
    args.api_key,
    query=args.query,
    sources=args.source,
    from_date=args.from_date
)
    items = deduplicate(items)
    items = filter_items(items, keyword=args.query, source=args.source, date=args.date)

    save_json(items, args.json_out)
    save_sqlite(items, args.sqlite_out)

    if args.export_csv:
        export_csv(items)
    
    if args.export_excel:
        export_excel(items)

    for i, item in enumerate(items[:20], 1):
        print(f"{i}. {item['title']} ({item['source']})")
        print(f"   {item['published_at']}")
        print(f"   {item['url']}")


if __name__ == "__main__":
    main()