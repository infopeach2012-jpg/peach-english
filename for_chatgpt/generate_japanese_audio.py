"""Build/audit Japanese translations for media playback without device TTS.

Requires kokoro-onnx==0.6.1, misaki[ja]==0.9.4, UniDic and FFmpeg.
Japanese: Kokoro v1.0 / jf_alpha, 24 kHz mono MP3, 96 kbps, peak -4 dBFS.
Existing content-addressed recordings are preserved; failures never create silence.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from audit_audio import ROOT, scan

INDEX = ROOT / 'audio/ja_index.json'


def normalize(text):
    # Match Speech.normText; preserve the original capitalization for synthesis.
    return re.sub(r'\s+', ' ', str(text or '')).strip().lower()


def source_translations():
    read = lambda name: json.loads((ROOT / 'data' / name).read_text())
    texts = {}
    def add(text):
        if normalize(text): texts.setdefault(normalize(text), text.strip())
    for name in ['phrases.json', 'notes.json', 'reading.json', 'speeches.json']:
        for row in read(name):
            add(row.get('ja', ''))
            if name in ['reading.json', 'speeches.json']:
                # Covers both paired sentences and paragraph fallback in ListenView.
                for text in re.findall(r'[^。！？!?]+[。！？!?]*', row['ja']): add(text)
    for row in read('dialogues.json'):
        add(row['aJa']); add(row['bJa'])
    for batch in read('note_batches.json'):
        for item in batch['items']: add(item.get('ja', ''))
    for course in read('patterns.json'):
        for item in course['items']: add(item.get('ja', ''))
    return texts


def save(index):
    temp = INDEX.with_suffix('.tmp.json')
    temp.write_text(json.dumps(index, ensure_ascii=False, separators=(',', ':')) + '\n')
    temp.replace(INDEX)


def audit(texts, index, report):
    clips = index['clips']; problems = []
    for text in texts:
        if text not in clips: problems.append({'missing_translation': text})
    files = sorted(set(clips.values())); metrics = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        tasks = {pool.submit(scan, file): file for file in files}
        for task in concurrent.futures.as_completed(tasks):
            try:
                value = task.result(); metrics.append(value)
                if value['sample_rate'] != 24000: problems.append({'sample_rate': value['file']})
                if value['edge_peak'] > .01: problems.append({'edge_peak': value['file']})
            except Exception as e: problems.append({'file': tasks[task], 'error': str(e)})
    actual = {str(p.relative_to(ROOT / 'audio').with_suffix('')) for p in (ROOT / 'audio/ja').rglob('*.mp3')}
    for file in sorted(actual - set(files)): problems.append({'unindexed_file': file})
    result = {'engine': index['engine'], 'voice': index['voice'], 'generated_on': index['generated_on'],
              'source_translations': len(texts), 'index_count': len(clips), 'file_count': len(files),
              'decoded_files': len(metrics), 'problems': problems,
              'duration_seconds': round(sum(m['duration'] for m in metrics), 2),
              'peak_dbfs_max': max((m['peak_dbfs'] for m in metrics), default=None),
              'sample_rates': sorted({m['sample_rate'] for m in metrics})}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if problems: raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=2, help='Compatibility option; generation uses one model process')
    ap.add_argument('--model-dir', type=Path, default=ROOT / 'work/models')
    ap.add_argument('--audit-only', action='store_true')
    ap.add_argument('--report', type=Path, default=ROOT / 'work/japanese-audio-audit.json')
    args = ap.parse_args()
    texts = source_translations()
    if not INDEX.exists():
        save({'version':2,'engine':'Kokoro v1.0 (kokoro-onnx 0.6.1)','voice':'jf_alpha',
              'generated_on':datetime.date.today().isoformat(),'clips':{}})
    if not args.audit_only:
        # Lazy import avoids a cycle: the generator uses source_translations.
        from generate_natural_audio import install_missing
        (ROOT / 'work').mkdir(exist_ok=True)
        install_missing('ja', args.model_dir)
    index = json.loads(INDEX.read_text())
    audit(texts, index, args.report)


if __name__ == '__main__':
    main()
