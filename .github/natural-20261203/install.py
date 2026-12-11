"""Install verified voice artifacts without changing any learning content."""
import hashlib,json,shutil,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"for_chatgpt"))
from audit_audio import ROOT,VARIANTS,source_texts
from generate_japanese_audio import source_translations
def sha(data):return hashlib.sha256(data).hexdigest()
inputs=ROOT/"work/natural-input"
old_en=json.loads((ROOT/"audio/audio_index.json").read_text())
old_ja=json.loads((ROOT/"audio/ja_index.json").read_text())
sources={"en":source_texts(),"ja":source_translations()}
seen={"en":{},"ja":{}};indexes={"en":{},"ja":{}};hashes={};durations={};shards={"en":set(),"ja":set()}
for path in sorted((inputs/"manifests").glob("*.json")):
    report=json.loads(path.read_text());lang=report["language"]
    expected_shards=16 if lang=="en" else 4
    assert report["shards"]==expected_shards and report["shard"] not in shards[lang]
    assert report["source_count"]==len(sources[lang])
    assert report["voice"]==("af_heart" if lang=="en" else "jf_alpha")
    shards[lang].add(report["shard"])
    for item in report["items"]:
        key=item["key"];assert key not in seen[lang]
        assert item["text_sha256"]==sha(sources[lang][key].encode()),key
        seen[lang][key]=item["text_sha256"]
        expected={key+suffix:rate for suffix,rate in (VARIANTS.items() if lang=="en" else [("",1)])}
        assert {v["key"]:v["speed"] for v in item["variants"]}==expected,key
        for part in item["variants"]:
            relative=part["file"];assert relative.startswith(("clips/" if lang=="en" else "ja/")+"natural-v1/")
            assert ".." not in relative
            file=inputs/"audio"/(relative+".mp3");assert sha(file.read_bytes())==part["sha256"],relative
            assert part["duration"]>0 and part["peak_dbfs"]<0,relative
            indexes[lang][part["key"]]=relative;hashes[relative]=part["sha256"];durations[part["key"]]=part["duration"]
for lang in sources:
    assert set(seen[lang])==set(sources[lang]),lang
    assert shards[lang]==set(range(16 if lang=="en" else 4)),lang
assert set(old_en)==set(indexes["en"]),"English keys must be preserved"
assert set(old_ja["clips"])==set(indexes["ja"]),"Japanese translation keys must be preserved"
actual={str(p.relative_to(inputs/"audio").with_suffix("")) for p in (inputs/"audio").rglob("*.mp3")}
assert actual==set(hashes),"Unexpected or missing artifact files"
ordering=[];short_variations=[]
for key in sources["en"]:
    ordered=sorted((rate,durations[key+suffix]) for suffix,rate in VARIANTS.items())
    for (rate_a,a),(rate_b,b) in zip(ordered,ordered[1:]):
        if a+.05<b:
            change={"key":key,"text":sources["en"][key],"rates":[rate_a,rate_b],"durations":[a,b]}
            # A one-syllable isolated word can vary by a few synthesis frames.
            if max(a,b)<1 and b-a<=.10:short_variations.append(change)
            else:ordering.append(change)
assert not ordering,ordering[:20]
(ROOT/"work/native-short-variations.json").write_text(json.dumps(short_variations,ensure_ascii=False,indent=2)+"\n")
print("Subsecond native prosody variations: "+json.dumps(short_variations,ensure_ascii=False))
# Only replace files referenced by the previous indexes; the complete set above is verified first.
for relative in hashes:
    source=inputs/"audio"/(relative+".mp3");dest=ROOT/"audio"/(relative+".mp3")
    dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest)
for relative in set(old_en.values())|set(old_ja["clips"].values()):
    assert isinstance(relative,str) and relative.startswith(("clips/","ja/")) and ".." not in relative
    if relative not in hashes:(ROOT/"audio"/(relative+".mp3")).unlink()
(ROOT/"audio/audio_index.json").write_text(json.dumps(indexes["en"],ensure_ascii=False,separators=(",",":"))+"\n")
ja={"version":2,"engine":"Kokoro v1.0 (kokoro-onnx 0.6.1)","voice":"jf_alpha","generated_on":"2026-12-03","clips":indexes["ja"]}
(ROOT/"audio/ja_index.json").write_text(json.dumps(ja,ensure_ascii=False,separators=(",",":"))+"\n")
profile={"version":1,"revision":"natural-v1","generated_on":"2026-12-03","model":"Kokoro v1.0","runtime":"kokoro-onnx 0.6.1",
         "english":{"voice":"af_heart","native_rates":[.6,.75,1,1.25,1.5],"utterances":len(sources["en"]),"files":len(indexes["en"])},
         "japanese":{"voice":"jf_alpha","pronunciation":"Misaki JAG2P 0.9.4 / UniDic","native_rate":1,"utterances":len(sources["ja"]),"files":len(indexes["ja"])},
         "encoding":{"format":"MP3","sample_rate":24000,"channels":1,"bitrate_kbps":96,"synthesis_peak_dbfs":-4},
         "file_hashes_sha256":sha(json.dumps(hashes,sort_keys=True,separators=(",",":")).encode())}
(ROOT/"audio/natural-profile.json").write_text(json.dumps(profile,ensure_ascii=False,indent=2)+"\n")
(ROOT/"work/natural-file-hashes.json").write_text(json.dumps(hashes,sort_keys=True,indent=2)+"\n")
print(json.dumps(profile,ensure_ascii=False))
