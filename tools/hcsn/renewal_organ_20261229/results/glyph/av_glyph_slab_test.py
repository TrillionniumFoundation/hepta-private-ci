"""Separate post-hoc trial. A new style uses the same edited numerals."""
from pathlib import Path
import json,sys,os,time
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_glyph_eval as bench
import av_glyph_why as why
import av_glyph_pen as first
import av_glyph_slab as second
import av_media_read as read
import av_media_emit as old
import numpy as np
from PIL import Image
def experiment(root,elf):
    start=time.perf_counter()
    for prefix in ('av_glyph','av_glyph_pen','av_glyph_slab'):
        info=json.loads((ROOT/(prefix+'_lock.json')).read_bytes())
        pins=info['files'] if prefix=='av_glyph' else info['hashes']
        if not all(bench.sha(ROOT/k)==v for k,v in pins.items()):raise ValueError('pin')
        if prefix=='av_glyph'and (bench.sha(elf)!=info['native']or bench.sha(root/'hia_q38.py')!=info['engine']):
            raise ValueError('HIA')
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    h=CarryNative(elf);ref=read.visual_bank(old.icon_set())
    primary=second.Slab(h);prior=first.Pen(h);narrow=second.Slab(h,1)
    tallies={};untouched=0;changed=0;diag=[]
    def log(name,c,n,a):
        y=bench.strict(a,ref)
        tally=tallies.setdefault(name,[0,0,0])
        tally[2 if y is None else int(y!=(c,n))]+=1
    for c in range(10):
        batch=[]
        for n in range(10):
            clip=primary.make(c,n,True)
            batch.append(clip)
            x=np.asarray(clip[-1]);b=np.asarray(prior.make(c,n))
            if not np.array_equal(x[:,:137],b[:,:137])or not np.array_equal(x[66:],b[66:]):
                raise ArithmeticError('collateral')
            if n in (1,4):
                if np.array_equal(x,b):raise ArithmeticError('no change')
                changed+=1
            else:
                if not np.array_equal(x,b):raise ArithmeticError('collateral')
                untouched+=1
            if c==n:diag.append(x)
            log('native',c,n,x)
            log('narrow',c,n,np.asarray(narrow.make(c,n)))
            log('jpeg',c,n,bench.raster(clip[-1],'JPEG')[0])
            for key,z in bench.variants(clip[-1]):log(key,c,n,z)
            for deg in (-5,5):
                y=clip[-1].rotate(deg,resample=Image.Resampling.BICUBIC,fillcolor=(245,238,237))
                log('tilt'+str(deg),c,n,np.asarray(y))
        video,raw=bench.encode(batch,40)
        for n,frames in enumerate(video):log('h264_40',c,n,frames[-1])
    assert all(sum(v)==100 for v in tallies.values())
    parts=why.measure(diag,ref)
    assert parts['factorized_pairs']==tallies['native'][0]
    return dict(lock=bench.sha(ROOT/'av_glyph_slab_lock.json'),unchanged=untouched,changed=changed,
        scores=tallies,parts=parts,q38=h.calls,elapsed=time.perf_counter()-start)
if __name__=='__main__':print(json.dumps(experiment(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
