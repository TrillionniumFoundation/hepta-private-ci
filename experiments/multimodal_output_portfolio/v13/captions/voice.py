"""Synthesize candidate narration, transcode at two rates and score the decoded audio."""
import argparse
import collections
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tempfile

import av
import numpy as np


def lexical(s):
    return re.findall('[a-z0-9]+',s.lower())


def overlap(s, t):
    a,b=map(lexical,(s,t))
    parts = collections.Counter(a) & collections.Counter(b)
    return round(2*sum(parts.values())/max(1,len(a)+len(b)),7)


def line(text):
    # Deliver at most one sentence, trim text cut off at the decoder length cap.
    first = re.split(r'[.!?\n]',text.strip())[0].strip()
    return ' '.join(first.split()[:16]).rstrip(" ,:;") or 'Scene'


def speak(text):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp)/'line.txt').write_text(line(text))
        return subprocess.check_output(['ffmpeg','-v','error','-nostdin','-threads','1',
              '-filter_threads','1','-f','lavfi','-i','flite=textfile=line.txt:voice=slt',
              '-ar','16000','-ac','1','-f','s16le','-'],cwd=tmp)


def audio(samples, level):
    buf=BytesIO()
    rate=16000
    with av.open(buf, mode='w',format='adts') as dst:
        a=dst.add_stream('aac', rate=rate)
        a.layout='mono'
        a.bit_rate=(8000,28000)[level]
        a.thread_count=1
        pcm=np.frombuffer(samples,dtype='<i2').astype('f')/32768.
        frame=av.AudioFrame.from_ndarray(pcm[None],format='fltp',layout='mono')
        frame.sample_rate=rate
        for packet in a.encode(frame):
            dst.mux(packet)
        for packet in a.encode(None):
            dst.mux(packet)
    data=buf.getvalue()
    with av.open(BytesIO(data),mode='r',format='aac') as src:
        arr=np.concatenate([f.to_ndarray().reshape(-1) for f in src.decode(audio=0)])
    assert np.isfinite(arr).all() and len(arr)>=len(pcm)
    return data,arr


def reader(model_path):
    from pywhispercpp.model import Model
    assert sha256(model_path.read_bytes()).hexdigest()==(
        '921e4cf8686fdd993dcd081a5da5b6c365bfde1162e72b08d75ac75289920b1f')
    m=Model(str(model_path), redirect_whispercpp_logs_to=None, language='en', n_threads=1,
            no_context=True, no_timestamps=True, temperature_inc=0.,print_progress=False,
            print_realtime=False)
    def rec(y):
        return ' '.join(t.text for t in m.transcribe(np.pad(y,(4000,8000)))).strip()
    return rec


def measure(text, rec):
    raw=speak(text)
    rows=[]
    for level in (0,1):
        data,y=audio(raw,level)
        transcript=rec(y)
        rows.append([len(data),overlap(line(text),transcript),sha256(data).hexdigest(),transcript])
    return rows


def run(root,model):
    rec=reader(model)
    path=root/'voice.jsonl'
    seen={json.loads(s)[0] for s in path.read_text().splitlines()} if path.exists() else set()
    with path.open('a') as out, (root/'captions.jsonl').open() as inp:
        for line_in in inp:
            part,vid,a,b=json.loads(line_in)
            if vid in seen:
                continue
            first=measure(a[0],rec)
            second=measure(b[0],rec) if line(a[0])!=line(b[0]) else first
            print(json.dumps([vid,first,second],separators=(',',':')),file=out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('model',type=Path)
    run(**vars(p.parse_args()))
