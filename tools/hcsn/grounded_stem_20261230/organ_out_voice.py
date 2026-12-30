"""Deterministic eSpeak NG calls in a fresh, synchronous, in-memory process. No playback."""
import ctypes as c
import os
from pathlib import Path
import subprocess
import sys

RATE=22050


def speak(language,text):
    proc=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),language],
                        input=text.encode('utf8'),capture_output=True,check=True,timeout=15)
    pcm=proc.stdout
    if len(pcm)%2 or not 2*RATE<len(pcm)<30*RATE:
        raise ValueError('unsupported speech length')
    return pcm


def synthesize(language,text):
    if language not in ('cmn','en-us','es') or not 0<len(text)<512 or b'\x00' in text:
        raise ValueError('speech source')
    root=Path(os.environ['ORGAN_OUT_TTS']).resolve()
    lib=c.CDLL(str(root/'libespeak-ng.so'))
    if sys.byteorder!='little' or lib.espeak_Initialize(2,0,os.fsencode(root),0x8000)!=RATE:
        raise RuntimeError('synchronous speech unavailable')
    blocks=[]
    cb=c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.c_void_p)
    @cb
    def receive(wave,n,events):
        if n>0:
            blocks.append(c.string_at(wave,2*n))
        return 0
    lib.espeak_SetSynthCallback(receive)
    if lib.espeak_SetVoiceByName(language.encode()) or lib.espeak_Synth(text,len(text)+1,0,1,0,1,None,None):
        raise RuntimeError('speech rendering failed')
    return b''.join(blocks)


if __name__=='__main__':
    sys.stdout.buffer.write(synthesize(sys.argv[1],sys.stdin.buffer.read(512)))
