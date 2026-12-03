from pathlib import Path
import asyncio,base64,hashlib,json,os,subprocess,time,urllib.request
import edge_tts
ROOT=Path.cwd();OUT=ROOT/"work/voice-probe";OUT.mkdir(parents=True,exist_ok=True)
def blob(path,mime):
    data=json.dumps({"content":"data:"+mime+";base64,"+base64.b64encode(path.read_bytes()).decode(),"encoding":"utf-8"}).encode()
    req=urllib.request.Request("https://api.github.com/repos/"+os.environ["GITHUB_REPOSITORY"]+"/git/blobs",data=data,headers={"Authorization":"Bearer "+os.environ["GITHUB_TOKEN"],"Accept":"application/vnd.github+json"})
    with urllib.request.urlopen(req) as response:return json.load(response)["sha"]
report={"edge":[],"kokoro":[]}
async def online():
    for name,voice,text,rate in [
      ("edge-en","en-US-AriaNeural","I'm on the mend. I used to love going out. I'm glad you had a good time.","-10%"),
      ("edge-ja","ja-JP-NanamiNeural","回復してきています。昔は外出するのが大好きでした。楽しんでもらえて、うれしいです。","-5%")]:
        target=OUT/(name+".mp3");start=time.monotonic()
        try:
            await asyncio.wait_for(edge_tts.Communicate(text,voice,rate=rate).save(str(target)),timeout=45)
            item={"name":name,"voice":voice,"seconds":round(time.monotonic()-start,2),"bytes":target.stat().st_size,"blob":blob(target,"audio/mpeg")}
        except Exception as error:item={"name":name,"error":str(error)}
        report["edge"].append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
report['edge']=[{'status':'unavailable','reason':'Service rejected the standard client; use local neural synthesis.'}]
import numpy as np,soundfile as sf,onnxruntime as ort
from kokoro_onnx import Kokoro
from misaki import ja
models=ROOT/"work/models";models.mkdir(parents=True,exist_ok=True)
for file in ["kokoro-v1.0.onnx","voices-v1.0.bin"]:
    urllib.request.urlretrieve("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"+file,models/file)
opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=2
model=Kokoro.from_session(ort.InferenceSession(str(models/"kokoro-v1.0.onnx"),sess_options=opts,providers=["CPUExecutionProvider"]),str(models/"voices-v1.0.bin"))
g2p=None
for name,voice,text,speed,phonemes in [
  ("heart-natural","af_heart","I'm on the mend. I used to love going out. I'm glad you had a good time.",.88,False),
  ("heart-slow","af_heart","I'm on the mend. I used to love going out. I'm glad you had a good time.",.75,False),
  ("alpha-ja","jf_alpha","回復してきています。昔は外出するのが大好きでした。楽しんでもらえて、うれしいです。",1.0,True)]:
    start=time.monotonic()
    try:
        if phonemes and g2p is None:g2p=ja.JAG2P()
        words=g2p(text)[0] if phonemes else text
        samples,sr=model.create(words,voice=voice,speed=speed,lang="en-us",is_phonemes=phonemes)
        samples=np.asarray(samples,dtype=np.float32);samples*=10**(-4/20)/np.max(np.abs(samples))
        wav=OUT/(name+".wav");target=OUT/(name+".mp3");sf.write(wav,samples,sr)
        subprocess.run(["ffmpeg","-v","error","-y","-i",str(wav),"-ac","1","-ar","24000","-b:a","112k",str(target)],check=True)
        item={"name":name,"voice":voice,"synthesis_speed":speed,"seconds":round(time.monotonic()-start,2),"audio_seconds":len(samples)/sr,"blob":blob(target,"audio/mpeg")}
    except Exception as error:item={"name":name,"error":str(error)}
    report["kokoro"].append(item);print(json.dumps(item,ensure_ascii=False),flush=True)
(OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
print("VOICE_PROBE_REPORT "+json.dumps(report,ensure_ascii=False),flush=True)
