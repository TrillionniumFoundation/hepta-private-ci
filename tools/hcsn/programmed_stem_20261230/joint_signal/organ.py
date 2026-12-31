"""Receipt -> synchronized procedural media. No external speaker, font, image or stored waveform."""
from hashlib import sha256
from pathlib import Path
from dataclasses import dataclass
from functools import lru_cache
import json
import re
import struct
import subprocess
import sys
import tempfile
import wave
import numpy as np
from PIL import Image
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent),str(HERE.parent/'joint_counter')]
from box import Note
from voice import trajectory as _trajectory,envelope as _envelope,voiced as _voiced,turbulence as _turbulence

OFFSET=61464
NBITS=7024
PIN='94378f4ca1c24d31873d20d24754f8fc475003ab9e0aad335805ff9f35eb9500'


def require(v):
    if not v:
        raise ValueError('bad signal contract')


def encode():
    p=json.loads((HERE/'PAYLOAD.json').read_bytes())
    raw=bytes.fromhex(p['hex'])
    require(p['nbits']==NBITS==8*len(raw) and PIN==p['sha256']==sha256(raw).hexdigest())
    return np.unpackbits(np.frombuffer(raw,'u1'),bitorder='little')


def checked(bits):
    require(type(bits) is np.ndarray and bits.dtype==np.uint8 and bits.shape==(NBITS,))
    require(bits.max()<=1)
    raw=np.packbits(bits,bitorder='little').tobytes()
    require(sha256(raw).hexdigest()==PIN)
    return raw


def open_layer(layer):
    require(type(layer) is np.ndarray and layer.shape==(2560,28))
    return open_signal(layer.reshape(-1)[OFFSET:OFFSET+NBITS])


def open_signal(bits):
    return Head(checked(bits))


class Head:
    def __init__(self,buf):
        require(buf[:4]==b'JR01')
        p=struct.unpack('<38h',buf[4:80])
        self.rate=p[0]
        self.fps,self.before,self.after,self.word_gap,self.gap,self.scale,self.width,self.height=p[30:]
        require(self.rate in (8000,16000) and self.rate%self.fps==0)
        self.step=self.rate//self.fps
        self.cfg=dict(rate=self.rate,tick_ms=p[1],edge_ms=p[2],transition_ms=p[3],seed=p[4],
                    pitch_hz=p[5:8],pitch_wobble_hz=[v/10 for v in p[8:10]],harmonics=p[10],
                    harmonic_fade_hz=p[11:13],source_tilt=p[13]/100,bandwidth_hz=p[14:18],
                    peak_gain=[v/100 for v in p[18:22]],source_floor=p[22]/100,
                    drive=p[23]/100,dt=p[24]/10,envelope_mix=[v/100 for v in p[25:29]],
                    pcm_peak=p[29],phones={})
        n=buf[80]
        i=81
        for k in range(n):
            row=struct.unpack('<8H',buf[i:i+16])
            self.cfg['phones'][k]=[x/1000 if j in (4,5) else x for j,x in enumerate(row)]
            i+=16
        self.words=[]
        self.phones=[]
        for k in range(14):
            length=buf[i]
            self.words.append(buf[i+1:i+length+1].decode('ascii'))
            i+=length+1
            count=buf[i]
            i+=1
            self.phones.append([(buf[j],buf[j+1]*p[1]) for j in range(i,i+2*count,2)])
            i+=count*2
        self.routes=[(buf[j],buf[j+1]) for j in range(i,i+8,2)]
        i+=8
        self.palette=np.frombuffer(buf,'u1',24,i).reshape(8,3)
        i+=24
        self.letters={}
        for k in range(buf[i]):
            i+=1
            a=np.array(list(buf[i+1:i+8]))[:,None]
            self.letters[chr(buf[i])]=np.kron((a>>(4-np.arange(5)))&1,
                                               np.ones((self.scale,self.scale),bool)).astype(bool)
            i+=7
        require(i+1==len(buf))
        self.cache={}

    def utter(self,index,*,stateful=True):
        key=index,stateful
        if key in self.cache:
            return self.cache[key]
        cfg=self.cfg
        edges=[(0,cfg['edge_ms'])]
        traj=_trajectory(edges+self.phones[index]+edges,cfg)
        clock=np.linspace(0,1,len(traj),endpoint=False)
        amp=_envelope(traj[:,4:6],cfg) if stateful else traj[:,4:6]
        v=_voiced(clock,traj[:,:4],cfg,1.)
        noise=_turbulence(traj[:,6],traj[:,7],cfg['seed'],self.rate)
        x=v*amp[:,0]+noise*amp[:,1]
        size=cfg['edge_ms']*self.rate//1000
        fade=np.sin(np.linspace(0,np.pi/2,size))**2
        x[:size]*=fade
        x[-size:]*=fade[::-1]
        x=np.diff(x,prepend=0.)*.15+x
        x[-1]=0
        require(np.max(abs(x))>1.e-6)
        y=np.rint(x/np.max(abs(x))*cfg['pcm_peak']).astype('<i2')
        y.flags.writeable=False
        self.cache[key]=y
        return y

    def emit(self,wire,*,stateful=True):
        status,note=Note.unpack(wire)
        word,accent=self.routes[status-1]
        num=str(note.amount)
        tokens=[word]+[int(d) for d in num]
        title=self.words[word].upper()
        clock=self.before
        sections=[]
        for j,k in enumerate(tokens):
            audio=self.utter(k,stateful=stateful)
            frames=(len(audio)+self.step-1)//self.step
            sections.append((j,clock,clock+frames,audio))
            clock+=frames+(self.word_gap if j==0 else self.gap)
        count=clock-self.gap+self.after
        wave8=np.zeros(count*self.step,'<i2')
        index=np.full(count,-1,'i1')
        for j,a,b,pcm in sections:
            wave8[a*self.step:a*self.step+len(pcm)]=pcm
            index[a:b]=j
        return Clip(self,title,num,accent,wave8,index)


