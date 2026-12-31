"""Lombard GRID metadata boundary. No string identity or content enters the model.
Record order follows numeric speaker then archive metadata row. Raw records stay private."""
from pathlib import Path
import io,json,collections,re,zipfile,hashlib,os
from scipy.io import wavfile
import numpy as np

def sha(data):return hashlib.sha256(data).hexdigest()
def split(k):
    return {0:'hold0',1:'hold1'}.get(k%5,'dev')
def speaker(k):
    m=re.match(r'^s([0-9]+)(?:_|$)',k)
    if m is None:raise ValueError('unexpected index')
    return int(m.group(1))
def window(items):
    # Only word boundary suffixes and unvoiced silence markers. Never return phone identities.
    start=None;words=[];last=0.
    for el in items:
        u=el['phone']
        a=float(el['offset']);b=a+float(el['duration'])
        if a<last-.001 or not 0<=a<=b<15:return None
        last=b
        if u in ('SIL_S','SIL'):continue
        tag=u.split('_')[-1]
        if tag in ('S','B'):
            if start is not None:return None
            start=a
        elif tag not in ('I','E')or start is None:return None
        if tag in ('S','E'):words.append((start,b));start=None
    if len(words)!=6 or start is not None:return None
    a,b=words[1]
    if not 0.<a<b:return None
    return a,b
def standard(s):
    return bool(re.fullmatch(r'[bpls][bgrw][abiw][a-z][1-9z][anps]',s))
def files(z,part):
    m={}
    for p in z.infolist():
        if p.is_dir():continue
        k=Path(p.filename).stem
        if split(speaker(k))!=part:continue
        if k in m:raise ValueError('colliding media name')
        m[k]=p
    return m
class Catalog:
    def __init__(self,source,part,front=True):
        if part not in ('dev','hold0','hold1'):raise ValueError('partition')
        self.z={};self.index={}
        for t in ['json','alignment','audio']+(['front']if front else[]):
            archive=zipfile.ZipFile(source/('lombardgrid_'+t+'.zip'))
            self.z[t]=archive
            self.index[t]=files(archive,part)
        self.rows=[]
        for k in sorted(self.index['json'],key=speaker):
            who=speaker(k)
            seq=json.loads(self.z['json'].read(self.index['json'][k]))
            for r in seq:
                if speaker(r['SPKR'])!=who:raise ValueError('speaker mismatch')
                self.rows.append((who,r))
        self.duplicates=collections.Counter(self.key(r)for _,r in self.rows)
        self.front=front
    def key(self,r):
        return r['SPKR']+'_'+r['COND']+'_'+r['UTTERANCE']
    def data(self,n,k):return self.z[n].read(self.index[n][k])
    def cases(self,*,with_targets=True):
        for who,r in self.rows:
            k=self.key(r)
            plain=r['STATUS']=='CORRECT'
            text=r['UTTERANCE']if plain else r['TRANSCRIPTION']
            good=standard(text)
            y='bgrw'.index(text[1])if with_targets and good else -1
            if not plain:
                # Only unambiguous re-recording with actual word alignment sharing exactly the same key.
                k=k+'_WRONG_'+text
            ref=(who,r['COND'],y)
            if r['COND']not in ('p','l'):raise ValueError('condition')
            if self.duplicates[self.key(r)]>1:yield ref,'ambiguous',None;continue
            if not good:yield ref,'transcript',None;continue
            if k not in self.index['audio']:yield ref,'audio',None;continue
            if self.front and k not in self.index['front']:yield ref,'front',None;continue
            if k not in self.index['alignment']:yield ref,'alignment',None;continue
            z=json.loads(self.data('alignment',k))
            if set(z)!={k}:yield ref,'alignment_identity',None;continue
            w=window(z[k])
            if not w:yield ref,'boundary',None;continue
            yield ref,'ok',(k,w)
    def read(self,item):
        k,(a,b)=item
        hz,x=wavfile.read(io.BytesIO(self.data('audio',k)))
        if hz!=16000 or x.ndim!=1 or len(x)<round(b*hz)or not np.isfinite(x).all():return None
        return x.astype(np.float64),a,b
    def close(self):
        for v in self.z.values():v.close()
def audit(src,front):
    d=Catalog(src,'dev',front)
    try:
        f=collections.Counter();dur=[];hist=collections.Counter()
        for (who,condition,y),flag,packet in d.cases():
            if not packet:f[flag]+=1;continue
            x=d.read(packet)
            if x is None:f['waveform']+=1;continue
            f['usable']+=1
            hist[condition+str(y)]+=1
            dur.append(x[2]-x[1])
        print(len(d.rows),f,hist,tuple(np.quantile(dur,[0,.01,.5,.99,1]))if dur else None)
    finally:d.close()
