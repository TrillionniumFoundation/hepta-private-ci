"""Build private development arrays. Do not drop unusable rows from scoring."""
import hashlib,json,collections
from pathlib import Path
import numpy as np
from grid_catalog import Catalog
from six_segments import grammar,positions,TOKENS
from six_wave import analysis

def token(s):
    return ([a.index(t)for a,t in zip(TOKENS,s)] if grammar(s)else [-1]*6)
def media(tab,r):
    k=tab.key(r)
    if tab.duplicates[k]>1:return None,'duplicate'
    if r['STATUS']!='CORRECT':k=k+'_WRONG_'+r['TRANSCRIPTION']
    if k not in tab.index['audio']:return None,'missing'
    z=tab.read((k,(0.,0.)))
    if z is None:return None,'bad_wave'
    if not 6400<=len(z[0])<=160000:return None,'audio_length'
    return (k,z[0]),'ok'
def build(src):
    tab=Catalog(src,'dev',False)
    why=collections.Counter();exposure=[];frames=[];clock=[0]
    n=len(tab.rows)
    meta=np.zeros((n,8),dtype='<i4')
    align=np.full((n,6,2),-1,dtype='<i4')
    try:
        for i,(who,r)in enumerate(tab.rows):
            y=token(r['UTTERANCE']if r['STATUS']=='CORRECT'else r['TRANSCRIPTION'])
            meta[i]=[who,int(r['COND']=='l')]+y
            row,flag=media(tab,r)
            if row is None:
                why[flag]+=1;clock.append(clock[-1]);continue
            k,x=row
            f=analysis(x)
            frames.append(f);clock.append(clock[-1]+len(f))
            if r['STATUS']!='CORRECT'or min(y)<0 or k not in tab.index['alignment']:
                why['unaligned']+=1;continue
            p=positions(json.loads(tab.data('alignment',k))[k])
            if p[-1,1]>len(x)/16000.+.001:why['tail']+=1;continue
            a=np.rint(p*100).astype('<i4')
            assert np.all(a[:,0]<a[:,1])and a.min()>=0 and a.max()<=len(f)
            align[i]=a;why['aligned']+=1
    finally:tab.close()
    assert sum(why.values())==n==3300
    data=dict(frames=np.vstack(frames),offset=np.array(clock,dtype='<i4'),meta=meta,alignment=align)
    info=dict(disposition=dict(why),rows=n,frames=len(data['frames']),channels=31,
           available=int((np.diff(clock)>0).sum()),truth=int((meta[:,2]!=-1).sum()),bytes=sum(a.nbytes for a in data.values()))
    return data,info
def save(src,d):
    z,info=build(src)
    with (d/'six_dev.npz').open('xb')as f:np.savez(f,**z)
    raw=json.dumps(info,sort_keys=True,indent=1)+'\n'
    (d/'dev_manifest.json').open('xb').write(raw.encode())
    print(info,flush=True)
    print('dev_manifest.json',hashlib.sha256(raw.encode()).hexdigest())
    print('private',hashlib.sha256((d/'six_dev.npz').read_bytes()).hexdigest())
if __name__=='__main__':
    import sys
    d=Path(sys.argv[2]);d.mkdir(mode=0o700)
    save(Path(sys.argv[1]),d)
