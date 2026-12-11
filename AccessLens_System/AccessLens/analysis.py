"""AccessLens: reproducible review and accessibility analytics."""
import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
from textblob import TextBlob

KEYWORDS = [
    "accessibility", "accessible", "subtitle", "subtitles", "caption", "captions",
    "colorblind", "colourblind", "color blind", "colour blind", "text size",
    "font size", "remap", "key binding", "keybind", "controller support",
    "difficulty option", "difficulty settings", "screen reader", "blind",
    "deaf", "hearing impaired", "visual impairment", "audio cues", "closed caption",
]
TOPICS = {
    "Subtitles and Captions": ["subtitle", "subtitles", "caption", "captions", "closed caption"],
    "Colorblind Support": ["colorblind", "colourblind", "color blind", "colour blind"],
    "Text and Readability": ["text size", "font size", "readability", "small text", "tiny text"],
    "Controls": ["remap", "key binding", "keybind", "controller support", "controller"],
    "Difficulty Options": ["difficulty option", "difficulty settings", "easy mode", "difficulty"],
    "Visual Accessibility": ["screen reader", "blind", "visual impairment"],
    "Audio Accessibility": ["deaf", "hearing impaired", "audio cues"],
}
LABELS = ["Positive", "Negative", "Neutral"]
MISSING = {"", "nan", "null", "none", "n/a", "na", "<na>", "#n/a", "nat"}
from pathlib import Path
STOP_WORDS = frozenset((Path(__file__).parent / "stop_words.txt").read_text(encoding="utf-8").split())
@lru_cache(maxsize=1)
def vader():
    return SentimentIntensityAnalyzer()

def clean_review(text):
    text = str(text).lower()
    text = re.sub(r"http\S+|www\.\S+", " ", text)
    text = re.sub(r"<.*?>", " ", text)
    text = re.sub(r"[^a-z0-9\s']", " ", text)
    return re.sub(r"\s+", " ", text).strip()

def missing(value):
    return value is None or str(value).strip().lower() in MISSING

def classify(text, method="vader_raw", threshold=0.05):
    if method not in {"vader_raw", "vader_clean", "textblob"}:
        raise ValueError("Choose a supported sentiment method.")
    threshold = float(threshold)
    if not 0 <= threshold <= 1:
        raise ValueError("Sentiment threshold must be between 0 and 1.")
    text = str(text).strip()
    if method != "vader_raw":
        text = clean_review(text)
    score = (TextBlob(text).sentiment.polarity if method == "textblob"
             else vader().polarity_scores(text)["compound"]) if text else 0.0
    label = ("Positive" if score > 0 and score >= threshold else
             "Negative" if score < 0 and score <= -threshold else "Neutral")
    return round(float(score), 6), label

def analyze(files, method="vader_raw", threshold=0.05, target=1000):
    if not files:
        raise ValueError("Upload at least one CSV file.")
    if method not in {"vader_raw", "vader_clean", "textblob"}:
        raise ValueError("Unsupported sentiment method.")
    threshold = float(threshold)
    if not 0 <= threshold <= 1:
        raise ValueError("Threshold must be between zero and one.")
    target = int(target)
    if target < 1:
        raise ValueError("Target must be at least 1.")
    rows, seen, ids = [], set(), set()
    total = blanks = duplicates = duplicate_ids = 0
    missing_fields = dict.fromkeys(["review_id", "title", "year", "user_review"], 0)
    for file in files:
        name = str(file.get("name", "dataset.csv"))
        content = file.get("content", "")
        if not isinstance(content, str):
            raise ValueError("CSV content must be text.")
        reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
        if not reader.fieldnames:
            raise ValueError(f"{name}: The CSV is empty or missing a header.")
        fields = [c.strip().lower() for c in reader.fieldnames]
        if len(fields) != len(set(fields)):
            raise ValueError(f"{name}: Duplicate column names.")
        reader.fieldnames = fields
        if not {"title", "user_review"}.issubset(fields):
            raise ValueError(f"{name}: Required columns are title and user_review. Use review_id and year if available.")
        for row in reader:
            if None in row:
                raise ValueError(f"{name}: A row has extra columns. Check CSV quoting.")
            total += 1
            if total > 100000:
                raise ValueError("Maximum 100,000 input rows per analysis.")
            for field in missing_fields:
                if missing(row.get(field)):
                    missing_fields[field] += 1
            rid = "" if missing(row.get("review_id")) else str(row["review_id"]).strip()
            if rid:
                if rid in ids:
                    duplicate_ids += 1
                ids.add(rid)
            review = "" if missing(row.get("user_review")) else str(row["user_review"]).strip()
            if not review:
                blanks += 1
                continue
            if review in seen:
                duplicates += 1
                continue
            seen.add(review)
            title = "Unknown game" if missing(row.get("title")) else str(row["title"]).strip()
            year = "Unknown" if missing(row.get("year")) else str(row["year"]).strip()
            if re.fullmatch(r"\d{4}\.0+", year):
                year = year.split(".")[0]
            lower = review.lower()
            keywords = [word for word in KEYWORDS if word in lower]
            topics = [topic for topic, terms in TOPICS.items() if any(word in lower for word in terms)] if keywords else []
            score, label = classify(review, method, threshold)
            rows.append({"review_id": rid, "title": title, "year": year, "user_review": review,
                         "clean_review": clean_review(review), "accessibility": bool(keywords),
                         "keywords": keywords, "topics": topics, "sentiment_score": score,
                         "sentiment": label, "source": name})
    accessible = [r for r in rows if r["accessibility"]]
    def counts(data):
        counter = Counter(r["sentiment"] for r in data)
        return {label: counter[label] for label in LABELS}
    quality = {"total": total, "cleaned": len(rows), "matched": len(accessible),
               "empty_removed": blanks, "duplicates_removed": duplicates, "duplicate_ids": duplicate_ids,
               "missing_fields": missing_fields, "target": target, "remaining": max(0, target-len(accessible)),
               "method": method, "threshold": threshold, "sources": [str(x.get("name","dataset.csv")) for x in files],
               "all_sentiment": counts(rows), "accessibility_sentiment": counts(accessible)}
    return {"summary": quality, "rows": rows}

