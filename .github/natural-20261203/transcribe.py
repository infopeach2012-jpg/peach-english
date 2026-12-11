import json,sys,subprocess
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from pathlib import Path
sys.path.insert(0,"for_chatgpt")
from audit_audio import source_texts
from faster_whisper import WhisperModel
en=json.loads(Path("audio/audio_index.json").read_text());ja=json.loads(Path("audio/ja_index.json").read_text())["clips"]
texts=source_texts()
wanted=["I used to love going out.","I'm glad you had a good time.","We hate getting stuck in traffic.","I'm on the mend."]
samples=[]
for target in wanted:
    key=next((k for k,v in texts.items() if v.lower()==target.lower()),None)
    if key:samples.append({"language":"en","key":key+"@slow","reference":texts[key],"file":en[key+"@slow"]})
for target in ["昔は外出するのが大好きでした。","回復してきています。","私たちは渋滞に巻き込まれるのが嫌いです。"]:
    if target.lower() in ja:samples.append({"language":"ja","reference":target,"file":ja[target.lower()]})
if not any(s["language"]=="ja" for s in samples):
    text=next(iter(ja));samples.append({"language":"ja","reference":text,"file":ja[text]})
warnings=json.loads(Path("work/audio-audit-full.json").read_text())["duration_warnings"]
for warning in sorted(warnings,key=lambda w:abs(w["error"])/w["expected"],reverse=True)[:6]:
    key=warning["key"];text=texts[key.split("@")[0]]
    samples.append({"language":"en","key":key,"reference":text,"file":en[key]})
model=WhisperModel("small",device="cpu",compute_type="int8",cpu_threads=3)
for sample in samples:
    pcm,sr=sf.read("audio/"+sample["file"]+".mp3",dtype="float32")
    assert sr==24000 and pcm.ndim==1
    samples16=resample_poly(pcm,2,3).astype(np.float32)
    segments,info=model.transcribe(samples16,language=sample["language"],beam_size=5,condition_on_previous_text=False)
    sample["transcript"]="".join(s.text for s in segments).strip()
    print(json.dumps(sample,ensure_ascii=False),flush=True)
Path("work/natural-asr.json").write_text(json.dumps(samples,ensure_ascii=False,indent=2)+"\n")
