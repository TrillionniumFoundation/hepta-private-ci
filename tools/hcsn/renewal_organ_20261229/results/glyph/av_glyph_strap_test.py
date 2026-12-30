"""Final one-row compatibility diagnostic on the same fixed register."""
import os,sys,time
from pathlib import Path
import json
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import numpy as np
from PIL import Image
import av_glyph_eval as bench
import av_glyph_see as rule
import av_glyph_strap as edit
import av_glyph_slab as parent
import av_media_emit as old
import av_media_read as read
def run(root,elf):
    t=time.perf_counter()
    for prefix in ('av_glyph','av_glyph_pen','av_glyph_slab','av_glyph_strap'):
        path=ROOT/(prefix+'_lock.json')
        info=json.loads(path.read_bytes())
        pins=info['files'] if prefix=='av_glyph' else info['hashes']
        if not all(bench.sha(ROOT/k)==v for k,v in pins.items()):raise ValueError('pin')
        if prefix=='av_glyph'and (bench.sha(elf)!=info['native']or bench.sha(root/'hia_q38.py')!=info['engine']):
            raise ValueError('native')
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    h=CarryNative(elf)
    a=parent.Slab(h);b=edit.Strap(h);bank=read.visual_bank(old.icon_set())
    same=0;scores={};video=[]
    def add(k,v):
        box=scores.setdefault(k,[0,0,0]);box[2 if v is None else int(v!=(c,n))]+=1
    for c in range(10):
        for n in range(10):
            x=np.asarray(a.make(c,n));picture=b.make(c,n);y=np.asarray(picture)
            same+=int(np.array_equal(x,y))
            if not np.array_equal(x[:,129:],y[:,129:]):raise ArithmeticError('digit')
            if c==5:
                if np.array_equal(x,y):raise ArithmeticError('missing edit')
                z=b.make(c,n,True);video.append(z)
                assert np.array_equal(z[-1],picture)
                _,similarity,margin=read.closest(bank[0],read.normalize(read.ink(y)))
            elif not np.array_equal(x,y):raise ArithmeticError('collateral')
            add('clean',bench.strict(y,bank))
            for key,v in bench.variants(picture):add(key,bench.strict(v,bank))
            add('jpeg',bench.strict(bench.raster(picture,'JPEG')[0],bank))
            i,j,dots=rule.panel(y)
            add('geometry',bench.pair(i,j))
            add('geometry_checked',bench.pair(i,j)if j==dots else None)
            for deg in (-5,5):
                z=picture.rotate(deg,resample=Image.Resampling.BICUBIC,fillcolor=(245,238,237))
                add('tilt'+str(deg),bench.strict(np.asarray(z),bank))
    c=5
    decoded,raw=bench.encode(video,40)
    for n,clip in enumerate(decoded):
        add('sandal_h264_40',bench.strict(clip[-1],bank))
    assert same==90 and all(sum(v)==(10 if k.startswith('sandal')else 100)for k,v in scores.items())
    return dict(lock=bench.sha(path),scores=scores,similarity=similarity,margin=margin,identical=same,
        q38=h.calls,elapsed=time.perf_counter()-t)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
