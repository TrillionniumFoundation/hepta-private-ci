"""Content-only readers plus a separate, non-authoritative host association check.
Does not import the generator. No expected digit, class slot or request enters a decoder.
"""
from functools import lru_cache
from io import BytesIO
from struct import iter_unpack, unpack_from
import wave

import numpy as np
from PIL import Image

from audio_v2 import transfer
from bilingual_slots.strict import strict_parse
from native_head.head import NativeHead


def check(ok):
    if not ok:
        raise ValueError('undecodable channel')


def pcm(blob):
    check(44<len(blob)<50000 and blob[:4]==b'RIFF' and blob[8:12]==b'WAVE')
    check(int.from_bytes(blob[4:8],'little')==len(blob)-8)
    with wave.open(BytesIO(blob),'rb') as w:
        check((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())==(1,2,8000,'NONE'))
        n=w.getnframes()
        a=np.frombuffer(w.readframes(n),'<i2')
        check(len(a)==n and n*2+44==len(blob))
    return a


def intervals(high):
    edges=np.diff(np.r_[0,high,0].astype('i1'))
    return list(zip(np.where(edges==1)[0].tolist(),np.where(edges==-1)[0].tolist()))


# Reference telephone grid. Columns of this matrix are independent Fourier probes.
FOURIER=np.exp(-2j*np.pi*np.arange(1600)[:,None]*np.array([697,770,852,941,1209,1336,1477])/8000)


def tone(blob):
    x=pcm(blob).astype(float)
    check(len(x)==23040)
    e=np.mean(x.reshape(-1,8)**2,axis=1)
    # Close tiny internal gaps in the amplitude detector, then find runs in milliseconds.
    spans=intervals(np.convolve((e>1800**2).astype(int),np.ones(5),mode='same')>=2)
    check(len(spans)==4)
    values=[]
    for left,right in spans:
        check(290<=right-left<=310)
        w=x[(left+45)*8:(left+245)*8]
        p=np.abs(w@FOURIER)**2
        peaks=[]
        for band in (p[:4],p[4:]):
            z=np.sort(band)
            check(z[-1]>20*z[-2] and z[-1]>1e11)
            peaks.append(int(np.argmax(band)))
        row,col=peaks
        a,b=p[row],p[col+4]
        check(.5<a/b<2 and .92<2*(a+b)/(len(w)*(w@w))<1.08)
        value=((1,2,3),(4,5,6),(7,8,9),(-1,0,-1))[row][col]
        check(value>=0)
        values.append(value)
    return tuple(values),tuple(s for s,_ in spans)


def touch(blob):
    check(len(blob)==2880)
    a=np.frombuffer(blob,dtype='u1')
    check(np.all((a<=25)|(a>=140)))
    spans=intervals(a>80)
    check(len(spans)==20)
    values=[]
    for i in range(0,20,5):
        bits=[]
        for j,(s,t) in enumerate(spans[i:i+5]):
            width=t-s
            check(abs(width-28)<=5 or abs(width-68)<=5)
            bits.append(int(width>=48))
            if j: check(23<=s-spans[i+j-1][1]<=33)
        value=sum(bit<<k for bit,k in zip(bits,(3,2,1,0)))
        check(value<10 and sum(bits)%2==0)
        values.append(value)
    return tuple(values),tuple(s for s,_ in spans[::5])


def face(blob):
    check(len(blob)<50000 and blob[:8]==b'\x89PNG\r\n\x1a\n')
    with Image.open(BytesIO(blob),formats=['PNG']) as im:
        check(im.size==(220,92) and im.mode=='L')
        pixels=np.asarray(im)
    # Read center patches as an instrument would, ignoring corners and antialiasing.
    def on(x,y):
        patch=pixels[y-1:y+2,x-1:x+2]
        check(np.ptp(patch)<80)
        return int(patch.mean()>120)
    check(on(110,33) and on(110,59) and not on(110,46))
    digits=[]
    for x in (28,76,140,188):
        sensors=((x,8),(x+20,27),(x+20,65),(x,84),(x-20,65),(x-20,27),(x,46))
        mask=sum(on(u,v)<<i for i,(u,v) in enumerate(sensors))
        digits.append((63,6,91,79,102,109,125,7,127,111).index(mask))
    return tuple(digits),()


