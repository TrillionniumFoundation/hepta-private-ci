"""Offline two-input receiver. No device access, persistence or authentication."""
from pathlib import Path
import json,sys,subprocess,math,struct,wave,threading
import numpy as np

HERE=Path(__file__).resolve().parent
INK=HERE.parent/'joint_ink'
VOICE=HERE.parent/'joint_spoken'
sys.path[:0]=[str(HERE),str(VOICE),str(INK),str(HERE.parent/'joint_handheld')]
from build import pack
from spoken import Spoken,decide,eligible
from waveform import from_wave,need,pin
from features import fields
from quadratic import infer,front


def gap(x):
    w=x.astype('f8')
    w-=w.mean()
    power=np.mean(w[:len(w)//80*80].reshape(-1,80)**2,axis=1)
    peak=power.max()
    active=np.r_[0,np.cumsum(power>=.02*peak)]
    quiet=power<=.001*peak
    if len(power)<14:return False
    streak=np.lib.stride_tricks.sliding_window_view(quiet,6).all(1)
    return bool(np.any(streak&(active[:-6]>=4)&((active[-1]-active[6:])>=4)))


def valid(path):
    need(type(path) is list and 0<len(path)<=128)
    total=0
    drawn=False
    for stroke in path:
        need(type(stroke) is list and len(stroke)>0)
        total+=len(stroke)
        need(total<=8192)
        for p in stroke:
            need(type(p) in (list,tuple) and len(p)==2)
            need(all(type(x) in (int,float) and math.isfinite(x) and abs(x)<=1e6 for x in p))
            drawn|=p[0]!=stroke[0][0] or p[1]!=stroke[0][1]
    need(drawn)


def joint(hand,voice,stop):
    return np.where((hand==voice)&~np.asarray(stop,dtype=bool),hand,-1)


class Receiver:
    def __init__(self,visual,speech):
        self.pen=pack(visual)['pen']
        self.ear=Spoken(speech)

    def pen_batch(self,paths,both=False):
        for p in paths:valid(p)
        packet=dict(physical=self.pen,both=both,paths=paths)
        data=subprocess.check_output(['node','ink.mjs'],cwd=HERE,timeout=300,
                     input=json.dumps(packet,separators=(',',':')).encode())
        result=np.frombuffer(data,'<f8').reshape(1+int(both),len(paths),12)
        need(np.isfinite(result).all())
        return result

    def ears(self,signals):
        x=fields(self.ear.ref,signals)
        z=infer(front(x),self.ear.weight)
        d=np.where(eligible(signals,x),decide(z),-1)
        return np.column_stack((d,z,np.array([gap(v) for v in signals])))

    def read(self,strokes,wav_bytes):
        try:
            wave_data=from_wave(wav_bytes)
            v=self.ears([wave_data])[0]
            h=self.pen_batch([strokes])[0,0]
            return int(joint(int(h[0]),int(v[0]),bool(v[-1])))
        except (TypeError,ValueError,OverflowError,struct.error,wave.Error,EOFError):
            return -1


class Session:
    """A ticket is an in-memory object. Both honest capture sites must reuse that object."""
    def __init__(self,receiver):
        self.engine=receiver
        self.rev=0
        self.lock=threading.Lock()
        self.ticket=None
        self.state='empty'
        self.digit=-1

    def result(self,reason=None):
        return dict(status=reason or self.state,version=self.rev,
                    digit=self.digit if self.digit>=0 and not reason else None,
                    authority='DENY_ALL',external_actions=0)

    def begin(self):
        with self.lock:
            self.rev+=1
            self.ticket=object()
            self.state,self.digit='waiting',-1
            return self.ticket

    def offer(self,ink,audio):
        with self.lock:
            okay=lambda p:type(p) is tuple and len(p)==2 and p[0] is self.ticket
            if self.state!='waiting' or not (okay(ink) and okay(audio)):
                return self.result('rejected')
            self.state='unknown'
            self.digit=self.engine.read(ink[1],audio[1])
            if self.digit>=0:self.state='hypothesis'
            return self.result()

    def confirm(self,ticket,digit):
        with self.lock:
            if (self.state!='hypothesis' or ticket is not self.ticket or
                type(digit) is not int or digit!=self.digit):
                return self.result('rejected')
            self.state='noted'
            return self.result()

    def withdraw(self,ticket):
        with self.lock:
            if self.ticket is None or ticket is not self.ticket:
                return self.result('rejected')
            self.ticket,self.state,self.digit=None,'withdrawn',-1
            return self.result()
