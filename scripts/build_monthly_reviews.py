#!/usr/bin/env python3
"""Build the January-November review books from a pinned source snapshot.
Run: pip install weasyprint==66.0 PyMuPDF==1.26.6 Pillow==11.3.0
     python scripts/build_monthly_reviews.py
System: fonts-noto-cjk and Pango (Ubuntu 24.04).
The editorial material is explicitly separate from verbatim source entries.
"""
from pathlib import Path
from collections import OrderedDict, defaultdict
import base64, hashlib, html, json, os, re, subprocess, urllib.request, zipfile
import fitz
from PIL import Image, ImageDraw
from weasyprint import HTML

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/monthly"
WORK = ROOT / "work/monthly-reviews"
WORK.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = OUT / "study-review-content.json"
CFG = json.loads(CONFIG_PATH.read_text())
SNAP = CFG["snapshot"]
NUMBERS = json.loads((ROOT/"data/study_numbers.json").read_text())["numbers"]
SOURCE_PATHS = ["data/notes.json", "data/phrases.json", "data/note_batches.json"]
raw_sources = {p: subprocess.check_output(["git", "show", f"{SNAP}:{p}"], cwd=ROOT) for p in SOURCE_PATHS}
sources = {p: json.loads(v) for p,v in raw_sources.items()}
notes = sources["data/notes.json"]
phrases = sources["data/phrases.json"]
batches = sources["data/note_batches.json"]
by_key = {f"n{x['id']}":x for x in notes} | {f"p{x['id']}":x for x in phrases}
H = lambda s: html.escape(str(s), quote=True)
def norm(s):
    # Noto CJK shares a glyph for U+FF5E and U+301C; PDF extraction may
    # select either Unicode mapping. Preserve source HTML, normalize for checking.
    return re.sub(r"\s+", "", s).replace("\u00ad", "").replace("\u200b", "").replace("～", "〜")
def date_of(s):
    match=re.match(r"^(\d{4})[/-](\d{1,2})[/-](\d{1,2})",s)
    return f"{match[1]}-{int(match[2]):02}-{int(match[3]):02}" if match else s
def md(s):
    return f"{int(s[5:7])}月{int(s[8:10])}日"
def digest(b):
    return hashlib.sha256(b).hexdigest()

def collect(month):
    records = {}
    selected_batches = sorted(
        [b for b in batches if (b.get("lesson_date") or b["added_on"]).startswith(month)],
        key=lambda b:(b.get("lesson_date") or b["added_on"], b["id"]))
    for b in selected_batches:
        date = b.get("lesson_date") or b["added_on"]
        label = "学習日" if b.get("lesson_date") else "追加日"
        for item in b["items"]:
            k = item["key"]
            assert k in by_key, k
            r = records.setdefault(k, {"key":k, "date":date, "date_kind":label, "appearances":[], "variants":[], "section":item.get("section","")})
            a = {"date":date,"kind":label,"batch":b["id"],"section":item.get("section","")}
            if a not in r["appearances"]: r["appearances"].append(a)
            v = {"ja":item.get("ja",by_key[k].get("ja","")), "note":item.get("note",by_key[k].get("note","")), "label":md(date)+("学習" if label=="学習日" else "追加")}
            if not any((x["ja"],x["note"])==(v["ja"],v["note"]) for x in r["variants"]):
                r["variants"].append(v)
    for n in notes:
        date = date_of(n.get("date",""))
        if not date.startswith(month): continue
        k = f"n{n['id']}"
        if k not in records:
            records[k] = {"key":k,"date":date,"date_kind":"学習日","appearances":[{"date":date,"kind":"学習日","batch":None,"section":""}],
                          "variants":[{"ja":n.get("ja",""),"note":n.get("note",""),"label":"学習ノート"}],"section":""}
    for k,r in records.items():
        c=by_key[k]
        r["en"]=c["en"]
        v={"ja":c.get("ja",""),"note":c.get("note",""),"label":"保存データ"}
        if not any((x["ja"],x["note"])==(v["ja"],v["note"]) for x in r["variants"]):
            r["variants"].append(v)
    # Stable date ordering preserves the order within each submitted batch.
    return sorted(records.values(),key=lambda r:r["date"]),selected_batches

