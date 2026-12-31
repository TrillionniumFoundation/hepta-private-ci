"""Reference heads and offline stock synthesizer. No baseline PCM enters the new head."""
from ctypes import CDLL, POINTER, CFUNCTYPE, c_char_p, c_int, c_int16, c_size_t, c_uint, c_void_p, string_at
from pathlib import Path
import sys
import numpy as np
from projection import RATE

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent/'joint_voice_transfer')]
from flow import model
from synth import load_page
from scope import Full,Listener


class Earlier:
    def __init__(self,page,kind):
        self.engine=model(load_page(page),kind)

    def __call__(self,line):
        return self.engine.render(line)


class Stock:
    """eSpeak NG in synchronous retrieval mode. Never open an audio sink."""
    def __init__(self):
        import scipy.signal
        self.resample=scipy.signal.resample_poly
        self.lib=m=CDLL('libespeak-ng.so.1')
        self.rate=m.espeak_Initialize(2,0,None,0)
        if self.rate<8000 or m.espeak_SetVoiceByName(b'en-us')!=0:
            raise RuntimeError('speech library unavailable')
        m.espeak_Synth.argtypes=[c_char_p,c_size_t,c_uint,c_int,c_uint,c_uint,c_void_p,c_void_p]
        callback=CFUNCTYPE(c_int,POINTER(c_int16),c_int,c_void_p)
        self.buffer=[]
        def collect(x,n,events):
            if n and x:self.buffer.append(string_at(x,n*2))
            return 0
        self.callback=callback(collect)
        m.espeak_SetSynthCallback(self.callback)

    def __call__(self,line):
        self.buffer.clear()
        source=line.encode('ascii')
        if self.lib.espeak_Synth(source,len(source)+1,0,1,0,1,None,None)!=0 or not self.buffer:
            raise RuntimeError('stock output error')
        raw=np.frombuffer(b''.join(self.buffer),'<i2').astype('f8')
        y=self.resample(raw,RATE,self.rate)
        return np.rint(y).clip(-32768,32767).astype('<i2')

    def close(self):
        self.lib.espeak_Terminate()
