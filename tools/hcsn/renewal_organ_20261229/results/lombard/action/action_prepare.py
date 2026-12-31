"""Rebuild the prior synthetic products only. Commit intended order before shuffling the media pool."""
import sys,random,struct,hashlib,json
from pathlib import Path
import numpy as np
def sha(x):return hashlib.sha256(x).hexdigest()
def default_rows():
    word='00102031121322330'
    phrases=[word[k:k+5]for k in range(0,16,4)]
    assert len(set(zip(word,word[1:])))==16
    rows=[('direct',s,(s,)*4)for s in phrases]
    a,b,c,d=phrases
    for tag,s,fields in [('wave_swap',a,(3,)),('png_swap',b,(1,)),('all_swap',c,(0,1,2,3))]:
        j=next(j for j in range(len(s)-1)if s[j]!=s[j+1])
        swap=s[:j]+s[j+1]+s[j]+s[j+2:]
        rows.append((tag,s,tuple(swap if k in fields else s for k in range(4))))
    rows.append(('rotate_all',d,(''.join(str((int(k)+1)%4)for k in d),)*4))
    return rows

def prepare(rows,root,visual,prior,code,deps,out,seed=3197):
    sys.path[:0]=[str(visual),str(prior)]
    from grid_visual_check import kernels,Witness
    native,interpreter,proof=kernels(code,deps)
    engine=Witness(native,interpreter)
    rows=list(rows)
    if not 1<=len(rows)<=32:raise ValueError('batch')
    rng=random.Random(seed);rng.shuffle(rows)
    order=bytearray(b'GACTv01\n'+struct.pack('>I',len(rows)))
    for tag,s,channels in rows:
        if len(s)not in (4,5)or len(channels)!=4 or not all(len(v)==len(s)and set(v)<=set('0123')for v in (s,*channels)):
            raise ValueError('controlled words')
        z=0
        for digit in s:
            d=(1+2*int(digit))*(1<<21)
            y,r=engine.step([z,d]+[0]*30,((0,1,1<<36,3<<36,0),)+((0,0,0,0,0),)*19,(0,)*20)
            if r[0]!=0 or y[0]*4!=z+3*d:raise ValueError('lossy commitment')
            z=y[0]
        order.extend(struct.pack('>BI',len(s),z))
    # The controller never decodes the commitment to obtain an action.
    import grid_mobile_prepare as old
    cases,w,_,sources=old.sources(root,visual)
    plate={idx:q for k,idx,q in cases if k=='direct'}
    if sorted(plate)!=[0,1,2,3]:raise ValueError('expected all four products')
    all_assets=[(j,i)for j in range(4)for i in range(4)]
    rng.shuffle(all_assets)
    blobs=bytearray(b'GRD3101\n'+w.astype('>f4').tobytes()+struct.pack('>I',len(all_assets)))
    for j,i in all_assets:
        content=plate[i][j]
        blobs.extend(struct.pack('>BI',j,len(content)));blobs.extend(content)
    words=sum(len(r[1])for r in rows)
    blobs.extend(struct.pack('>I',words))
    reference=[];key=[]
    for i,(tag,s,channels)in enumerate(rows):
        for word in zip(*channels):
            blobs.extend(struct.pack('>4I',*(all_assets.index((k,int(wd)))for k,wd in enumerate(word))))
            reference.extend(word)
        if len(set(channels))!=1:decision='X'
        elif channels[0]!=s:decision='O'
        else:decision='A'
        key.append(dict(group=tag,expect=s,decision=decision))
    if set(map(int,reference))!={0,1,2,3}:raise ValueError('exercise all products')
    out.mkdir(mode=0o700)
    (out/'packet.bin').write_bytes(blobs);(out/'order.bin').write_bytes(order)
    keys=dict(rows=key,packet=sha(blobs),order=sha(order),decoded=sha(''.join(reference).encode('ascii')))
    (out/'blind.json').write_text(json.dumps(keys,sort_keys=True)+'\n')
    return dict(sources=sources,classes=4,unique_assets=len(all_assets),messages=len(rows),
                words=words,seed=seed,packet=sha(blobs),packet_bytes=len(blobs),order=sha(order),
                order_bytes=len(order),calls=engine.calls,reader_reference_sha256=keys['decoded'],hia=proof)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    for k in ('root','visual','prior','code','deps','out'):p.add_argument(k,type=lambda v:Path(v).resolve())
    p.add_argument('--seed',type=int,default=3197)
    print(json.dumps(prepare(default_rows(),**vars(p.parse_args())),sort_keys=True,indent=1))