CSS = r"""
@page {
  size:A4; margin:17mm 17mm 18mm;
  @top-left {content: string(book); font:8pt "Noto Sans CJK JP"; color:#53626b;}
  @top-right {content:"SPEAK STUDIO  /  MONTHLY REVIEW"; font:7pt "DejaVu Sans"; color:#53626b;}
  @bottom-left {content:"英語学習ノート"; font:8pt "Noto Sans CJK JP"; color:#53626b;}
  @bottom-right {content:counter(page) " / " counter(pages); font:8pt "DejaVu Sans"; color:#53626b;}
}
@page cover {margin:18mm 18mm; @top-left{content:none} @top-right{content:none} @bottom-left{content:none} @bottom-right{content:none}}
* {box-sizing:border-box}
html {font-family:"Noto Sans CJK JP",sans-serif; color:#1c3038; font-size:10pt; line-height:1.65;}
body {margin:0;}
p {margin:0 0 3.3mm;}
a {color:var(--accent); text-decoration:none;}
.book-name {string-set:book content(); height:0; font-size:0; margin:0;}
.cover {page:cover; break-after:page; height:257mm; position:relative; padding:0;}
.cover-band {height:3mm; background:var(--accent); width:36mm; margin:0 0 13mm;}
.eyebrow {font-family:"DejaVu Sans",sans-serif;font-size:9pt;letter-spacing:2px;color:var(--accent);font-weight:700;}
.month-number {font-family:"DejaVu Sans",sans-serif;font-size:108pt;line-height:1;color:var(--accent);font-weight:700;margin:15mm 0 7mm;letter-spacing:-5px;}
.cover h1 {font-size:27pt;line-height:1.5;font-weight:700; margin:0 0 8mm; color:#17323b;bookmark-level:1;}
.cover .tagline {font-size:13pt; margin-bottom:12mm;}
.cover .description {font-size:10.5pt;max-width:155mm;line-height:1.9;}
.cover-stats {border-top:1pt solid #a6bbb9;border-bottom:1pt solid #a6bbb9;padding:6mm 0;margin:11mm 0 8mm;display:flex;gap:12mm;}
.stat {width:30%;}
.stat strong {font:700 23pt "DejaVu Sans";color:var(--accent);}
.stat span {display:block;font-size:9pt;margin-top:1mm;}
.cover-bottom {position:absolute;bottom:2mm;left:0;right:0;color:#52656b;font-size:8.8pt;line-height:1.8;}
.chapter {break-before:page;}
h1,h2,h3 {line-height:1.45;}
h1 {font-size:22pt;margin:2mm 0 3mm;bookmark-level:1;color:#17323b;}
h2 {font-size:15pt;margin:6mm 0 3mm;break-after:avoid;bookmark-level:2;}
h3 {font-size:11pt;margin:4mm 0 2mm;break-after:avoid;bookmark-level:none;}
.lead {font-size:10.5pt;color:#52656b;margin-bottom:6mm;}
.chapter-no {font:700 8.5pt "DejaVu Sans";letter-spacing:1px;color:var(--accent);margin:2mm 0 3mm;}
table {border-collapse:collapse;width:100%;margin:3.5mm 0 5mm;font-size:9.2pt;line-height:1.5;}
thead {display:table-header-group;}
th {background:#203941;color:white;text-align:left;font-weight:500;padding:2.3mm 2.7mm;}
td {border-bottom:0.5pt solid #d4dfdf;padding:2.3mm 2.7mm;vertical-align:top;overflow-wrap:anywhere;}
tbody tr:nth-child(even) {background:#f2f6f5;}
tr {break-inside:avoid;}
.callout {background:#eff5f2;border-left:3pt solid var(--accent);padding:3mm 4mm;margin:4mm 0;break-inside:avoid;}
.callout strong {display:block;color:var(--accent);font-size:10pt;margin-bottom:1mm;}
.callout p {margin:0;font-size:9.3pt;line-height:1.7;}
.example {margin:3mm 0;padding:2.5mm 3.5mm;border:0.5pt solid #d4dfdf;break-inside:avoid;}
.example .en {font-size:11.1pt;font-weight:500;line-height:1.45;}
.example .ja {font-size:9.3pt;margin-top:1.2mm;}
.ref {font:8pt "DejaVu Sans";color:#62757b;white-space:nowrap;}
.source-refs {font-size:8pt;line-height:1.7;color:#62757b;margin-top:4mm;}
.small {font-size:8.5pt;line-height:1.7;color:#52656b;}
ul {margin:2mm 0 4mm;padding-left:6mm;}
li {margin:1.5mm 0;}
.toc {list-style:none;padding:0;margin:5mm 0;}
.toc li {border-bottom:0.5pt solid #d4dfdf;margin:0;padding:2.2mm 0;font-size:10pt;}
.toc a {display:block;color:#1c3038;}
.toc a::after {content:leader(".") target-counter(attr(href),page);color:var(--accent);}
.toc .label {color:var(--accent);display:inline-block;width:9mm;font:8pt "DejaVu Sans";}
.questions {margin:3mm 0 0;}
.question {break-inside:avoid;margin:0 0 5mm;padding-bottom:2.5mm;border-bottom:0.5pt solid #d4dfdf;}
.question .q {font-size:10.5pt;margin:0 0 3mm;line-height:1.65;}
.write {font-size:9pt;color:#63767b;letter-spacing:1px;}
.answer-grid {column-count:2;column-gap:8mm;}
.answer {break-inside:avoid;display:flex;gap:3mm;margin-bottom:2mm;padding-bottom:2mm;border-bottom:0.5pt solid #d4dfdf;}
.answer .num {width:6mm;flex-shrink:0;color:var(--accent);font-weight:700;}
.answer .body {flex:1;}
.answer strong {font-size:10.7pt;color:var(--accent);}
.answer p {font-size:9pt;line-height:1.45;margin:1mm 0 0;}
.appendix-intro {margin-bottom:5mm;}
.date-group {font-size:13pt;background:#203941;color:white;padding:2.5mm 3.5mm;margin:6mm 0 4mm;}
.entry {break-inside:avoid;margin:0 0 4mm;padding:0 0 4mm;border-bottom:0.6pt solid #d0dddd;}
.entry-head {font-size:8pt;color:#52656b;margin-bottom:1.4mm;line-height:1.5;}
.entry .en {font-size:11pt;font-weight:500;line-height:1.5;margin:0 0 1.5mm;overflow-wrap:anywhere;}
.entry .ja {font-size:9.5pt;line-height:1.65;margin:0 0 1.5mm;}
.entry .note {font-size:8.8pt;line-height:1.7;color:#465b63;margin:0 0 1mm;white-space:pre-wrap;overflow-wrap:anywhere;}
.entry .variant-label {font-size:8pt;color:var(--accent);margin:2mm 0 1mm;}
.entry .seen {font-size:8pt;line-height:1.6;color:#62757b;margin:1.5mm 0 0;}
.entry.long {break-inside:auto;}
.entry.long .en {break-after:avoid;}
.scope {background:#f3f6f6;padding:3mm 4mm;margin:4mm 0;font-size:8.8pt;line-height:1.8;}
.source-table {font-size:8.4pt;line-height:1.45;}
.source-table th,.source-table td {padding:1.3mm 2.7mm;}
"""

