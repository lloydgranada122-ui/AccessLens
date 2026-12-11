# AccessLens — Game Accessibility and Sentiment Analysis System

A private, standalone Python web application derived from the provided Google Colab notebook. No separate database, API key, hosting account, or Colab runtime is needed.

## Run on Windows

1. Extract the entire ZIP to a folder.
2. Install Python 3.10+ (with pip) if not already installed.
3. Double-click **Start_AccessLens.bat**. The first launch needs internet to install the two sentiment libraries.
4. The application opens in your browser automatically at a local address. Keep the terminal open while using it.
5. Go to **Dataset & analysis** → select your **mobiustest.csv** or other game-review CSV files → **Run analysis**.

If the launcher cannot open a browser, copy the URL shown in its terminal. To stop, press Ctrl+C in that terminal.

## Alternative launch (Windows / macOS / Linux)

From the extracted AccessLens folder:

    python -m venv .venv

Activate the environment (Windows: `.venv\Scripts\activate`; macOS/Linux: `source .venv/bin/activate`), then:

    python -m pip install -r requirements.txt
    python server.py

## Dataset format

Required: `title`, `user_review`. Optional: `review_id`, `year`.
CSV must be UTF-8 (with or without BOM). Use properly quoted fields when reviews contain commas, quotes, or line breaks. Extra columns are ignored. Multiple files are merged and duplicate review texts are removed across uploads. Up to 100,000 rows / 75 MB total input files (100 MB request limit).

- Dashboard: total rows, cleaned rows, accessibility matches, progress to the research target, sentiment, game/year distributions, top keywords, topics, common words.
- Dataset & analysis: CSV upload, sample data, method/threshold options, data quality.
- Review explorer: game, sentiment, topic, scope and text search, plus downloadable filtered CSV.
- Review analyzer: classify an individual review.
- Export report: ZIP with analyzed datasets, summaries, keyword/year/word counts, sample reviews and methodology metadata.
- All uploaded reviews are processed locally and kept in memory until the application stops. Download results before closing.

## Research notes

The landing page shows the original notebook's recorded **8,045 imported**, **8,042 cleaned**, **102 accessibility keyword matches**, and **898 still needed**. It does not include the original 8,045-row CSV; upload your own dataset to recalculate the actual results. The synthetic sample is clearly labeled and should never be used as research evidence.

The notebook contains several sentiment methods and different preprocessing choices. AccessLens defaults to VADER on original text with thresholds ±0.05, matching the final export cell. You can select VADER on cleaned text or TextBlob on cleaned text, and customize the neutral threshold (set zero to reproduce the notebook's >0 / <0 logic). The notebook's raw accessibility snapshot (76/26/0) and earlier raw all-review snapshot (6,451/1,507/84) used different thresholds, so they are shown with explicit methodology labels. The cleaned-text VADER cell recorded 73/27/2.

The keyword screening intentionally keeps the notebook's substring logic, which can include unrelated mentions (for example, "blind"). Topic counts may overlap. Automated scores describe whole-review sentiment, not accessibility-feature-specific opinions or validated labels. No supervised training or performance metric is claimed. Manual review is needed before research conclusions.

The application listens only on the loopback interface (localhost); do not expose it to the public internet without adding proper authentication and deployment safeguards. Spreadsheet exports prefix potentially formula-like text with an apostrophe for safe opening in Excel.

## Files
- server.py — private HTTP server
- analysis.py — CSV processing, VADER/TextBlob, aggregations and ZIP export
- static/ — HTML, CSS, JavaScript UI and synthetic sample
- requirements.txt — Python dependencies
- Start_AccessLens.bat — Windows launcher
- test_analysis.py — automated engine tests (`python -m unittest test_analysis.py`)
