import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
read=lambda p:json.loads((root/p).read_text())
before=read("work/baseline.json");en=read("audio/audio_index.json");ja=read("audio/ja_index.json")["clips"]
notes=read("data/notes.json");batches=read("data/note_batches.json");numbers=read("data/study_numbers.json");situations=read("data/situations.json")
assert notes[:len(before["notes"])]==before["notes"]
assert [b for b in batches if b["id"]!="2026-12-16-01"]==before["batches"]
assert all(numbers["numbers"][k]==v for k,v in before["numbers"]["numbers"].items())
assert all(situations[k]==v for k,v in before["situations"].items())
for old,new in [(before["en"],en),(before["ja"],ja)]:
    assert all(new.get(k)==v for k,v in old.items()),"Existing audio index changed"
for path,digest in before["hashes"].items():
    assert hashlib.sha256((root/"audio"/(path+".mp3")).read_bytes()).hexdigest()==digest,path
audit=read("work/english-audit.json");jpaudit=read("work/japanese-audit.json")
assert not audit["problems"] and not audit["edge_warnings"] and not jpaudit["problems"]
added=set(en)-set(before["en"]);addedja=set(ja)-set(before["ja"])
assert len(added)==45,len(added)
newwarnings=[w for w in audit["duration_warnings"] if w["key"] in added]
assert not newwarnings,newwarnings
hashes={v:hashlib.sha256((root/"audio"/(v+".mp3")).read_bytes()).hexdigest() for v in set(en.values())|set(ja.values())}
profile=read("audio/natural-profile.json")
profile["updated_on"]="2026-12-16";profile["english"]["utterances"]=audit["source_text_count"];profile["english"]["files"]=len(en)
profile["japanese"]["utterances"]=len(ja);profile["japanese"]["files"]=len(ja)
profile["file_hashes_sha256"]=hashlib.sha256(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode()).hexdigest()
(root/"audio/natural-profile.json").write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
catalog=read("data/catalog.json");batch=next(b for b in batches if b["id"]=="2026-12-16-01")
selected=[{"key":i["key"],"number":numbers["numbers"][i["key"]],"en":next(n["en"] for n in notes if "n"+str(n["id"])==i["key"])} for i in batch["items"]]
report={"date":"2026-12-16","batch":"2026-12-16-01","version":"v66","screenshots":10,"duplicate_screenshots":1,"new_notes":9,"reused_notes":0,
        "numbered_items":selected,"notes_total":len(notes),"catalog_total":len(catalog["items"]),
        "added_english_files":len(added),"added_japanese_files":len(addedja),
        "english":{k:v for k,v in audit.items() if k!="metrics"},"japanese":jpaudit,
        "all_existing_audio_sha256_unchanged":True,"all_existing_numbers_unchanged":True,
        "pronunciation":read("work/resume-pronunciation.json"),
        "new_file_sha256":{p:hashes[p] for p in set(en[k] for k in added)|set(ja[k] for k in addedja)}}
(root/"docs/audio-audit/2026-12-16-additions.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
readme=root/"README.md";text=readme.read_text()
text=text.replace("レッスンノート 1466件","レッスンノート 1475件")
text+="\n\n## 職歴・専攻・学業・顧客対応と住まい（2026-12-16 / v66）\n\n[今回の9項目](https://infopeach2012-jpg.github.io/peach-english/?v=66&batch=2026-12-16-01#notes) を追加。画像10枚のうち建設業界の職歴の画像2枚を1項目にまとめ、新規9件（n1467〜n1475）を登録しました。学習日は画像に記載がないため未記録、追加日は12月16日です。\n\ncramped、work in＋業界／for＋期間、resume（履歴書）、hospitality、impressive、major in、grad student、customer complaints を収録。英文・和訳は画像の原文を保持し、文法・発音の説明は「補足」と明記。resume は名詞を表す音声用の綴り résumé を指定し、動詞の読みと区別しています。限定的な発音指定は data/audio_pronunciations.json に原文・理由とともに保存します。\n\n住まい・仕事・あいさつ・学業の4場面に分類し、聞き流し・番号検索・全文TXT/CSV/PDFに反映しました。ノートは"+str(len(notes))+"件、全教材・原資料は"+str(len(catalog["items"]))+"記録です。英語はaf_heartの5速度で45ファイル、日本語はjf_alphaで"+str(len(addedja))+"ファイルを追加しました。既存の音声・番号・原文は全件照合して保持しています。\n\n[転記・和訳・説明](docs/lesson-notes/2026-12-16-01.md) ／ [音声検査](docs/audio-audit/2026-12-16-additions.json)。新規9件の英日再生・5速度・場面分類・番号検索と、既存の音声制御・教材検査を実施します。\n"
readme.write_text(text)
print("ADDITION_REPORT="+json.dumps(report,ensure_ascii=False),flush=True)
