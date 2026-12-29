"""Matched context capacity across full neural widths. No adaptive counts."""
import argparse
import sys
from pathlib import Path
import json
import tempfile
import time
import hashlib
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'causal_editor_20261229')]
from trial import checked
from editor import paired
from byte_model import load,events,check,digest,save,Native,SIZES
from english import Field
from score_bytes import metric


def run(size,books,folder,op):
    start=time.monotonic()
    m,f,w=load(size)
    light=Field(1024)
    check(np.array_equal(f.y[:1024],light.y) and
          all(f.index[k]==v for k,v in light.index.items()),'matched coordinates')
    docs=checked()
    arms={'fixed':light}
    if m.d!=1024: arms['native']=f
    rows=[]
    for doc in docs:
        raw=(books/doc['file']).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==doc['sha256'],'book')
        k=len(raw)//10
        seq=[raw[j:j+65] for j in range(k,k+512,64)]
        check(all(len(x)==65 for x in seq) and k+513<=len(raw)//5,'overlap')
        rows.append((doc['id'],seq))
    results=[]
    for i in range(0,len(rows),2):
        batch=rows[i:i+2]
        windows=[x for _,blocks in batch for x in blocks]
        target=np.stack([np.frombuffer(b[1:],dtype='u1') for b in windows])
        outputs=[]
        for name,field in arms.items():
            ids=np.stack([field.encode(b[:-1]) for b in windows])
            h,_=m.run(events(ids),native=op)
            y=h@w.T
            paths={'readout':y,'rule':field.y[ids]}
            val={tag:metric(z,target) for tag,z in paths.items()}
            for j,(author,_) in enumerate(batch):
                ix=slice(j*8,j*8+8)
                outputs.append(dict(book=author,arm=name,inputs=digest(ids[ix]),scores=digest(y[ix]),
                   losses={tag:float(loss[ix].sum()/512) for tag,(loss,_) in val.items()},
                   top={tag:int(hits[ix].sum()) for tag,(_,hits) in val.items()}))
        results.extend(outputs)
        print(i+len(batch),time.monotonic()-start,flush=True)
    check(op.report['pairs']==m.d*m.layers*len(rows)*len(arms)*512,'native count')
    check(not folder.exists(),'output')
    save(folder,dict(size=size,weight=digest(w),results=results,hia=op.report,seconds=time.monotonic()-start))


def report(folder):
    data={}
    ids=[doc['id'] for doc in checked()]
    out={}
    for size in SIZES:
        raw=json.loads((folder/(size+'.json')).read_bytes())
        check(raw['size']==size,'size')
        for mode in ('fixed','native') if size!='0.1B' else ('fixed',):
            rows=[v for v in raw['results'] if v['arm']==mode]
            check([v['book'] for v in rows]==ids,'authors')
            if mode=='fixed':
                signature=[v['inputs'] for v in rows]
                if size=='0.1B': canonical=signature
                check(canonical==signature,'identical inputs')
            y,p=[np.array([r['losses'][a] for r in rows]) for a in ('readout','rule')]
            data[size,mode]=y,p
            if mode=='fixed': check(np.array_equal(p,data['0.1B','fixed'][1]),'rule')
            key=size+'_'+mode
            out[key]=dict(nll=float(y.mean()),rule=float(p.mean()),against_rule=paired(y-p),
                         compared_to_small=paired(y-data['0.1B','fixed'][0]))
            if mode=='native':
                out[key]['full_minus_fixed']=paired(y-data[size,'fixed'][0])
                out[key]['rule_full_minus_fixed']=paired(p-data[size,'fixed'][1])
    print(json.dumps(out,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=(*SIZES,'report'))
    p.add_argument('--books',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    if args.mode=='report':
        report(args.out)
    else:
        with tempfile.TemporaryDirectory() as tmp:
            run(args.mode,args.books,args.out,Native(tmp))
