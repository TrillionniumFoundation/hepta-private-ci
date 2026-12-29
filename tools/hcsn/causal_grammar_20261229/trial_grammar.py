"""Read only a new, fixed set of positions. No free-generation labels are used."""
import sys
from pathlib import Path
import json
import tempfile
import hashlib
import argparse
import numpy as np
from grammar import HERE,role,residual,reader,events,Native,check,digest,save
sys.path.insert(0,str(HERE.parent/'causal_editor_20261229'))
from trial import checked
from editor import paired
from score_bytes import metric


def test(root,op):
    m,f,w,a,u=reader('0.1B')
    rows=[]
    for doc in checked():
        raw=(root/doc['file']).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==doc['sha256'],'book integrity')
        start=len(raw)*3//20
        check(len(raw)//10+513<=start and start+513<=len(raw)//5,'reserved')
        slices=[raw[j:j+65] for j in range(start,start+512,64)]
        ids=np.stack([f.encode(b[:-1]) for b in slices])
        tags=np.array([[role(b[:j]) for j in range(1,65)] for b in slices])
        h,_=m.run(events(ids),native=op)
        base=h@w.T
        change=residual(h,tags,a,u)
        actual=np.stack([np.frombuffer(b[1:],dtype='u1') for b in slices])
        metrics={}
        for name,z in [('base',base),('edit',base+change)]:
            nll,hits=metric(z,actual)
            metrics[name]=dict(nll=float(nll.sum()/512),hits=int(hits.sum()),output=digest(z))
        rows.append(dict(id=doc['id'],tags=digest(tags),changes=int(np.sum(np.abs(change).max(2)>.0001)),
                         **metrics))
    diff=paired([r['edit']['nll']-r['base']['nll'] for r in rows])
    totals={k:dict(nll=float(np.mean([r[k]['nll'] for r in rows])),hits=sum(r[k]['hits'] for r in rows))
            for k in ('base','edit')}
    return dict(size=m.preset,authors=len(rows),targets=len(rows)*512,totals=totals,delta=diff,
                hia=op.report,rows=rows)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('books',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    check(not args.out.exists(),'output')
    with tempfile.TemporaryDirectory() as tmp:
        r=test(args.books,Native(tmp))
        save(args.out,r)
        print(r['totals'],r['delta'])