@dataclass
class Clip:
    head:Head
    state:str
    number:str
    accent:int
    pcm:np.ndarray
    cues:np.ndarray

    @property
    def text(self):
        return self.state+' '+self.number

    def still(self):
        h=self.head
        dst=np.zeros((h.height,h.width,3),'u1')
        dst[:]=h.palette[0]
        dst[12:154,10:-10]=h.palette[1]
        dst[12:154,10:15]=h.palette[self.accent]
        for line,y,ink in ((self.state,23,self.accent),(self.number,90,2)):
            for col,symbol in enumerate(line):
                x=26+col*h.scale*6
                mask=h.letters[symbol]
                dst[y:y+len(mask),x:x+mask.shape[1]][mask]=h.palette[ink]
        return dst

    def frames(self):
        base=self.still()
        h=self.head
        for i,token in enumerate(self.cues):
            item=base.copy()
            if token==0:
                item[70:75,26:26+(6*len(self.state)-1)*h.scale]=h.palette[self.accent]
            elif token>0:
                x=26+int(token-1)*6*h.scale
                item[137:142,x:x+5*h.scale]=h.palette[self.accent]
            off=10+round((i+1)*(h.width-20)/len(self.cues))
            item[158:161,10:off]=h.palette[self.accent]
            yield item

    def save(self,directory):
        # Always create a new private directory. File names never come from the receipt.
        path=Path(directory)
        path.mkdir(mode=0o700,parents=False,exist_ok=False)
        (path/'receipt.txt').write_bytes((self.text+'\n').encode('utf8'))
        Image.fromarray(self.still()).save(path/'receipt.png')
        with wave.open(str(path/'receipt.wav'),'wb') as f:
            f.setparams((1,2,self.head.rate,0,'NONE','not compressed'))
            f.writeframes(self.pcm.tobytes())
        args=['ffmpeg','-hide_banner','-nostdin','-loglevel','error','-cpucount','1',
              '-filter_threads','1','-threads','1','-f','rawvideo','-pix_fmt','rgb24',
              '-s',str(self.head.width)+'x'+str(self.head.height),'-r',str(self.head.fps),'-i','pipe:0',
              '-i','receipt.wav','-map','0:v','-map','1:a','-map_metadata','-1',
              '-fflags','+bitexact','-flags:v','+bitexact','-c:v','ffv1','-pix_fmt','bgr0',
              '-c:a','pcm_s16le','-threads','1','receipt.mkv']
        subprocess.run(args,cwd=path,input=b''.join(a.tobytes() for a in self.frames()),
                       check=True,timeout=30,stdout=subprocess.DEVNULL)
        return path
