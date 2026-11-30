"""Describe the same price-shape arms on the two already examined EPFL Challenge B cells."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import zipfile
import numpy as np

from force_epfl import summarize
from force_fit import arrays,scores
from full_price_force import attach,basis,module,score_price


def main():
    ap=argparse.ArgumentParser()
    for s in ['pricing','pde-component','frozen','old-fits','archive','output']:
        ap.add_argument('--'+s,type=Path,required=True)
    args=ap.parse_args()
    with args.archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()=='5620feec68952003e8e9ea7358241f8f865ddad9627ce896fe954f9fcd6b8946'
    pde=module('price_curve_for_external',args.pde_component)
    tab=basis(pde,pde.reference(args.pricing))
    pars=json.loads(args.frozen.read_text());old=json.loads(args.old_fits.read_text())
    out={}
    with zipfile.ZipFile(args.archive) as z:
        path=sorted(n for n in z.namelist() if re.fullmatch('Challenge_BBPdataset/[^/]+/train/train3/[^/]+[.]asc',n))
        for cell in sorted(set(n.split('/')[1] for n in path)):
            data=[summarize(z,n)[1] for n in path if n.split('/')[1]==cell]
            rec={}
            for h in [1,2,5]:
                rr=np.vstack([e[h] for e in data if e is not None and len(e[h])])
                bins,idx=np.unique(rr[:,:3].astype(int),axis=0,return_inverse=True)
                y=rr[:,3]
                gr=attach(arrays(np.c_[bins,np.bincount(idx),np.bincount(idx,weights=y),np.bincount(idx,weights=y*y)]),tab)
                a={k:score_price(gr,h,m) for k,m in pars[str(h)]['arms'].items()}
                for k in ['independent','constrained','constant']:
                    a['empirical_'+k]=scores(gr,h,old[str(h)][k])
                rec[str(h)]=a
            out[cell]=rec
    args.output.write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')
    print([(c,a['1']['full']['nll'],a['1']['drop_E']['nll'],a['1']['drop_P']['nll']) for c,a in out.items()])


if __name__=='__main__':
    main()
