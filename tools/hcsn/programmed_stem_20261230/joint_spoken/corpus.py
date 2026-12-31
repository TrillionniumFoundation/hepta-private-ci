"""Fixed public archives and deterministic partitions. Never use names as model inputs."""
from pathlib import Path
from hashlib import sha1
from zipfile import ZipFile
import json
import numpy as np
from waveform import pin,need,from_wave
from features import acoustic

FSDD='26eb9aaf76e81b692f806f9140c2d2777410d7a1'
AUDIO='630d7dab4c040882834de6fa21baf9a60372accd'
ARCHIVE='https://codeload.github.com/Jakobovski/free-spoken-digit-dataset/zip/26eb9aaf76e81b692f806f9140c2d2777410d7a1'
INVENTORY='https://api.github.com/repos/Jakobovski/free-spoken-digit-dataset/git/trees/'+FSDD+'?recursive=1'
PIN='cf6e68356990cf1660186f1e1b4047caf5ce15a0551d8669ea46fcfe914bb997'


def git_object(b):
    return sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()


def keys(role):
    groups=acoustic.audio_cell.SPEAKERS
    ids=groups['fit']+groups['validation']+groups['test']
    if role=='trial':
        return [(j,d,i) for j in range(4) for i in range(5,50) for d in range(10)]
    if role=='same':
        return [(j,d,i) for j in range(4) for i in range(5) for d in range(10)]
    if role=='held':
        return [(j,d,i) for j in range(4,6) for i in range(50) for d in range(10)]
    if role=='history':
        return [(ids.index(s),int(d),int(index)) for d,s,index in
                (n.removesuffix('.wav').split('_') for n in acoustic.audio_cell.names_for('test'))]
    raise ValueError('split')


def names(role):
    s=acoustic.audio_cell.SPEAKERS
    voices=s['fit']+s['validation']+s['test']
    return [f'{d}_{voices[j]}_{i}.wav' for j,d,i in keys(role)]


def inventory(raw):
    records={m['path'].split('/')[1]:m['sha'] for m in raw['tree']
             if m['path'].startswith('recordings/') and m['path'].endswith('.wav')}
    need(pin(json.dumps(records,sort_keys=True).encode())==PIN)
    return records


def fetch(folder,role):
    folder=Path(folder)
    pins=json.loads((folder/'pins.json').read_bytes())
    need(pin(json.dumps(pins,sort_keys=True).encode())==PIN)
    with ZipFile(folder/'source.zip') as file:
        items={m.filename.split('/')[-1]:m for m in file.infolist()
               if '/recordings/' in m.filename and m.filename.endswith('.wav')}
        need(len(items)==3000)
        rows=[]
        for name in names(role):
            entry=items[name]
            need(44<=entry.file_size<50000)
            b=file.read(entry)
            need(git_object(b)==pins[name])
            rows.append(from_wave(b))
    return rows


def labels(role):
    group,d,index=zip(*keys(role))
    return np.array(group),np.array(d),np.array(index)


def external():
    return [f'{speaker:02d}/{digit}_{speaker:02d}_0.wav' for speaker in range(1,60,5) for digit in range(10)]
