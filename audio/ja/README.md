# Japanese lesson recordings

Current voice: **Kokoro v1.0 / jf_alpha**, generated with kokoro-onnx 0.6.1,
Misaki JAG2P 0.9.4 and the UniDic pronunciation dictionary.
The text is the stored Japanese translation. Files are synthetic speech,
24 kHz mono MP3 at 96 kbps, normalized to -4 dBFS before encoding.
They are stored under `natural-v1/`; the mapping remains `audio/ja_index.json`.
Use `python for_chatgpt/generate_japanese_audio.py` to append and audit recordings.

Model: https://huggingface.co/hexgrad/Kokoro-82M (Apache-2.0).
ONNX runtime wrapper: https://github.com/thewh1teagle/kokoro-onnx (MIT).
Pronunciation: https://github.com/hexgrad/misaki (Apache-2.0).
UniDic: https://clrd.ninjal.ac.jp/unidic/ (dictionary distribution licenses apply).

Before v65 these files used Open JTalk and MMDAgent Mei normal.
Historical recordings retain their original attribution in Git history:
Mei voice, MMDAgent Project Team, CC BY 3.0,
https://creativecommons.org/licenses/by/3.0/ .
