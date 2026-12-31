"""An LST1-compatible body and a small field extension. Check the pinned packet digest."""
import hashlib,struct
from pathlib import Path
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_listen'))
import micro
from waveform import need


def wrap(original,prefix):
    micro.decode(original)
    need(len(prefix)==12)
    body=b'L8R1'+original[4:60]+prefix+original[72:1120]
    packet=body+hashlib.sha256(body).digest()
    need(len(packet)==1152)
    return packet


def unwrap(packet):
    need(type(packet)is bytes and len(packet)==1152 and packet[:4]==b'L8R1')
    need(hashlib.sha256(packet[:1120]).digest()==packet[1120:])
    body=b'LST1'+packet[4:60]+struct.pack('<3f',.96,30.,3775.)+packet[72:1120]
    original=body+hashlib.sha256(body).digest()
    need(hashlib.sha256(original).hexdigest()=='da6c6dffd8ecb5fb23c551c45e5cdd3257aded76c592a676b84cb4d257bb3ae2')
    return micro.Micro(original),packet[60:72]
import edges,wave


def config(packet):
    need(type(packet)is bytes and len(packet)==12)
    hz,edge,voiced,ratio,minimum,run,length,cap,top,power,direction=struct.unpack('<H10B',packet)
    need(1800<=hz<=3500 and 1<=edge<=voiced<=30 and minimum>0 and 1<=ratio<=99)
    need(1<=run<=20 and 1<=length<=40 and cap>0 and 2<=top<=10 and 1<=power<=200 and direction==68)
    return hz,edge/100,voiced/100,ratio/100,minimum/10000,run,length,cap/100,top,power/10


def longest(mask):
    a=np.r_[False,mask,False]
    return int(np.diff(np.flatnonzero(a[1:]!=a[:-1]))[::2].max(initial=0))


def observe(w,cfg):
    hz,edge,voice,rate,minimum,*_=cfg
    p,_=edges.analyse(w)
    high=p[:,edges.HZ>=hz].sum(1)
    low=p[:,edges.HZ<hz].sum(1)
    v=p[:,(edges.HZ>=200)&(edges.HZ<1400)].sum(1)
    peak=max(1.e-12,v.max())
    active=np.flatnonzero(v>=peak*edge)
    if not len(active):return np.zeros(6)
    begin,end=active[0],active[-1]
    d=np.minimum(v[begin:end+1]/peak/voice,1).sum()
    rich=(high>minimum)&(high/(1.e-12+low+high)>rate)
    left=slice(max(0,begin-20),begin)
    right=slice(end+1,end+21)
    return np.array([d,longest(rich[left]),longest(rich[right]),
                     longest((high[left]+low[left])>minimum),rich[left].sum(),v[begin:end+1].sum()/peak])


def mask(z,e,cfg,kind='main'):
    n,t,limit,rank,power=cfg[5:]
    order=np.argsort(-z,kind='stable')
    lead=(order[:,0]==6)&(np.take_along_axis(z,order[:,1:2],axis=1)[:,0]<z[:,6])
    near=(order[:,:rank]==8).any(1)&(z[:,6]-z[:,8]<=limit)
    voiced=(e[:,0]>=t)&(e[:,5]>=power)
    if kind=='saturated':voiced=e[:,0]>=t
    if kind=='area':voiced=e[:,5]>=power
    if kind=='short':voiced=(e[:,0]>=t)&(e[:,5]>=6.5)
    quiet=e[:,1]<n
    if kind=='tail':quiet=e[:,2]<n
    if kind=='broad':quiet=e[:,3]<n
    if kind=='counts':quiet=e[:,4]<n
    if kind=='duration':quiet=True
    if kind=='strict':near=near&(z[:,6]-z[:,8]<=.1)
    if kind=='onset':voiced=True
    if kind=='context':return lead&near
    if kind=='acoustic':near=True
    if kind=='prior':return np.zeros(len(e),bool)
    return lead&near&voiced&quiet


def edit(z,d,e,cfg,kind='main'):
    move=mask(z,e,cfg,kind)
    score=z.copy()
    issued=d.copy()
    if kind=='abstain':
        issued[move]=-1
    else:
        score[move,6]=z[move,8]
        score[move,8]=z[move,6]
        issued[move&(d>=0)]=8
    return score,issued,move


class Ear:
    def __init__(self,packet):
        if type(packet)is bytes and len(packet)==1152:
            self.reader,fields=unwrap(packet)
        else:
            from digit_listener import Listener
            self.reader=Listener()
            fields=packet
        self.fields=config(fields)

    def score(self,rows):
        z,d,ok=self.reader.score(rows)
        e=np.stack([observe(w,self.fields)for w in rows])
        a,b,_=edit(z,d,e,self.fields)
        return a,b,ok

    def hear_pcm(self,samples,rate):
        try:return micro.status(self.score([micro.r.pcm(samples,rate)])[1][0])
        except (ValueError,TypeError,OverflowError):return micro.status(-1)

    def hear_wav(self,wav_bytes):
        try:return micro.status(self.score([micro.r.from_wave(wav_bytes)])[1][0])
        except (ValueError,TypeError,OverflowError,wave.Error,EOFError,struct.error):return micro.status(-1)
