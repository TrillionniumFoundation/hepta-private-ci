"""Post-hoc, separately pinned test. No update to the frozen observer."""
import os,sys,time,resource,json
from pathlib import Path
from hashlib import sha256
for x in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[x]='1'
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import av_glyph_eval as evals
import av_glyph_emit as old
import av_glyph_pen as new
import av_glyph_why as why
import av_media_emit as legacy
import av_media_read as read
import numpy as np
from PIL import Image
def run(root,elf):
    tic=time.perf_counter()
    lock=ROOT/'av_glyph_pen_lock.json'
    spec=json.loads(lock.read_bytes())
    base=json.loads((ROOT/'av_glyph_lock.json').read_bytes())
    for k,v in (spec['hashes']|base['files']).items():
        if evals.sha(ROOT/k)!=v:raise ValueError('pin')
    if evals.sha(root/'hia_q38.py')!=base['engine']or evals.sha(elf)!=base['native']:raise ValueError('native')
    sys.path.insert(0,str(root))
    from hia_q38 import CarryNative
    h=CarryNative(elf)
    saved=old.Wardrobe(h)
    nibs={k:new.Pen(h,tip=k)for k in ('elliptic','round')}
    icons=legacy.icon_set();bank=read.visual_bank(icons)
    results={};seen=0
    for kind in ('thin','elliptic','round','font_control','rollback'):
        if kind=='rollback':restored=old.Wardrobe(h)
        counts={};diagonal=[];ledger=sha256()
        def score(key,x,c,n):
            pred=evals.strict(x,bank)
            z=counts.setdefault(key,[0,0,0])
            z[2 if pred is None else int(pred!=(c,n))]+=1
        for c in range(10):
            batch=[]
            for n in range(10):
                initial=saved.make(c,n)
                if kind=='thin':subject=initial
                elif kind=='font_control':
                    a=np.asarray(initial).copy();a[:66,137:]=np.asarray(legacy.picture(icons,c,n))[:66,137:]
                    subject=Image.fromarray(a)
                elif kind=='rollback':
                    subject=restored.make(c,n)
                else:subject=nibs[kind].make(c,n)
                x=np.asarray(subject)
                reference=np.asarray(initial)
                if not np.array_equal(reference[:,:137],x[:,:137])or not np.array_equal(reference[66:],x[66:]):
                    raise ArithmeticError('non-digit modification')
                ledger.update(x.tobytes())
                if c==n:diagonal.append(x)
                score('native',x,c,n)
                score('jpeg',evals.raster(subject,'JPEG')[0],c,n)
                for key,y in evals.variants(subject):
                    if key in ('down2','down4','cover_icon','cover_number','flip_icon','flip_both_panels'):
                        score(key,y,c,n)
                # Small affine changes, fixed in advance, keep the coordinate system.
                score('tilt3',np.asarray(subject.rotate(3,resample=Image.Resampling.BICUBIC,fillcolor=(248,245,242))),c,n)
                if kind=='elliptic':batch.append(nibs[kind].make(c,n,True))
            if batch:
                dec,_=evals.encode(batch,40);seen+=len(dec)
                for n,q in enumerate(dec):
                    if not np.array_equal(np.asarray(batch[n][-1]),np.asarray(nibs[kind].make(c,n))):raise ArithmeticError('time alias')
                    score('h264_40',q[-1],c,n)
        summary=why.measure(diagonal,bank)
        assert summary['factorized_pairs']==counts['native'][0]
        assert all(sum(a)==100 for a in counts.values())
        results[kind]=dict(scores=counts,parts=summary,ledger=ledger.hexdigest())
    assert results['thin']==results['rollback'] and seen==100
    return dict(arms=results,lock=evals.sha(lock),q38=h.calls,time_s=time.perf_counter()-tic,
      cpu_s=time.process_time(),largest_child_kib=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
