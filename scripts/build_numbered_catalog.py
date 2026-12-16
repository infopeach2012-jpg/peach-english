#!/usr/bin/env python3
"""Typeset every numbered catalog record, including clearly labeled source appendices."""
from pathlib import Path
import hashlib, html, importlib.util, json, re
import fitz
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("monthly",ROOT/"scripts/build_monthly_reviews.py")
monthly=importlib.util.module_from_spec(spec);spec.loader.exec_module(monthly)
OUT=ROOT/"docs/catalog"
WORK=ROOT/"work/numbered-catalog";WORK.mkdir(parents=True,exist_ok=True)
cat=json.loads((ROOT/"data/catalog.json").read_text()); rows=cat["items"]
H=lambda v:html.escape(str(v),quote=True)
year,month,day=cat["audit"]["checked_on"].split("-")
created=f"{year}年{int(month)}月{int(day)}日"
CSS=monthly.CSS+"""
@page { @top-left{content:"これまでの学習・原資料 / 全文"} }
.cover .month-number {font-size:78pt;letter-spacing:-3px;}
.entry {break-inside:avoid;margin-bottom:3mm;padding-bottom:3mm;}
.entry.long {break-inside:auto;}
.entry .en,.entry .entry-head {break-after:avoid;}
.source-code {font-size:8.6pt;white-space:pre-wrap;line-height:1.7;overflow-wrap:anywhere;}
"""
p=['<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>教材番号付き 全学習内容・原資料</title><meta name="author" content="Speak Studio"><style>:root{--accent:#087c78;}'+CSS+'</style></head><body>']
p.append('<section class="cover"><div class="cover-band"></div><div class="eyebrow">SPEAK STUDIO / COMPLETE COLLECTION</div><div class="month-number">'+str(len(rows))+'</div><h1>これまでの学習・原資料<br>番号付きの全文</h1><p class="tagline">英文・和訳・説明を、共通の番号で探せる一冊。</p><p class="description">学習日が分かる教材も、日付未記録の教材も収録しています。2025年・2026年の保存済みノート、フレーズ、会話、長文、スピーチ、パターン練習に加え、提出記録と原資料も後半にまとめています。</p><div class="cover-stats"><div class="stat"><strong>'+str(cat["audit"]["teaching_records"])+'</strong><span>学習教材</span></div><div class="stat"><strong>'+str(len(rows)-cat["audit"]["teaching_records"])+'</strong><span>提出記録・原資料など</span></div></div><p>アプリの「教材番号で探す」に、No.の数字を入力してください。</p><div class="cover-bottom">保存済みデータの文章化 ／ 作成：'+created+'<br>未確認OCR・旧版は出典記録として区別しています。<br>固定の教材番号は、月別PDF・アプリ・テキスト版で共通です。</div></section>')
p.append('<section class="chapter" id="guide"><div class="chapter-no">CONTENTS</div><h1>収録内容と使い方</h1><p>番号をクリックすると、アプリで該当する全文・和訳・メモを開けます。PDF内では検索機能やしおりも使えます。学習教材と、その提出履歴は別の記録として番号を付けています。</p><ul class="toc">')
for kind,label in cat["labels"].items():
    p.append(f'<li><a href="#kind-{kind}">{H(label)}（{cat["audit"]["counts"][kind]}件）</a></li>')
