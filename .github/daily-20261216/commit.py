import base64,json,subprocess
from pathlib import Path
base="7b261f338991aa98268e2055be3c2c95f725d103"
subprocess.run(["git","fetch","origin","main"],check=True)
assert subprocess.check_output(["git","rev-parse","FETCH_HEAD"],text=True).strip()==base,"Main changed; rebase and recheck"
# Record completed validations before staging the final files.
path=Path("docs/audio-audit/2026-12-16-additions.json");report=json.loads(path.read_text())
report["browser_checks"]="All nine English/Japanese pairs; all five English rates; situation lists; exact study numbers; 320-1024px layout; saved favorites and SRS"
report["pdf"]=json.loads(Path("work/numbered-catalog/audit.json").read_text())
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
readme=Path("README.md");readme.write_text(readme.read_text().replace("新規9件の英日再生・5速度・場面分類・番号検索と、既存の音声制御・教材検査を実施します。","新規9件の英日再生・5速度・場面分類・番号検索と、既存の音声制御・教材検査を実施済みです。全文PDFは全原文・全番号・埋め込みフォント・ページ内の配置を検査しました。"))
for p in Path(".github/daily-20261216").glob("*"):p.unlink()
Path(".github/workflows/daily-20261216.yml").unlink()
paths=["data/notes.json","data/note_batches.json","data/situations.json","data/catalog.json","data/study_numbers.json","audio/audio_index.json","audio/ja_index.json","audio/natural-profile.json","audio/clips/natural-v1","audio/ja/natural-v1","docs/catalog","docs/lesson-notes/2026-12-16-01.md","docs/audio-audit/2026-12-16-additions.json","js/app.js","sw.js","README.md",".github/daily-20261216",".github/workflows/daily-20261216.yml"]
subprocess.run(["git","add","-A","--",*paths],check=True)
files=subprocess.check_output(["git","diff","--cached","--name-only","-z"]).decode().split("\0")
assert not any(p.startswith(("work/","node_modules/")) for p in files)
subprocess.run(["git","config","user.name","codex-box agent"],check=True)
subprocess.run(["git","config","user.email","codex-box@openai.com"],check=True)
subprocess.run(["git","commit","--quiet","-m","Add nine screenshot lessons with natural voices and numbered full-text PDF (v66)"],check=True)
subprocess.run(["git","push","origin","HEAD:codex/lessons-20261216-v66"],check=True)
print("CANDIDATE_SHA="+subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),flush=True)
print("ADDITION_REPORT="+json.dumps(report,ensure_ascii=False),flush=True)
body={"content":"data:image/png;base64,"+base64.b64encode(Path("work/browser/batch-v66.png").read_bytes()).decode(),"encoding":"utf-8"}
result=subprocess.check_output(["gh","api","--method","POST","repos/infopeach2012-jpg/peach-english/git/blobs","--input","-"],input=json.dumps(body),text=True)
print("SCREENSHOT_BLOB="+json.loads(result)["sha"],flush=True)
