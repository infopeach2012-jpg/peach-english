import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
read=lambda p:json.loads((root/p).read_text())
before=read("work/baseline.json");en=read("audio/audio_index.json");ja=read("audio/ja_index.json")["clips"]
notes=read("data/notes.json");batches=read("data/note_batches.json");numbers=read("data/study_numbers.json");situations=read("data/situations.json")
assert notes[:len(before["notes"])]==before["notes"]
assert [b for b in batches if b["id"]!="2026-12-21-01"]==before["batches"]
assert all(numbers["numbers"][k]==v for k,v in before["numbers"]["numbers"].items())
assert all(situations[k]==v for k,v in before["situations"].items())
for old,new in [(before["en"],en),(before["ja"],ja)]:
    assert all(new.get(k)==v for k,v in old.items()),"Existing audio index changed"
for path,digest in before["hashes"].items():
    assert hashlib.sha256((root/"audio"/(path+".mp3")).read_bytes()).hexdigest()==digest,path
audit=read("work/english-audit.json");jpaudit=read("work/japanese-audit.json")
assert not audit["problems"] and not audit["edge_warnings"] and not jpaudit["problems"]
added=set(en)-set(before["en"]);addedja=set(ja)-set(before["ja"])
assert len(added)==65,len(added)
newwarnings=[w for w in audit["duration_warnings"] if w["key"] in added]
print("NEW_DURATION_CHECK="+json.dumps(newwarnings),flush=True)
for w in newwarnings:assert abs(w["error"])<max(.5,.2*w["expected"]),w
hashes={v:hashlib.sha256((root/"audio"/(v+".mp3")).read_bytes()).hexdigest() for v in set(en.values())|set(ja.values())}
profile=read("audio/natural-profile.json")
profile["updated_on"]="2026-12-21";profile["english"]["utterances"]=audit["source_text_count"];profile["english"]["files"]=len(en)
profile["japanese"]["utterances"]=len(ja);profile["japanese"]["files"]=len(ja)
profile["file_hashes_sha256"]=hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()
(root/"audio/natural-profile.json").write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
catalog=read("data/catalog.json");batch=next(b for b in batches if b["id"]=="2026-12-21-01")
selected=[{"key":i["key"],"number":numbers["numbers"][i["key"]],"en":next(n["en"] for n in notes if "n"+str(n["id"])==i["key"])} for i in batch["items"]]
report={"date":"2026-12-21","batch":"2026-12-21-01","version":"v68","screenshots":20,"duplicate_screenshots":5,"new_notes":13,"reused_notes":2,
        "numbered_items":selected,"notes_total":len(notes),"catalog_total":len(catalog["items"]),
        "added_english_files":len(added),"added_japanese_files":len(addedja),
        "english":{k:v for k,v in audit.items() if k!="metrics"},"japanese":jpaudit,
        "all_existing_audio_sha256_unchanged":True,"all_existing_numbers_unchanged":True,

        "new_file_sha256":{p:hashes[p] for p in set(en[k] for k in added)|set(ja[k] for k in addedja)}}
(root/"docs/audio-audit/2026-12-21-additions.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
readme=root/"README.md";text=readme.read_text()
text=text.replace("レッスンノート 1490件","レッスンノート 1503件")
text+="\n\n## 映画・音楽の感想、予定・返答、持ち物のトラブル（2026-12-21 / v68）\n\n[今回の15項目](https://infopeach2012-jpg.github.io/peach-english/?v=68&batch=2026-12-21-01#notes) は画像20枚を整理したものです。新規13件を追加し、It's catchy.（3007番）と They're just not for me.（2856番）は既存の教材番号を再利用。ノートは1503件です。画像に学習日の記載はありません。穴埋め画面は同じ例文の全文表示と照合しました。語句・文法の説明は補足です。\n\n[教材ノート](docs/lesson-notes/2026-12-21-01.md)、[復習用TXT](docs/catalog/study-numbered.txt)、[全記録TXT](docs/catalog/all-numbered.txt)、[全文PDF](docs/catalog/all-numbered.pdf) を更新しました。英語 af_heart で5速度の65ファイル、日本語 jf_alpha で"+str(len(addedja))+"ファイルを追加。既存の原文・番号・音声は照合して保持しています。[検査記録](docs/audio-audit/2026-12-21-additions.json)。\n"
readme.write_text(text)
print("ADDITION_REPORT="+json.dumps(report,ensure_ascii=False),flush=True)

import re
for name in ["study-numbered","all-numbered"]:
    data=Path("docs/catalog/"+name+".txt").read_text(encoding="utf-8")
    expected=[row for row in catalog["items"] if name=="all-numbered" or row["kind"] not in ["ocr","legacy","batches","documents"]]
    starts=list(re.finditer(r"^No\. (\d+)[ 　]",data,re.M))
    assert len(starts)==len(expected),(name,len(starts),len(expected))
    sections={int(m[1]):data[m.start():starts[i+1].start() if i+1<len(starts) else None] for i,m in enumerate(starts)}
    for row in expected:
        section=sections[row["number"]]
        for field in ["en","ja","note"]:
            assert not row[field] or row[field] in section,(name,row["id"],field)
    print("TXT_OK",name,len(expected),len(data.encode()),flush=True)