def text(blob,lang):
    check(0<len(blob)<=80)
    s=blob.decode('utf8')
    check(s.startswith('设置闹钟 ' if lang=='zh' else 'set an alarm '))
    item=strict_parse('alarm_set',s,now='2027-01-31T00:00:00Z',timezone='UTC')
    check(item['status']=='draft' and not item['executed'] and item['authority']=='DENY_ALL'
          and not item['review'] and not item['veto'])
    draft=item['draft']
    check((draft['action'],draft['object'],draft['date'],draft['timezone'])==
          ('set','alarm','2027-02-01','UTC'))
    return tuple(map(int,draft['time'].replace(':',''))),()


class Reader:
    def __init__(self,weights):
        self.head=NativeHead.from_checkpoint(weights)
        self.hia_calls=0
        self.pen_calls=0
        self.speech_calls=0
        self.min_gap=None

    @lru_cache(maxsize=128)
    def stroke(self,raw):
        # Cache only identical coordinate traces. Every event is timed and bound separately.
        a=np.frombuffer(raw,'u1').reshape(1,8,2)
        check(np.ptp(a.astype(float),axis=1).max()>=45)
        out,_,calls=self.head.predict_xy(a/50.-1)
        self.hia_calls+=int(calls)
        self.pen_calls+=1
        top=np.sort(out.class_scores[0])[-2:]
        gap=int(top[-1])-int(top[-2])
        check(gap>0)
        self.min_gap=gap if self.min_gap is None else min(gap,self.min_gap)
        return int(out.predictions[0])

    def ink(self,blob):
        check(len(blob)==160)
        events=np.array(list(iter_unpack('<HHB',blob)),int).reshape(4,8,3)
        digits=[]
        for base,points in zip((0,120,280,400),events):
            check(np.max(abs(np.diff(points[:,0])-60))<=5)
            xy=points[:,1:]-[base,0]
            check(xy.min()>=0 and xy.max()<=100)
            digits.append(self.stroke(xy.astype('u1').tobytes()))
        return tuple(digits),tuple(map(int,events[:,0,0]))

    @lru_cache(maxsize=128)
    def spoken(self,blob):
        a=pcm(blob)
        check(200<=len(a)<=4096 and np.ptp(a.astype(float))>2000)
        x=np.zeros((1,4096),np.float32)
        x[0,:len(a)]=a.astype(np.float32)/32768
        logits=transfer.logits(x,np.array([len(a)],np.int32))[0]
        self.speech_calls+=1
        check(np.isfinite(logits).all() and (logits==logits.max()).sum()==1)
        return int(logits.argmax())

    def speech(self,blob):
        starts=[]
        values=[]
        i=0
        for _ in range(4):
            check(i+4<=len(blob))
            start,count=unpack_from('<HH',blob,i)
            i+=4
            check(i+count<=len(blob))
            starts.append(start)
            values.append(self.spoken(blob[i:i+count]))
            i+=count
        check(i==len(blob))
        return tuple(values),tuple(starts)

    def decode(self,name,blob):
        check(type(blob) is bytes and 0<len(blob)<50000)
        if name in ('en','zh'):
            return text(blob,name)
        return dict(ink=self.ink,touch=touch,face=face,tone=tone,speech=self.speech)[name](blob)


CORE=('zh','en','ink','tone','touch','face')


def inspect(parts,reader,speech=False):
    required=set(CORE)
    if speech:
        required.add('speech')
    if len(parts)!=len(required) or {p.which for p in parts}!=required:
        return 'shape',None
    predictions=[]
    clocks=[]
    for channel in parts:
        try:
            words,times=reader.decode(channel.which,channel.body)
        except (ValueError,KeyError,IndexError,OSError,wave.Error,EOFError):
            return 'decode_'+channel.which,None
        predictions.append(words)
        if times:
            clocks.append(times)
    for sequence,target in zip(zip(*clocks),(120,760,1600,2240)):
        if max(sequence)-min(sequence)>8 or any(abs(t-target)>6 for t in sequence):
            return 'skew',None
    if len(set(predictions))!=1:
        return 'disagree',None
    d=predictions[0]
    if len(d)!=4 or 10*d[0]+d[1]>=24 or d[2]>=6:
        return 'range',None
    return 'ok',d


def receive(parts,reader,expected_key,expected_time,seen,speech=False):
    # Expected time enters only after content decoding. Keys are simulated host handles.
    if expected_key in seen:
        return 'replay'
    if type(expected_key) is not bytes or len(expected_key)!=16 or any(p.key!=expected_key for p in parts):
        return 'binding'
    reason,words=inspect(parts,reader,speech)
    if reason!='ok':
        return reason
    if words!=expected_time:
        return 'wrong_time'
    seen.add(expected_key)
    return 'ok'