def aggregate(rows):
    games, topics = defaultdict(Counter), defaultdict(Counter)
    years, keywords, words = Counter(), Counter(), Counter()
    for row in rows:
        games[row["title"]][row["sentiment"]] += 1
        years[row["year"]] += 1
        keywords.update(row["keywords"])
        for topic in row["topics"]:
            topics[topic][row["sentiment"]] += 1
        words.update(w for w in row["clean_review"].split() if len(w)>2 and w not in STOP_WORDS)
    def grouped(groups):
        return [{"name": key, **{x: counts[x] for x in LABELS}, "Total": sum(counts.values())}
                for key, counts in sorted(groups.items(), key=lambda pair: (-sum(pair[1].values()),pair[0]))]
    return {"games": grouped(games), "topics": grouped(topics),
            "years": sorted(years.items()), "keywords": sorted(keywords.items(), key=lambda p:(-p[1],p[0])),
            "words": words.most_common(20)}

def csv_bytes(records, fields):
    # Do not allow spreadsheet formula execution in text imported from reviews.
    def safe(value):
        if isinstance(value, (list,tuple)):
            value = "; ".join(map(str,value))
        if isinstance(value,str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in records:
        writer.writerow({k: safe(row.get(k,"")) for k in fields})
    return b"\xef\xbb\xbf" + output.getvalue().encode("utf-8")

ROW_FIELDS = ["review_id", "title", "year", "user_review", "clean_review", "sentiment_score", "sentiment", "accessibility", "keywords", "topics", "source"]
def export_bundle(result):
    rows = result["rows"]
    matches = [r for r in rows if r["accessibility"]]
    agg = aggregate(matches)
    s = result["summary"]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("all_cleaned_reviews_sentiment.csv", csv_bytes(rows, ROW_FIELDS))
        archive.writestr("accessibility_reviews_sentiment.csv", csv_bytes(matches, ROW_FIELDS))
        for name, key in [("all_reviews_sentiment_summary.csv","all_sentiment"),
                          ("accessibility_sentiment_summary.csv","accessibility_sentiment")]:
            archive.writestr(name,csv_bytes([{"Sentiment":k,"Count":v} for k,v in s[key].items()],["Sentiment","Count"]))
        for name, key in [("game_sentiment_results.csv","games"),("accessibility_topic_results.csv","topics")]:
            archive.writestr(name,csv_bytes(agg[key],["name",*LABELS,"Total"]))
        for name, key in [("accessibility_keyword_counts.csv","keywords"),("common_words_results.csv","words"),("reviews_by_year.csv","years")]:
            archive.writestr(name,csv_bytes([{"Name":k,"Count":v} for k,v in agg[key]],["Name","Count"]))
        import random
        archive.writestr("sample_sentiment_reviews.csv",csv_bytes(random.Random(42).sample(matches,min(20,len(matches))),ROW_FIELDS))
        archive.writestr("analysis_metadata.json",json.dumps({**s,"generated_utc":datetime.now(timezone.utc).isoformat(),
            "note":"Keyword matching is substring-based; whole-review sentiment is not aspect-level sentiment. Validate matches manually."},indent=2,ensure_ascii=False))
    return buffer.getvalue()
