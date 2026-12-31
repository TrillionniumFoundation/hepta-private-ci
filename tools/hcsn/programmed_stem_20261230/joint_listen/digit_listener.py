"""Offline, single-word input. Always a candidate or refusal, never an action."""
import base64,zlib,json,wave,struct
import numpy as np
import rhythm as r
import micro
from micro import decision,status,screen,Micro
from quadric import predict

HERE=r.HERE


def settings():
    return json.loads((HERE/'HEADS.json').read_bytes())


def payload(name):
    record=settings()[name]
    raw=base64.b64decode((HERE/(name.upper()+'.b64')).read_text().strip(),validate=True)
    if name=='main':raw=zlib.decompress(raw)
    r.need(len(raw)==record['bytes'] and r.pin(raw)==record['sha256'])
    return raw


def small():
    return Micro(payload('small'))


def status_score(x,cfg,weights,allowed):
    z=predict(x,weights/8192.)
    d=decision(z,cfg['cut'],cfg['gap'],allowed)
    return z,d,allowed


def project(seq,cfg,mode='pair',mix=None):
    if mix is None:mix=cfg['mix']
    state=r.expose(seq,mode,cfg['dt'],cfg['power'])
    return r.vectors(state,cfg['span'],mix)


class Listener:
    def __init__(self):
        self.cfg=settings()['main']['config']
        self.weights=np.frombuffer(payload('main'),'<i2').reshape(8385,10)

    def score(self,waves):
        specs=[r.analyse(w)for w in waves]
        allowed=np.array([screen(w,s,2.2,4)for w,s in zip(waves,specs)])
        seq=np.stack([r.drive(s,**self.cfg['spec'])for s in specs])
        x=project(seq,self.cfg)
        return status_score(x,self.cfg,self.weights,allowed)

    def hear_pcm(self,samples,rate):
        try:return status(self.score([r.pcm(samples,rate)])[1][0])
        except (TypeError,ValueError,OverflowError):return status(-1)

    def hear_wav(self,wav_bytes):
        try:return status(self.score([r.from_wave(wav_bytes)])[1][0])
        except (TypeError,ValueError,OverflowError,wave.Error,EOFError,struct.error):return status(-1)
