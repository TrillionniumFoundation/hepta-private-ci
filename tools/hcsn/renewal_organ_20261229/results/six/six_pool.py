"""Private binder. No alignment archive access. Keep every roster row, even failed media."""
import hashlib,io,json,collections,zipfile
import numpy as np
from scipy.io import wavfile
from grid_catalog import Catalog,files,speaker
from six_data import media
from six_wave import analysis
from six_devscore import save

MEDIA=dict(json='1de3299baaa6a13d8bcd458a688c94f2288a0ecca8b5a6817a055b393f5a98a6',
           audio='e36707602fdbeaa2e2284acb29bba883261d5e86857f694ac40cbb56cdcc5e10')
ORDER=dict(hold0='3f6bd8d372079545403a56d3099d27e4fa52cbe129775ae17b1f98594ab63e72',
           hold1='6784e4e9c809a6852c69862d23a8980ab3f250eadf13673754cf2d57a85ae333')
WAVS='8c274ec76f0cf78ca00fffdac879a92b9550cf90597e1b0bd9a1e3d78b8ea4ba'
N=dict(hold0=1100,hold1=940,synth=100)
def digest(b):return hashlib.sha256(b).hexdigest()
def filehash(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def checked(src,*names):
    for k in names:
        if filehash(src/('lombardgrid_'+k+'.zip'))!=MEDIA[k]:raise ValueError('corpus identity')
class Binder(Catalog):
    def __init__(self,src,part,sound):
        if part not in ORDER:raise ValueError('partition')
        self.z={};self.index={};self.front=False
        for k in (('json','audio') if sound else ('json',)):
            self.z[k]=zipfile.ZipFile(src/('lombardgrid_'+k+'.zip'))
            self.index[k]=files(self.z[k],part)
        self.rows=[]
        for key in sorted(self.index['json'],key=speaker):
            who=speaker(key)
            for r in json.loads(self.data('json',key)):
                if speaker(r['SPKR'])!=who or r['COND']not in ('l','p'):raise ValueError('media row')
                self.rows.append((who,r))
        self.duplicates=collections.Counter(self.key(r)for _,r in self.rows)
        order=np.array([(who,int(r['COND']=='l'))for who,r in self.rows],dtype='<i4')
        if len(order)!=N[part]or digest(order.tobytes())!=ORDER[part]:raise ValueError('roster order')
def speech(src,part):
    tab=Binder(src,part,True)
    try:
        for _,r in tab.rows:
            row,flag=media(tab,r)
            yield (None if row is None else row[1]),flag
    finally:tab.close()
def generated(wav):
    sig=hashlib.sha256();samples=0
    for j in range(100):
        b=(wav/('%03d.wav'%j)).read_bytes()
        rate,x=wavfile.read(io.BytesIO(b))
        if rate!=16000 or x.dtype.str!='<i2' or x.ndim!=1:raise ValueError('format')
        sig.update(b);samples+=len(x)
        yield x.astype(float),'ok'
    if sig.hexdigest()!=WAVS or samples!=3690720:raise ValueError('synthetic identity')
def extract(src,wav,d):
    checked(src,'audio','json')
    info={}
    for part in N:
        events=generated(wav) if part=='synth' else speech(src,part)
        frames=[];clock=[0];counts=collections.Counter()
        for x,flag in events:
            counts[flag]+=1
            if x is not None:
                f=analysis(x)
                frames.append(f);clock.append(clock[-1]+len(f))
            else:clock.append(clock[-1])
        if len(clock)!=N[part]+1:raise ValueError('length')
        p=d/(part+'.npz')
        arr={'frames':np.vstack(frames),'offset':np.asarray(clock,dtype='<i4')}
        with p.open('xb')as fp:np.savez(fp,**arr)
        info[part]=dict(rows=N[part],frames=int(clock[-1]),counts=dict(counts),
          order=ORDER.get(part,WAVS),file=filehash(p),arrays={k:digest(x.tobytes())for k,x in arr.items()})
        print(part,info[part],flush=True)
    save(d,'wave_pool.json',info)
