import unittest, io, zipfile, csv
from pathlib import Path
from analysis import analyze, classify, aggregate, export_bundle
class EngineTests(unittest.TestCase):
    def setUp(self):
        self.sample = Path("static/sample.csv").read_text(encoding="utf-8")
        self.result = analyze([{"name":"sample.csv","content":self.sample}])
    def test_cleaning(self):
        s = self.result["summary"]
        self.assertEqual((s["total"],s["cleaned"],s["empty_removed"],s["duplicates_removed"]),(16,14,1,1))
        self.assertEqual(s["missing_fields"]["year"],1)
        self.assertEqual(sum(s["all_sentiment"].values()),14)
        self.assertEqual(sum(s["accessibility_sentiment"].values()),s["matched"])
    def test_models(self):
        for model in ("vader_raw","vader_clean","textblob"):
            self.assertEqual(classify("Excellent and wonderful!", model)[1],"Positive")
            self.assertEqual(classify("Awful and terrible.",model)[1],"Negative")
            self.assertEqual(classify("",model)[1],"Neutral")
    def test_csv_validation(self):
        with self.assertRaises(ValueError):
            analyze([{"name":"wrong.csv","content":"hello,world\n1,2"}])
    def test_export(self):
        with zipfile.ZipFile(io.BytesIO(export_bundle(self.result))) as z:
            raw=z.read("all_cleaned_reviews_sentiment.csv").decode("utf-8-sig")
            self.assertEqual(len(list(csv.DictReader(io.StringIO(raw)))),14)
            self.assertIn("analysis_metadata.json",z.namelist())
            self.assertEqual(z.testzip(),None)
    def test_aggregate(self):
        matches=[r for r in self.result["rows"] if r["accessibility"]]
        self.assertEqual(sum(r["Total"] for r in aggregate(matches)["games"]),len(matches))
if __name__ == "__main__": unittest.main()
