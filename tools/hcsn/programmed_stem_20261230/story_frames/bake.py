"""All weight edits are explicit. No problem-set file is opened by this compiler."""
from pathlib import Path
import sys,json,zlib,base64
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import semantic,refined,composition
from controller import labels,assign,run,OPS,h
def main():
    prior=None;report={}
    for name,fn in [('first',semantic.rule),('revised',refined.rule2),('final',composition.finalrule)]:
        ids=labels(fn)
        w=assign(ids)
        z,meta=run(w)
        assert np.array_equal(z,ids)
        if prior is not None:
            old,p=prior
            count=(p!=ids)
            cols=np.flatnonzero(count.any(0))
            delta=w.view('u4')!=old.view('u4')
            assert not delta[:,:,~count.any(0)].any()
            test=w.copy();test[:,:,cols]=old[:,:,cols]
            assert test.tobytes()==old.tobytes()
            meta.update(changed_words=int(delta.sum()),changed_addresses=int(count.sum()),columns=len(cols),reverted=True)
        meta['actions']={op:int((ids==k).sum()) for k,op in enumerate(OPS)}
        meta['data']=base64.b64encode(zlib.compress(w.tobytes(),9)).decode()
        prior=w,ids
        report[name]=meta
    print(json.dumps(report,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main()
