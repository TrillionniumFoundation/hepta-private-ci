"""Build a byte-only, deduplicated and order-blinded synthetic Android fixture.
The key stays on the scoring host. The Android build uses packet.bin ONLY.
"""
from pathlib import Path
import argparse,hashlib,json,sys,struct,random
import numpy as np
sha=lambda x:hashlib.sha256(x).hexdigest()
def sources(root,visual):
    root,visual=Path(root).resolve(),Path(visual).resolve()
    locked={
      root/'grid_voice.py':'4f6a33edea0956fa17f19da18e0b67683dbc52969a325e67871589a939371ee6',
      root/'grid_envelope.py':'698104bc9cf74403b9932b152a96834a8a6202b21f8ba398824a735b66d05689',
      root/'grid_vocoder.py':'43420a5430b5af9dd5e161b3c003e63d7c446ea5267ae491927e8c905fd6d6cb',
      root/'grid_linear_reader.py':'9ff3a5de94e7999edaa8c061cf76a65190fcfe0eb76b384a3f07d9021f532540',
      root/'linear.json':'9566bd04bfb97911ac0412e0d47814f87270f2dcddee45f1835f5e10cbbaa431',
      root/'filter.json':'c3a4cc43e00e9d1930f5604e3400c592c87a492c288e863f57442c52cfb36ed4',
      visual/'grid_visual.py':'16caaf8e6eb0c797413f73b6c2bdddce9c1631387fee40d7d109cc2fa08682ee',
      visual/'grid_visual_read.py':'aef89719733341ee937282b8c4bb1a0dfb7d7a1bf977e7e3be8e8f02a82f3840'}
    for f,h in locked.items():
        if sha(f.read_bytes())!=h:raise ValueError('source version '+f.name)
    sys.path[:0]=[str(visual),str(root)]
    import grid_visual as art,grid_visual_read as read,grid_linear_reader as audio,grid_vocoder as voice
    c=np.asarray(json.loads((root/'filter.json').read_bytes())['coefficients'],dtype='<f4')
    w=np.asarray(json.loads((root/'linear.json').read_bytes())['reader'],dtype='<f4')
    products=[(*art.emit(i),voice.encode(voice.edited(c,i)))for i in range(4)]
    frames=[read.decode(row[2])for row in products]
    cases=[]
    for i,plain in enumerate(products):
        alt=products[(i+1)%4]
        cases.append(('direct',i,plain))
        cases.append(('constant',i,products[0]))
        cases.append(('all_next',i,alt))
        for k,m in enumerate(['text','png','video','wave']):
            cases.append(('swap_'+m,i,plain[:k]+(alt[k],)+plain[k+1:]))
        def change(j,name,blob):cases.append((name,i,plain[:j]+(blob,)+plain[j+1:]))
        f=frames[i]
        change(0,'invalid_text',b'\x80bad\n')
        change(1,'flat',art.png(np.full_like(f[0],art.PALETTE[i])))
        change(1,'truncated_png',plain[1][:43])
        change(2,'still',art.movie(np.repeat(f[7:8],16,axis=0)))
        change(2,'reverse',art.movie(f[::-1]))
        swap=f.copy();swap[5:7]=f[[6,5]]
        change(2,'adjacent_swap',art.movie(swap))
        flip=f.copy();flip[7]=frames[(i+1)%4][7]
        change(2,'mixed_video',art.movie(flip))
        change(2,'wrong_rate',art.movie(f,fps=25))
        change(3,'silence',voice.encode(np.zeros(6400,'<i2')))
        change(3,'truncated_wav',plain[3][:-12])
    def reference(mod,data):
        return (read.read_text,read.read_png,read.read_video,lambda d:audio.predict(w,d))[mod](data)
    return cases,w,reference,{f.name:v for f,v in locked.items()}

def pack(cases,w,reference,seed):
    """Input rows (test_family, expected_event, four product bytes). No target enters the packet."""
    if w.shape!=(4,97)or not np.isfinite(w).all():raise ValueError('classification weights')
    rng=random.Random(seed)
    assets=list(dict.fromkeys((j,b)for k,i,q in cases for j,b in enumerate(q)))
    rng.shuffle(assets)
    examples=list(cases)
    rng.shuffle(examples)
    if not 1<=len(assets)<=256 or not 1<=len(examples)<=256:raise ValueError('batch size')
    # The order is explicitly shuffled, keys and score labels are kept outside the package.
    packet=bytearray(b'GRD3101\n'+w.astype('>f4').tobytes()+struct.pack('>I',len(assets)))
    index={};ref=[]
    for k,(j,b)in enumerate(assets):
        if j not in range(4)or type(b)!=bytes or not 0<len(b)<=2_000_000:raise ValueError('asset')
        packet.extend(struct.pack('>BI',j,len(b)));packet.extend(b)
        index[(j,b)]=k
        ref.append(int(reference(j,b)))
    packet.extend(struct.pack('>I',len(examples)))
    rows=[]
    for k,i,q in examples:
        ix=[index[(j,b)]for j,b in enumerate(q)]
        packet.extend(struct.pack('>4I',*ix))
        rows.append(dict(group=k,event=i,values=[ref[v]for v in ix]))
    if len(packet)>8_000_000:raise ValueError('too large')
    return bytes(packet),dict(packet=sha(packet),bytes=len(packet),groups=len(examples),unique=len(assets),
             seed=seed,rows=rows,pool_counts=[sum(v[0]==j for v in assets)for j in range(4)])
def main(root,visual,out,seed):
    cases,w,ref,sources_used=sources(root,visual)
    data,key=pack(cases,w,ref,seed)
    key['sources']=sources_used
    if not all(row['values']==[row['event']]*4 for row in key['rows']if row['group']=='direct'):raise ValueError('source mismatch')
    out=Path(out);out.mkdir(mode=0o700)
    (out/'packet.bin').write_bytes(data)
    (out/'blind.json').write_text(json.dumps(key,sort_keys=True,separators=(',',':'))+'\n')
    return {k:v for k,v in key.items()if k!='rows'}
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','visual','out'):p.add_argument(k)
    p.add_argument('--seed',type=int,default=310703)
    print(json.dumps(main(**vars(p.parse_args())),indent=1,sort_keys=True))
