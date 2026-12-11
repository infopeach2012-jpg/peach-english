import hashlib,json,subprocess
from pathlib import Path
root=Path.cwd()
en=json.loads((root/"work/audio-audit-full.json").read_text())
ja=json.loads((root/"work/japanese-audio-audit.json").read_text())
assert not en["problems"] and not ja["problems"]
assert not en["edge_warnings"] and en["sample_rates"]==[24000]
profile=json.loads((root/"audio/natural-profile.json").read_text())
files=[root/p for p in subprocess.check_output(["git","ls-files","-z"]).decode().split("\0") if p]
old_missing=[p for p in files if not p.exists()]
assert all(p.suffix==".mp3" and "/audio/" in str(p) for p in old_missing),[str(p) for p in old_missing if p.suffix!=".mp3"]
allsite=[p for p in files if p.is_file()]+[p for p in (root/"audio/clips/natural-v1").glob("*.mp3")]+[p for p in (root/"audio/ja/natural-v1").glob("*.mp3")]
size=sum(p.stat().st_size for p in set(allsite))
assert size<950_000_000,("Published files too large",size)
warnings=en["duration_warnings"]
result={"generated_on":"2026-12-03","validated_on":"2026-12-11","version":"v65","profile":profile,
        "english":{k:v for k,v in en.items() if k not in ["metrics","duration_warnings"]},
        "japanese":ja,"duration_warning_count":len(warnings),"duration_warnings":warnings,
        "published_bytes_estimate":size,
        "subsecond_native_variations":json.loads((root/"work/native-short-variations.json").read_text()),
        "validation":{"source_text_sha256":"Every source text matched its generation manifest",
                      "stable_keys":"English and Japanese key sets exactly preserved",
                      "native_speed_order":"All five English rates checked; up to 100 ms prosody variation allowed for files shorter than one second",
                      "all_files":"Every file decoded; mono 24 kHz, non-silent and no clipping",
                      "listening":"Not a human listening review of all files"}}
target=root/"docs/audio-audit/2026-12-03-natural.json";target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k not in ["duration_warnings"]},ensure_ascii=False))

print("DURATION_WARNINGS="+json.dumps(warnings,ensure_ascii=False),flush=True)
