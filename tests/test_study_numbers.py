import csv, importlib.util, json, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"for_chatgpt"))
from build_catalog import assign_study_numbers
class StudyNumberTests(unittest.TestCase):
    def test_every_record_and_audio_part_resolves(self):
        rows=json.loads((ROOT/"data/catalog.json").read_text())["items"]
        registry=json.loads((ROOT/"data/study_numbers.json").read_text())
        self.assertEqual(len(rows),len({r["number"] for r in rows}))
        for row in rows:
            self.assertEqual(row["number"],registry["numbers"][row["id"]])
            for part in row.get("parts",[]):
                self.assertIn(part["key"],registry["audio_numbers"])
        self.assertEqual(registry["numbers"]["p1"],1)
        self.assertEqual(registry["numbers"]["p1555"],1555)
        with (ROOT/"docs/catalog/all-data.csv").open(encoding="utf-8-sig",newline="") as f:
            exported=list(csv.DictReader(f))
        text=(ROOT/"docs/catalog/all-numbered.txt").read_text()
        for row,out in zip(rows,exported):
            self.assertEqual(str(row["number"]),out["教材番号"])
            self.assertIn(f"No. {row['number']} ",text)
            for field in ["en","ja","note"]:self.assertIn(row[field],text)
    def test_numbers_survive_reordering_deletion_and_later_addition(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"numbers.json"
            first=[{"id":"p1"},{"id":"n1"},{"id":"r1"}]
            assign_study_numbers(first,path)
            initial={r["id"]:r["number"] for r in first}
            later=[{"id":"r1"},{"id":"new"},{"id":"p1"}]
            assign_study_numbers(later,path)
            self.assertEqual(later[0]["number"],initial["r1"])
            self.assertEqual(later[2]["number"],initial["p1"])
            self.assertGreater(later[1]["number"],max(initial.values()))
            restored=[{"id":"n1"},{"id":"new"}]
            assign_study_numbers(restored,path)
            self.assertEqual(restored[0]["number"],initial["n1"])
            self.assertEqual(restored[1]["number"],later[1]["number"])
if __name__=="__main__":unittest.main()
