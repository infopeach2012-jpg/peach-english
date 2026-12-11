import base64,json,os,subprocess
from pathlib import Path
def git(*args):return subprocess.check_output(["git",*args],text=True).strip()
base="2adab9aa73b12c90680f944f7bcc87f283d369c8"
subprocess.run(["git","fetch","origin","main"],check=True)
assert git("rev-parse","FETCH_HEAD")==base,"Main changed; merge and revalidate before publishing"
assert not git("diff",base,"--","data/phrases.json","data/notes.json","data/note_batches.json","data/dialogues.json","data/reading.json","data/speeches.json","data/patterns.json","data/study_numbers.json"),"Learning content or IDs changed"
assert not git("diff",base,"--","data/catalog.json","docs/catalog/all-numbered.txt","docs/catalog/all-numbered.pdf"),"Catalog content unexpectedly changed"
for name in [".github/workflows/natural-render-20261203.yml",".github/workflows/natural-finish-20261203.yml"]:Path(name).unlink()
for p in Path(".github/natural-20261203").glob("*"):p.unlink()
paths=["AGENTS.md","README.md","js/speech.js","js/listen.js","js/app.js","sw.js","tests/speech.test.cjs","tests/natural-voice.browser.cjs","for_chatgpt/generate_natural_audio.py","for_chatgpt/generate_missing_audio.py","for_chatgpt/generate_japanese_audio.py","for_chatgpt/audit_audio.py","for_chatgpt/DAILY_IMPORT.md","audio/audio_index.json","audio/ja_index.json","audio/natural-profile.json","audio/ja/README.md","audio/clips","audio/ja/natural-v1","docs/audio-audit/2026-12-03-natural.json","docs/catalog/audit.json",".github/workflows/natural-render-20261203.yml",".github/workflows/natural-finish-20261203.yml",".github/natural-20261203"]
paths+=git("ls-files","audio/ja/*.mp3").splitlines()
subprocess.run(["git","add","-A","--",*paths],check=True)
staged=git("diff","--cached","--name-only").splitlines()
assert not any(p.startswith(("work/","node_modules/")) for p in staged)
subprocess.run(["git","config","user.name","codex-box agent"],check=True)
subprocess.run(["git","config","user.email","codex-box@openai.com"],check=True)
subprocess.run(["git","commit","--quiet","-m","Replace lesson voices with expressive neural recordings and native English speeds (v65)"],check=True)
subprocess.run(["git","push","origin","HEAD:codex/natural-voice-build-20261203"],check=True)
print("CANDIDATE_SHA="+git("rev-parse","HEAD"),flush=True)
report=json.loads(Path("docs/audio-audit/2026-12-03-natural.json").read_text())
report["browser_checks"]=["natural voices","English/Japanese alternation","imported lessons","exact numbered selection"]
report["asr_review"]=json.loads(Path("work/natural-asr.json").read_text())
report["reused_browser_validation"]=json.loads(Path("work/reused-checks.json").read_text())
print("REVIEW_REPORT="+json.dumps(report,ensure_ascii=False),flush=True)
for file in ["work/browser/natural-listen.png"]:
    body={"content":"data:image/png;base64,"+base64.b64encode(Path(file).read_bytes()).decode(),"encoding":"utf-8"}
    result=subprocess.check_output(["gh","api","--method","POST","repos/infopeach2012-jpg/peach-english/git/blobs","--input","-"],input=json.dumps(body),text=True)
    print("SCREENSHOT_BLOB="+json.loads(result)["sha"],flush=True)
