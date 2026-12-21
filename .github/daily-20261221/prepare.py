import hashlib,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,"for_chatgpt")
from import_note_batch import import_batch,normalize
root=Path.cwd();work=root/"work";work.mkdir(exist_ok=True)
read=lambda p:json.loads((root/p).read_text())
en=read("audio/audio_index.json");ja=read("audio/ja_index.json")["clips"]
baseline={"notes":read("data/notes.json"),"batches":read("data/note_batches.json"),"numbers":read("data/study_numbers.json"),"situations":read("data/situations.json"),"en":en,"ja":ja,
          "hashes":{p:hashlib.sha256((root/"audio"/(p+".mp3")).read_bytes()).hexdigest() for p in set(en.values())|set(ja.values())}}
(work/"baseline.json").write_text(json.dumps(baseline,ensure_ascii=False))
manifest=read("data/imports/2026-12-21-01.json")
result=import_batch(root/"data/imports/2026-12-21-01.json")
assert result["added"]==13 and result["reused"]==2,result
notes=read("data/notes.json");batch=next(b for b in read("data/note_batches.json") if b["id"]==manifest["id"])
bykey={"n"+str(n["id"]):n for n in notes};situations=read("data/situations.json")
for entry,item in zip(manifest["entries"],batch["items"]):
    assert bykey[item["key"]]["en"]==entry["en"]
    situations[item["key"]]=entry["situation"]
assert batch["items"][1]["key"]=="n1321" and batch["items"][2]["key"]=="n1170"
(root/"data/situations.json").write_text(json.dumps(situations,ensure_ascii=False,indent=2)+"\n")
note=root/"docs/lesson-notes/2026-12-21-01.md"
note.write_text(note.read_text().replace("英文は画像から転記。和訳・説明は画像の内容を基に、未記載部分を補っています。","英文・和訳は画像から転記。穴埋め画面は同じ例文の全文表示で確認し、語句・文法の説明には「補足」と記載しました。"))
for path,old,new in [("js/app.js","APP_VERSION = 'v67'","APP_VERSION = 'v68'"),("sw.js","speak-studio-v67","speak-studio-v68")]:
    file=root/path;text=file.read_text();assert old in text;file.write_text(text.replace(old,new))
print("IMPORT="+json.dumps(result,ensure_ascii=False),flush=True)
