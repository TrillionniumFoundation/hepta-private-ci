"""Generate a synthetic phrase at a time. Constrained local FFmpeg input only."""
from hashlib import sha256
import re
import subprocess
import numpy as np
from acoustic import DIGITS,SITES,VOCAB

REGISTER=('rms','slt')
UNSEEN=('awb','kal16')
BODIES='00 11 16 61 69 96 24 42 80 08 365 563 179 971 707 313 269 962 551 443'.split()
TAILS='6 9 0 1 2 8 69 96 04 40 77 33'.split()
NOVEL=[tuple(map(int,b)) for b in BODIES]+[(10+i%6,*map(int,b)) for i,b in enumerate(TAILS)]
OUTSIDE=('won','too','for','ate','won too','for ate','six cats','please help','turn left',
         'new road','falling snow','clear','stop','amber tree','north wind','old pine')
CONTROL=('one','two','four','eight','one two','four eight')


def text(labels):
    return ' '.join(VOCAB[i] for i in labels)


def synth(voice,phrase):
    if voice not in REGISTER+UNSEEN or not re.fullmatch('[a-z]+(?: [a-z]+){0,4}',phrase):
        raise ValueError('only short private synthetic prompts')
    args=['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-cpucount','1',
          '-threads','1','-filter_threads','1','-filter_complex_threads','1',
          '-f','lavfi','-i','flite=text='+phrase+':voice='+voice,
          '-ac','1','-ar','8000','-threads','1','-f','s16le','pipe:1']
    raw=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,
                       check=True,timeout=10).stdout
    wave=np.frombuffer(raw,'<i2')
    assert 480<=len(wave)<=48000
    return wave


def enrollment():
    return [synth(v,k) for v in REGISTER for k in VOCAB]


def noise(wave,db,seed):
    x=wave.astype('f8')
    z=np.random.default_rng(seed).normal(size=len(x))
    y=x+z*(np.linalg.norm(x)/np.linalg.norm(z))*10**(-db/20)
    return np.rint(y).clip(-32768,32767).astype('<i2')


def stamp(values):
    h=sha256()
    for item in values:
        h.update(len(item).to_bytes(4,'little'))
        h.update(item.tobytes())
    return h.hexdigest()
