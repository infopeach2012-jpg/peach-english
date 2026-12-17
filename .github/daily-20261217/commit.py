import base64,json,subprocess
from pathlib import Path
base="e29d24962ea5536037c8e0a37d0aa2ac1dfb88a6"
subprocess.run(["git","fetch","origin","main"],check=True)
assert subprocess.check_output(["git","rev-parse","FETCH_HEAD"],text=True).strip()==base,"Main changed; rebase and recheck"
# Record completed validations before staging the final files.
path=Path("docs/audio-audit/2026-12-17-additions.json");report=json.loads(path.read_text())
report["browser_checks"]="All sixteen English/Japanese pairs; all five English rates; situation lists; exact study numbers; 320-1024px layout; saved favorites and SRS"
report["pdf"]=json.loads(Path("work/numbered-catalog/audit.json").read_text())
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
for p in Path(".github/daily-20261217").glob("*"):p.unlink()
Path(".github/workflows/daily-20261217.yml").unlink()
paths=["data/notes.json","data/note_batches.json","data/situations.json","data/catalog.json","data/study_numbers.json","audio/audio_index.json","audio/ja_index.json","audio/natural-profile.json","audio/clips/natural-v1","audio/ja/natural-v1","docs/catalog","docs/lesson-notes/2026-12-17-01.md","docs/audio-audit/2026-12-17-additions.json","js/app.js","sw.js","README.md",".github/daily-20261217",".github/workflows/daily-20261217.yml"]
subprocess.run(["git","add","-A","--",*paths],check=True)
files=subprocess.check_output(["git","diff","--cached","--name-only","-z"]).decode().split("\0")
assert not any(p.startswith(("work/","node_modules/")) for p in files)
subprocess.run(["git","config","user.name","codex-box agent"],check=True)
subprocess.run(["git","config","user.email","codex-box@openai.com"],check=True)
subprocess.run(["git","commit","--quiet","-m","Add 15 new lessons and refresh numbered TXT, PDF and natural voices (v67)"],check=True)
subprocess.run(["git","push","origin","HEAD:codex/lessons-20261217-v67"],check=True)
print("CANDIDATE_SHA="+subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),flush=True)
print("ADDITION_REPORT="+json.dumps(report,ensure_ascii=False),flush=True)
body={"content":"data:image/png;base64,"+base64.b64encode(Path("work/browser/batch-v67.png").read_bytes()).decode(),"encoding":"utf-8"}
result=subprocess.check_output(["gh","api","--method","POST","repos/infopeach2012-jpg/peach-english/git/blobs","--input","-"],input=json.dumps(body),text=True)
print("SCREENSHOT_BLOB="+json.loads(result)["sha"],flush=True)
