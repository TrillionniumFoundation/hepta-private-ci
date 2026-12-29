"""Only the output of QR and HIA reaches the candidate. The reference patch is for comparison."""
import json,sys,tempfile
from pathlib import Path
from time import perf_counter as now
import numpy as np
from .pool import solve,R,check
from .core import Row
from ..intent77_20261228.field import ROWS,FIRST,WIDTH,SIZES,dig,features,physical,paired,decide
from ..intent77_20261228.write import source,open_patch
from ..intent77_20261228.evaluate import acquire


def mapped(c,base,fields,reference):
    u=c[:,FIRST:FIRST+WIDTH]
    factor=(len(c)/WIDTH)**.5
    out={}
    summary={}
    for name,program in zip(('drive','time'),fields):
        w,b=base[name]
        before=w[ROWS].astype(np.float64)
        target=program.copy()
        target[:,0]-=b[ROWS]
        correction=(target/factor-before@u)@u.T
        after=np.ascontiguousarray(before+correction,dtype='<f4')
        out[name]=after
        summary[name]=dict(changed=int(np.count_nonzero(after!=before)),physical_sha256=dig(after),
             different_from_published=int(np.count_nonzero(after.view('<u4')!=reference[name].view('<u4'))),
             spill=float(np.max(abs((after-before)@c[:,:FIRST]))),
             residual=float(np.max(abs(after.astype(float)@u*factor-target))))
    return out,summary


def install(kit,bank,folder):
    with tempfile.TemporaryDirectory() as t:
        restored,centered,meta=solve(folder,Row(t))
    archive=json.loads((R.parent/'hcsn_intent77_20261228/installed.json').read_bytes())
    # Two passes: all physical patches are determined before loading any evaluation label.
    patches={}
    report={}
    for size in SIZES:
        c,base=source(kit/'drive',size)
        reference=open_patch(kit/'patch',size,archive[size])
        patches[size]={}
        report[size]={}
        for method,fields in [('ref',restored),('no_ref',centered)]:
            weights,log=mapped(c,base,fields,reference)
            for key in weights:
                if method=='ref':check(not log[key]['different_from_published'],'physical identity')
                check(max(log[key]['spill'],log[key]['residual'])<1e-5,'DCT protection')
            patches[size][method]=weights
            report[size][method]=dict(physical=log)
    _,texts,gold=acquire(bank)
    x=features(texts)
    for size in SIZES:
        c,base=source(kit/'drive',size)
        previous={}
        for name in ('drive','time'):
            w,_=base[name]
            previous[name]=w[ROWS].copy()
            check(dig(w)==archive[size][name]['parent_tensor'],'parent')
        scores={}
        for method,patch in patches[size].items():
            log=report[size][method]
            for key in patch:
                w,b=base[key]
                w[ROWS]=patch[key]
                if method=='ref':check(dig(w)==archive[size][key]['post_tensor'],'full field')
            y=paired(*physical(x,c,base))
            order,margin=decide(y)
            scores[method]=(y,order)
            for key in patch:
                w,_=base[key]
                w[ROWS]=previous[key]
                check(dig(w)==archive[size][key]['parent_tensor'],'undo')
            log.update(n=len(x),correct=int((order[:,0]==gold).sum()),
                       close=int((margin<=1e-4).sum()),scores_sha256=dig(np.ascontiguousarray(y)),
                       restored=True,ranking=dig(np.ascontiguousarray(order.astype('<i4'))))
        a,p=scores['ref']
        b,q=scores['no_ref']
        report[size]['ablation']=dict(different_decisions=int(np.count_nonzero(p[:,0]!=q[:,0])),
            changed_score_rows=int((a!=b).any(axis=1).sum()),max=float(abs(a-b).max()),
            accurate_delta=int(((p[:,0]==gold).sum()-(q[:,0]==gold).sum())))
    return dict(**meta,models=report)


if __name__=='__main__':
    print(json.dumps(install(*map(Path,sys.argv[1:4])),indent=2,allow_nan=False))