p.append('</ul><div class="scope">'+H(cat["audit"]["scope"])+'</div><p class="small">英文・和訳・メモは保存された原文です。誤りの記録、訂正、推定訳などの注記も残しています。未確認OCRは正しい例文として確定したものではありません。原資料のMarkdown記号などは、原文の一部としてそのまま掲載しています。</p></section>')
required=[]
for kind,label in cat["labels"].items():
    family=[r for r in rows if r["kind"]==kind]
    p.append(f'<section class="chapter" id="kind-{kind}"><div class="chapter-no">COMPLETE RECORDS / {len(family)} ITEMS</div><h1>{H(label)}</h1>')
    if kind in ["ocr","legacy","batches","documents"]:
        p.append('<p class="lead">ここからは提出履歴・原資料の記録です。内容が学習教材と重なる場合もあります。</p>')
    for row in sorted(family,key=lambda r:r["number"]):
        long=len(row["en"])+len(row["ja"])+len(row["note"])>1200
        p.append(f'<article class="entry{" long" if long else ""}"><div class="entry-head"><strong><a href="{monthly.CFG["site"]}?number={row["number"]}#dict">No. {row["number"]}</a></strong>　{H(row["id"])}'+(f'　学習日 {H(row["date"])}' if row.get("date") else '')+(f'　追加日 {H(row["added_on"])}' if row.get("added_on") else '')+'</div>')
        for field,cls,prefix in [("en","en",""),("ja","ja",""),("note","source-code" if kind=="documents" else "note","メモ：")]:
            if row[field]:
                required.append(row[field])
                p.append(f'<div class="{cls}">{prefix}{H(row[field])}</div>')
        p.append('<p class="seen">出典：'+H(row["sourceLabel"])+' ／ '+H(row["source"])+'</p></article>')
    p.append('</section>')
p.append('</body></html>')
document=''.join(p)
(WORK/"all-numbered.html").write_text(document)
path=OUT/"all-numbered.pdf"
monthly.HTML(string=document,base_url=str(ROOT)).write_pdf(path,pdf_tags=True)
doc=fitz.open(path)
# Exclude running headers and footers so an original paragraph spanning pages
# can be compared as a single text sequence.
text="\n".join(page.get_text(clip=fitz.Rect(0,38,page.rect.width,page.rect.height-38),sort=True) for page in doc)
# Noto maps the visually shared U+2015/U+2014 dash glyph to one codepoint.
# Keep originals in the HTML/PDF; allow that extraction-only mapping for comparison.
compare=lambda v:monthly.norm(v).replace("―","—")
raw_normalized=monthly.norm(text)
normalized=raw_normalized.replace("―","—")
for v in required:
    if monthly.norm(v) not in raw_normalized and compare(v) in normalized:
        at=normalized.find(compare(v))
        print("Equivalent extracted dash: "+json.dumps({"source":v,"extracted":normalized[at:at+len(compare(v))]},ensure_ascii=False),flush=True)
missing=[v for v in required if compare(v) not in normalized]
if missing:
    (WORK/"missing.json").write_text(json.dumps(missing,ensure_ascii=False,indent=2))
assert not missing, f"Missing source text: {len(missing)}; first={missing[:1]}"
assert all(f"No.{r['number']}" in normalized for r in rows)
assert len(doc.get_toc())>=len(cat["labels"])
fonts={f[0] for page in doc for f in page.get_fonts(full=True)}
assert all(doc.extract_font(x)[3] for x in fonts),"Unembedded font"
outliers=[]
for i,page in enumerate(doc):
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines",[]):
            for span in line["spans"]:
                if not span["text"].strip():continue
                x0,y0,x1,y1=span["bbox"]
                if x0<-.5 or y0<-.5 or x1>page.rect.width+.5 or y1>page.rect.height+.5:
                    outliers.append([i+1,span["text"]])
assert not outliers,outliers[:5]
images=[]
for i in sorted({0,1,2,len(doc)//2,len(doc)-1}):
    image=WORK/f"page-{i+1:03}.png"
    doc[i].get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(image)
    images.append({"page":i+1,"blob":monthly.upload_review_blob(image)})
report={"file":str(path.relative_to(ROOT)),"records":len(rows),"teaching_records":cat["audit"]["teaching_records"],"pages":len(doc),"bytes":path.stat().st_size,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"all_source_text_present":True,"all_fonts_embedded":True,"all_numbers_present":True,"review_images":images}
(WORK/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps(report,ensure_ascii=False))
