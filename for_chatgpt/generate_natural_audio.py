"""Natural lesson recordings: Kokoro v1.0 af_heart / jf_alpha.
English speeds are synthesized independently; no tempo stretching is used.
Requires kokoro-onnx==0.6.1, misaki[ja]==0.9.4, UniDic, FFmpeg.
"""
import argparse,hashlib,json,re,subprocess,tempfile,time,urllib.request
from pathlib import Path
import numpy as np
import soundfile as sf
import onnxruntime as ort
from kokoro_onnx import Kokoro
from audit_audio import ROOT,VARIANTS,source_texts
from generate_japanese_audio import source_translations
PREFIX="natural-v1"
def digest(value):return hashlib.sha256(value).hexdigest()
def setup(model_dir):
    model_dir.mkdir(parents=True,exist_ok=True)
    for file in ["kokoro-v1.0.onnx","voices-v1.0.bin"]:
        target=model_dir/file
        if not target.exists():
            temporary=target.with_suffix(target.suffix+".download")
            urllib.request.urlretrieve("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"+file,temporary)
            temporary.replace(target)
    options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
    return Kokoro.from_session(ort.InferenceSession(str(model_dir/"kokoro-v1.0.onnx"),sess_options=options,providers=["CPUExecutionProvider"]),str(model_dir/"voices-v1.0.bin"))
def run(language,model_dir,output,shard=0,shards=1):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    texts=source_texts() if language=="en" else source_translations()
    items=[item for i,item in enumerate(sorted(texts.items())) if i%shards==shard]
    pronunciation_path=ROOT/"data/audio_pronunciations.json"
    overrides=json.loads(pronunciation_path.read_text()) if language=="en" and pronunciation_path.exists() else {}
    model=setup(Path(model_dir));g2p=None
    if language=="ja":
        from misaki.ja import JAG2P
        g2p=JAG2P()
    voice="af_heart" if language=="en" else "jf_alpha"
    report={"language":language,"voice":voice,"shard":shard,"shards":shards,"source_count":len(texts),"items":[]}
    started=time.monotonic()
    for i,(key,text) in enumerate(items,1):
        spoken=text
        if key in overrides:
            entry=overrides[key]
            if entry.get("source")!=text or not str(entry.get("spoken","")).strip():
                raise ValueError("Stale or empty pronunciation override: "+key)
            spoken=entry["spoken"]
        phonemes=g2p(text)[0] if g2p else None
        if g2p and not phonemes.strip():raise ValueError("Empty pronunciation: "+repr(text))
        variants=[]
        for suffix,speed in (VARIANTS.items() if language=="en" else [("",1.0)]):
            stem=key+suffix.replace("@","_") if language=="en" else digest(key.encode())[:24]
            relative=("clips/" if language=="en" else "ja/")+PREFIX+"/"+stem
            target=output/"audio"/(relative+".mp3");target.parent.mkdir(parents=True,exist_ok=True)
            if not target.exists():
                samples,sr=model.create(phonemes if g2p else spoken,voice=voice,speed=speed,lang="en-us",is_phonemes=bool(g2p))
                samples=np.asarray(samples,dtype=np.float32)
                if len(samples)<200 or not np.isfinite(samples).all() or np.max(np.abs(samples))<.00001:raise ValueError("Invalid synthesis: "+key)
                samples*=10**(-4/20)/float(np.max(np.abs(samples)))
                fade=min(int(sr*.008),len(samples)//4)
                samples[:fade]*=np.linspace(0,1,fade);samples[-fade:]*=np.linspace(1,0,fade)
                samples=np.pad(samples,(int(sr*.035),int(sr*.07)))
                with tempfile.TemporaryDirectory(dir=target.parent) as temp:
                    wav=Path(temp)/"voice.wav";encoded=Path(temp)/"voice.mp3";sf.write(wav,samples,sr)
                    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-threads","1","-i",str(wav),"-filter_threads","1","-ac","1","-ar","24000","-c:a","libmp3lame","-b:a","96k",str(encoded)],check=True)
                    encoded.replace(target)
            decoded,sr=sf.read(target,dtype="float32")
            peak=float(np.max(np.abs(decoded)));rms=float(np.sqrt(np.mean(decoded*decoded)))
            assert sr==24000 and decoded.ndim==1 and np.isfinite(decoded).all() and .00001<rms and peak<.999,(key,suffix)
            variants.append({"key":key+suffix,"file":relative,"speed":speed,"sha256":digest(target.read_bytes()),"duration":len(decoded)/sr,"peak_dbfs":float(20*np.log10(peak))})
        report["items"].append({"key":key,"text_sha256":digest(text.encode()),"synthesis_text":spoken,"variants":variants})
        if i%20==0 or i==len(items):print(json.dumps({"language":language,"shard":shard,"complete":i,"total":len(items),"seconds":round(time.monotonic()-started)},ensure_ascii=False),flush=True)
    directory=output/"manifests";directory.mkdir(exist_ok=True)
    (directory/f"{language}-{shard}.json").write_text(json.dumps(report,ensure_ascii=False,separators=(",",":"))+"\n")
    return report
def install_missing(language,model_dir):
    # Daily additions keep every existing recording and stable audio key.
    index_path=ROOT/"audio"/("audio_index.json" if language=="en" else "ja_index.json")
    source=source_texts() if language=="en" else source_translations()
    index=json.loads(index_path.read_text())
    clips=index if language=="en" else index["clips"]
    pending=[key for key in source if any(key+suffix not in clips or not (ROOT/"audio"/(clips[key+suffix]+".mp3")).exists() for suffix in (VARIANTS if language=="en" else [""]))]
    if not pending:print("All natural voice recordings are present.");return
    # Restrict the source iterator without changing the stored learning content.
    original=source_texts if language=="en" else source_translations
    globals()["source_texts" if language=="en" else "source_translations"]=lambda:{k:source[k] for k in pending}
    try:
        with tempfile.TemporaryDirectory(prefix="natural-",dir=ROOT/"work") as temporary:
            report=run(language,model_dir,Path(temporary))
            for item in report["items"]:
                for part in item["variants"]:
                    old=clips.get(part["key"])
                    if old and (ROOT/"audio"/(old+".mp3")).exists():continue
                    src=Path(temporary)/"audio"/(part["file"]+".mp3");dst=ROOT/"audio"/(part["file"]+".mp3")
                    dst.parent.mkdir(parents=True,exist_ok=True);src.replace(dst);clips[part["key"]]=part["file"]
    finally:globals()["source_texts" if language=="en" else "source_translations"]=original
    index_path.write_text(json.dumps(index,ensure_ascii=False,separators=(",",":"))+"\n")
if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--language",choices=["en","ja"],required=True)
    parser.add_argument("--model-dir",type=Path,default=ROOT/"work/models");parser.add_argument("--output",type=Path)
    parser.add_argument("--shard",type=int,default=0);parser.add_argument("--shards",type=int,default=1)
    args=parser.parse_args()
    if args.output:run(args.language,args.model_dir,args.output,args.shard,args.shards)
    else:
        (ROOT/"work").mkdir(exist_ok=True);install_missing(args.language,args.model_dir)