def ref_links(keys):
    return " · ".join(f'<a href="#entry-{H(k)}">No. {NUMBERS[k]}</a>' for k in keys)
def block_html(block, records):
    typ=block["type"]
    if typ=="p": return f'<p>{H(block["text"])}</p>'
    if typ=="callout": return f'<div class="callout"><strong>{H(block["title"])}</strong><p>{H(block["text"])}</p></div>'
    if typ=="table":
        return '<table><thead><tr>'+''.join(f'<th>{H(x)}</th>' for x in block["heads"])+'</tr></thead><tbody>'+''.join('<tr>'+''.join(f'<td>{H(x)}</td>' for x in row)+'</tr>' for row in block["rows"])+'</tbody></table>'
    if typ=="examples":
        out=[]
        for k in block["keys"]:
            r=records[k]
            out.append(f'<div class="example"><div class="en">{H(r["en"])} <a class="ref" href="#entry-{k}">No. {NUMBERS[k]}</a></div><div class="ja">{H(r["variants"][0]["ja"])}</div></div>')
        return ''.join(out)
    raise ValueError(typ)

def build_html(m, entries, bs):
    month=m["month"]; year=month[:4]; number=int(month[-2:]); rec={r["key"]:r for r in entries}
    parts=[f'<!doctype html><html lang="ja"><head><meta charset="utf-8"><title>{year}年{H(m["title"])}</title><meta name="author" content="Speak Studio"><meta name="description" content="月別の英語学習要点・練習問題・英文と和訳の全件一覧"><style>:root{{--accent:{m["accent"]};}}{CSS}</style></head><body>']
    parts.append(f'<section class="cover"><p class="book-name">{year}年{number}月  /  英語学習まとめ</p><div class="cover-band"></div><div class="eyebrow">SPEAK STUDIO / {year} MONTHLY REVIEW</div><div class="month-number">{number:02d}</div><h1>{number}月の<br>英語学習まとめ</h1><div class="tagline">{H(m["tagline"])}</div><p class="description">{H(m["overview"])}</p><div class="cover-stats"><div class="stat"><strong>{len(entries)}</strong><span>収録項目</span></div><div class="stat"><strong>{len(m["chapters"])}</strong><span>要点のテーマ</span></div><div class="stat"><strong>{len(m["exercises"])}</strong><span>確認問題・解答付き</span></div></div><p class="small">要点を読む → 自分で答える → 元の記録で確かめる</p><div class="cover-bottom">{H(m["dates"])}<br>対象：{year}年{number}月の保存済み教材 ／ 作成：2026年12月3日<br>英文・和訳・学習メモを、出典の教材IDとともに収録</div></section>')
    parts.append(f'<section class="chapter" id="guide"><div class="chapter-no">READING GUIDE</div><h1>この冊子の使い方</h1><p class="lead">先に要点をつかみ、間違えたところを元の記録で確認しましょう。</p><h3>今月の到達目標</h3><ul>'+''.join(f'<li>{H(x)}</li>' for x in m["goals"])+'</ul><h3>目次</h3><ul class="toc">')
    for i,c in enumerate(m["chapters"],1):
        parts.append(f'<li><a href="#chapter-{i}"><span class="label">{i:02d}</span>{H(c["title"])}</a></li>')
    for idx,title in [("practice","確認問題"),("answers","解答と考え方"),("appendix","英文・和訳・メモの全件一覧"),("sources","収録範囲と出典")]:
        parts.append(f'<li><a href="#{idx}">{title}</a></li>')
    parts.append('</ul><div class="scope"><strong>収録日の考え方</strong><br>学習日が明記された記録は学習月で分類。学習日が未記録の画像は追加月で分類しました。日付不明の共通教材・未確定OCR・12月分は対象にしていません。同じ月の同じ教材IDは1項目にまとめ、再登場日や異なるメモを残しています。<br><strong>要点・確認問題は復習用に再編集した補足です。</strong>後半の一覧は保存された英文・和訳・メモを保持しています。原文の不自然さや訳のずれも、元の補足とあわせて読んでください。</div><p class="small">目次と参照番号はPDF内リンクです。一覧のNo.からアプリの教材も開けます。PDFビューアーの「しおり」からも移動できます。日本語訳を隠して音読し、翌日もう一度答える使い方がおすすめです。</p></section>')
    for i,c in enumerate(m["chapters"],1):
        parts.append(f'<section class="chapter" id="chapter-{i}"><div class="chapter-no">REVIEW / {i:02d}</div><h1>{H(c["title"])}</h1><p class="lead">{H(c["subtitle"])}</p>')
        parts.extend(block_html(b,rec) for b in c["blocks"])
        parts.append(f'<div class="source-refs">参照教材：{ref_links(c["refs"])}</div></section>')
    # Split practice deliberately to leave room for handwritten answers.
    qs=m["exercises"]
    for group in range((len(qs)+7)//8):
        chunk=qs[group*8:(group+1)*8]
        ident=' id="practice"' if group==0 else ''
        parts.append(f'<section class="chapter"{ident}><div class="chapter-no">PRACTICE / {group+1:02d}</div><h1>確認問題{"" if group==0 else "（つづき）"}</h1><p class="lead">空欄を埋めるか、問いに答えてください。答えは次の解答ページにあります。</p><div class="questions">')
        for j,e in enumerate(chunk,group*8+1):
            parts.append(f'<div class="question"><p class="q"><strong>{j:02d}.</strong> {H(e["q"])}</p><div class="write">答え：________________________________________________</div></div>')
        parts.append('</div></section>')
    parts.append('<section class="chapter" id="answers"><div class="chapter-no">ANSWER KEY</div><h1>解答と考え方</h1><p class="lead">形だけでなく、なぜその形になるのかも声に出して確認しましょう。</p><div class="answer-grid">')
    for i,e in enumerate(qs,1):
        parts.append(f'<div class="answer"><div class="num">{i:02d}</div><div class="body"><strong>{H(e["answer"])}</strong><p>{H(e["why"])} <span class="ref">{ref_links(e["refs"])}</span></p></div></div>')
    parts.append('</div></section>')
    parts.append(f'<section class="chapter" id="appendix"><div class="chapter-no">COMPLETE NOTES / {len(entries)} ITEMS</div><h1>英文・和訳・メモの全件一覧</h1><div class="appendix-intro"><p>日付順に掲載しています。英文・和訳・メモは保存済みの内容です。文法の見出しや語句だけの教材も、元の形で収録しています。</p><p class="small">No. の番号はアプリの「教材番号で探す」と共通です。n / p で始まる記号は保存用の教材IDです。別の日に同じ教材が登場した場合は末尾に記録し、同じ文やメモの繰り返しを省いています。「保存データ」は既存教材の和訳・メモに差がある場合の併記です。</p></div>')
    groups=OrderedDict()
    for r in entries: groups.setdefault((r["date"],r["date_kind"]),[]).append(r)
    parts.append('<table class="source-table"><thead><tr><th>日付</th><th>分類</th><th>初出項目数</th></tr></thead><tbody>')
    for (date,kind),rs in groups.items():
        parts.append(f'<tr><td><a href="#date-{date}">{md(date)}</a></td><td>{kind}</td><td>{len(rs)}</td></tr>')
    parts.append('</tbody></table>')
    required=[]
    num=0
    for (date,kind),rs in groups.items():
        parts.append(f'<h2 class="date-group" id="date-{date}">{md(date)} {kind}　／　{len(rs)}項目</h2>')
        for r in rs:
            num+=1;k=r["key"]; required.append(r["en"])
            chars=len(r["en"])+sum(len(v["ja"])+len(v["note"]) for v in r["variants"])
            cls="entry long" if chars>1800 else "entry"
            section=r.get("section","")
            section=re.sub(r"^\d+月\d+日追加\s*·\s*", "", section)
            parts.append(f'<article class="{cls}" id="entry-{k}"><div class="entry-head">{num:03d} / {len(entries)}　<strong><a href="{CFG['site']}?number={NUMBERS[k]}#listen">No. {NUMBERS[k]}</a></strong>　({k})'+ (f'　{H(section)}' if section else '')+f'</div><div class="en">{H(r["en"])}</div>')
            seen_ja=set();seen_note=set()
            for vi,v in enumerate(r["variants"]):
                texts=[]
                if v["ja"] and v["ja"] not in seen_ja:
                    texts.append(f'<p class="ja">{H(v["ja"])}</p>');required.append(v["ja"]);seen_ja.add(v["ja"])
                if v["note"] and v["note"] not in seen_note:
                    texts.append(f'<p class="note">メモ：{H(v["note"])}</p>');required.append(v["note"]);seen_note.add(v["note"])
                if texts:
                    if vi: parts.append(f'<p class="variant-label">{H(v["label"])}の和訳・メモ（異なる部分）</p>')
                    parts.extend(texts)
            distinct=[]
            for a in r["appearances"]:
                s=f'{md(a["date"])} {a["kind"]}'
                if s not in distinct: distinct.append(s)
            if len(distinct)>1: parts.append('<p class="seen">登場した記録：'+H(" ／ ".join(distinct))+'</p>')
            parts.append('</article>')
    parts.append('</section>')
    parts.append(f'<section class="chapter" id="sources"><div class="chapter-no">SOURCES &amp; SCOPE</div><h1>収録範囲と出典</h1><p>対象は{year}年{number}月です。提出された教材を保存した学習ノートと追加履歴を照合し、月内の同じ教材IDをまとめました。異なる月にも登場する教材は、それぞれの月の復習対象にしています。</p>')
    parts.append('<h3>使った記録</h3><table class="source-table"><thead><tr><th>日付</th><th>記録</th><th>掲載数</th></tr></thead><tbody>')
    for b in bs:
        date=b.get("lesson_date") or b["added_on"]
        kind="学習" if b.get("lesson_date") else "追加"
        parts.append(f'<tr><td>{md(date)} {kind}</td><td>{H(b["id"])}</td><td>{len(b["items"])}</td></tr>')
    standalone=[r for r in entries if not r["appearances"][0]["batch"]]
    if standalone:
        for date in sorted(set(r["date"] for r in standalone)):
            num=sum(r["date"]==date for r in standalone)
            parts.append(f'<tr><td>{md(date)} 学習</td><td>日付付きの学習ノート</td><td>{num}</td></tr>')
    parts.append('</tbody></table><h3>原文と補足の扱い</h3><p class="small">一覧の原文は、文法見出し・短い語句・添削前後の記録を含みます。保存済みメモに「補足」「推定」「原文どおり」などの注記がある場合は、その区別を残しています。要点の表、練習問題、解答の説明は、この冊子のための復習用の編集です。教材中の個人的な例文や見解を、一般的事実として保証するものではありません。</p>')
    parts.append(f'<p class="small">読み取り元：data/notes.json、data/phrases.json、data/note_batches.json<br>保存時点：{H(SNAP[:12])} ／ 作成日：2026年12月3日<br><a href="{CFG["site"]}">Speak Studio を開く</a>　｜　<a href="https://github.com/infopeach2012-jpg/peach-english/tree/{SNAP}/data">元データを確認する</a></p></section></body></html>')
    return ''.join(parts),required

def upload_review_blob(path):
    token=os.environ.get("GITHUB_TOKEN")
    if not token: return None
    repo=os.environ["GITHUB_REPOSITORY"]
    data=json.dumps({"content":"data:image/png;base64,"+base64.b64encode(path.read_bytes()).decode(),"encoding":"utf-8"}).encode()
    req=urllib.request.Request(f"https://api.github.com/repos/{repo}/git/blobs",data=data,headers={"Authorization":f"Bearer {token}","Accept":"application/vnd.github+json","Content-Type":"application/json","X-GitHub-Api-Version":"2022-11-28"})
    with urllib.request.urlopen(req,timeout=60) as response:
        return json.load(response)["sha"]

def check_pdf(path, m, entries, required):
    doc=fitz.open(path)
    assert len(doc)>5
    assert all(len(p.get_text(clip=fitz.Rect(0,48,p.rect.width,p.rect.height-48)).strip())>20 for p in doc), "Blank body page"
    text="\n".join(p.get_text(sort=True) for p in doc)
    compact=norm(text)
    assert "\ufffd" not in text, "Replacement glyph"
    # Exact text coverage, ignoring line wrapping and discretionary hyphens.
    missing=[s for s in required if norm(s) not in compact]
    if missing:
        (WORK/f'{m["month"]}-missing.json').write_text(json.dumps(missing,ensure_ascii=False,indent=2))
        raise AssertionError(f"Missing source text in {path.name}: {len(missing)}, first={missing[0]!r}")
    expected=set(k["key"] for k in entries)
    for key in expected: assert re.search(rf"\b{key}\b",text),key
    fonts={}
    boundary=[]
    for i,p in enumerate(doc):
        for f in p.get_fonts(full=True): fonts[f[0]]=f
        for b in p.get_text("dict")["blocks"]:
            for line in b.get("lines",[]):
                for span in line["spans"]:
                    if not span["text"].strip():continue
                    x0,y0,x1,y1=span["bbox"]
                    if x0<-0.5 or x1>p.rect.width+0.5 or y0<-0.5 or y1>p.rect.height+0.5:
                        boundary.append([i+1,span["text"],span["bbox"]])
    assert not boundary,boundary[:5]
    embedded=[]
    for xref,f in fonts.items():
        name,ext,typ,data=doc.extract_font(xref)
        assert data, f"Unembedded font {name}"
        embedded.append(name)
    links=sum(len(p.get_links()) for p in doc)
    assert links >= len(m["chapters"])+4, "Missing navigation links"
    assert all(0 <= link["page"] < len(doc) for p in doc for link in p.get_links() if link["kind"] == fitz.LINK_GOTO), "Broken internal link"
    toc=doc.get_toc()
    assert len(toc)>=len(m["chapters"])+5
    # Render one overview sheet of every page and selected readable single pages.
    page_images=[]
    for p in doc:
        pix=p.get_pixmap(matrix=fitz.Matrix(.36,.36),alpha=False)
        page_images.append(Image.frombytes("RGB",[pix.width,pix.height],pix.samples))
    w,h=page_images[0].size; cols=5; rows=(len(page_images)+cols-1)//cols
    sheet=Image.new("RGB",(cols*(w+12)+12,rows*(h+25)+12),"#d9e1e2")
    draw=ImageDraw.Draw(sheet)
    for i,im in enumerate(page_images):
        x=12+(i%cols)*(w+12);y=12+(i//cols)*(h+25)
        sheet.paste(im,(x,y));draw.text((x,y+h+3),str(i+1),fill="#203941")
    all_path=WORK/f'{m["month"]}-all-pages.png';sheet.save(all_path)
    review=[{"kind":"all-pages","path":str(all_path.relative_to(ROOT)),"blob":upload_review_blob(all_path)}]
    chosen={0,2}
    for _,title,page in toc:
        if title.startswith(("前置詞","解答","英文・和訳")): chosen.add(page-1)
    appendix_page=next(page for _,title,page in toc if title=="英文・和訳・メモの全件一覧")
    chosen.add((appendix_page+len(doc))//2-1)
    for i in sorted(chosen):
        pix=doc[i].get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False)
        pth=WORK/f'{m["month"]}-page-{i+1:02}.png';pix.save(pth)
        review.append({"kind":"page","page":i+1,"path":str(pth.relative_to(ROOT)),"blob":upload_review_blob(pth)})
    return {
      "month":m["month"],"file":str(path.relative_to(ROOT)),"pages":len(doc),"bytes":path.stat().st_size,"sha256":digest(path.read_bytes()),
      "entry_count":len(entries),"required_text_fragments":len(required),"all_source_text_present":True,
      "all_fonts_embedded":True,"fonts":embedded,"text_within_page_bounds":True,"links":links,"outline":toc,"review_images":review
    }

def main():
    report={"snapshot":SNAP,"created":CFG["created"],"sources":{p:digest(v) for p,v in raw_sources.items()},"books":[]}
    for m in CFG["months"]:
        entries,bs=collect(m["month"])
        assert len(entries)==m["count"],(m["month"],len(entries),m["count"])
        assert len(set(r["key"] for r in entries))==len(entries)
        allowed=set(r["key"] for r in entries)
        for c in m["chapters"]:
            assert set(c["refs"])<=allowed
            for b in c["blocks"]:
                if b["type"]=="examples": assert set(b["keys"])<=allowed
        for e in m["exercises"]:assert set(e["refs"])<=allowed
        html_text,required=build_html(m,entries,bs)
        html_path=WORK/f'{m["month"]}-review.html';html_path.write_text(html_text)
        pdf_path=OUT/f'{m["month"]}-review.pdf'
        HTML(string=html_text,base_url=str(ROOT)).write_pdf(pdf_path,pdf_tags=True)
        audit=check_pdf(pdf_path,m,entries,required)
        audit["batch_occurrences"]=sum(len(b["items"]) for b in bs)
        audit["keys"]=[r["key"] for r in entries]
        report["books"].append(audit)
        print(json.dumps({k:audit[k] for k in ["month","pages","bytes","entry_count","required_text_fragments","sha256"]}),flush=True)
    index={"created":CFG["created"],"snapshot":SNAP,"scope_note":CFG.get("scope_note",""),
           "books":[{k:b[k] for k in ["month","file","pages","bytes","sha256","entry_count"]} for b in report["books"]]}
    (OUT/"review-index.json").write_text(json.dumps(index,ensure_ascii=False,indent=2)+"\n")
    zip_path=OUT/"english-study-reviews-01-11.zip"
    readme="英語学習まとめ 1月〜11月\n\n"+CFG.get("scope_note","")+"\n\n各PDFは、要点・確認問題と解答・英文と和訳の全件一覧で構成しています。\n"
    for b in report["books"]:
        readme+=f'\n{b["month"]}  {b["pages"]}ページ / {b["entry_count"]}項目 / {Path(b["file"]).name}'
    with zipfile.ZipFile(zip_path,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for b in report["books"]:archive.write(ROOT/b["file"],arcname=Path(b["file"]).name)
        archive.writestr("はじめに.txt",readme)
    with zipfile.ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert len([n for n in archive.namelist() if n.endswith(".pdf")])==len(report["books"])
    report["bundle"]={"file":str(zip_path.relative_to(ROOT)),"bytes":zip_path.stat().st_size,"sha256":digest(zip_path.read_bytes()),"pdf_count":len(report["books"])}
    (WORK/"audit.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print("ALL PDF AND ZIP CHECKS PASSED",flush=True)

if __name__=="__main__":main()
