"""Matched independent pairs, theoretical adaptation premiums and realized counterfactuals."""
import json
import math
from pathlib import Path
import numpy as np

from confidence import envelope,joint
from decision_value import risk
from semantic_eval import collapse
from window_control import BITS,schedule,require


def run(train,test,folder,base,baseline,extra,additional,out):
    from proper_study import data
    from semantic_fit import panel,seal
    groups={'train':panel(train,'train')[1].mean(0),'separate_people':panel(test,'eval')[1].mean(0),
            'additional':data(folder,'additional').mean(0),'original':data(folder,'original').mean(0)}
    newer=json.loads(additional.read_bytes())
    require(seal(baseline)==newer['baseline'],"binding")
    old=json.loads(baseline.read_bytes())
    report={}
    for root,rows in [(base,old['policies']),(extra,newer['extra'])]:
        for name,r in rows.items():
            if not (name in ('hierarchy','factor') or name.endswith('_both')):
                continue
            path=root/(name+'.npz')
            require(seal(path)==r['file'],"state")
            with np.load(path,allow_pickle=False) as arc:
                p=arc['p']
                a,b=risk(arc['feedback']),risk(arc['preset'])
            pair=np.empty((256,4,2,2))
            for j in range(4):
                for s in (0,1):
                    for y in (0,1):
                        pair[:,j,s,y]=p[:,BITS[:,None,j]*2+BITS[None,:,j]==2*s+y].sum(1)
            f,h,u=envelope(pair)
            q=joint(pair)
            cf=collapse(schedule(q))
            cp=collapse(schedule(q,'preset'))
            lf=risk(cf)
            lp=risk(cp)
            val=lambda x,y:(x*y).sum((1,2))
            gap=val(q,lp)-val(q,lf)
            error=max(abs(f.min(1)-val(q,lf)).max(),abs(h.min(1)-val(q,lp)).max())
            require(error<1e-13 and gap.min()>-1e-13 and (gap-u.max(1)).max()<1e-13,'envelope')
            m=val(p,b)-val(p,a)
            require(m.min()>-1e-13,'full')
            stats=dict(error=float(error),positive_history=int((gap>1e-12).sum()),
                 positive_full=int((m>1e-12).sum()),panels={})
            for label,t in groups.items():
                w=t.sum((1,2))
                def ratio(d,xx,yy):
                    return math.log((w@val(d,xx))/(w@val(d,yy)))
                def true(xx,yy):
                    return math.log((t*xx).sum()/(t*yy).sum())
                stats['panels'][label]=dict(independent_mass=float(w@(gap>1e-12)),
                     full_mass=float(w@(m>1e-12)),independent_ce=ratio(q,lp,lf),
                     upper=float(math.log1p(w@u.max(1)/(w@val(q,lf)))),
                     full_ce=ratio(p,b,a),cross_model_ce=ratio(p,lp,lf),
                     independent_realized=true(lp,lf),full_realized=true(b,a))
            report[name]=stats
    with out.open('x') as f0:
        print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False),file=f0)


if __name__=='__main__':
    import sys
    run(*(Path(x) for x in sys.argv[1:]))
