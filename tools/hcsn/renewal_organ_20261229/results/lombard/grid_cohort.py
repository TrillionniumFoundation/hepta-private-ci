"""Preserve both frozen bundles and both frozen scorers despite the source's missing 60 rows."""
from pathlib import Path
from collections import Counter
import json,sys
import numpy as np
from grid_check import compare
from grid_second import evaluate
from grid_score import load_parts,validate,pinned
from grid_audio_scan import save
from grid_model import sha

RECEIPT='edc065b10e242d0dde610e864629e8546e6e4d37fd47e975df829751f579d1ef'
def nominal(d,gaps):
    counts=Counter(map(tuple,d['meta'][:,:2].tolist()))
    people=sorted(set(d['meta'][:,0].tolist()))
    extra=[]
    for who in people:
        for mode in (0,1):
            count=counts[(who,mode)]
            if count>50:raise ValueError('not a deficit-only group')
            extra.extend([[who,mode,-1]]*(50-count))
    if len(extra)!=gaps:raise ValueError('cohort mismatch')
    if not extra:return d
    p=dict(d);n=len(p['meta'])
    p['meta']=np.vstack((d['meta'],np.array(extra,dtype='<i4')))
    p['pred']=np.vstack((d['pred'],np.full((gaps,len(d['names'])),-1,dtype=np.int8)))
    p['valid']=np.vstack((d['valid'],np.zeros((gaps,2),dtype=bool)))
    p['permutation']=np.concatenate((d['permutation'],np.arange(n,n+gaps,dtype='<i8')))
    for k in ('meta','pred','valid','permutation'):assert np.array_equal(p[k][:n],d[k])
    return p
def grade(src,private,receipt,emission,dest):
    refs=json.loads(pinned(receipt,RECEIPT))
    a,b=load_parts(src,private,refs,emission)
    assert (len(a['meta']),len(b['meta']))==(1100,940)
    validate(a,0);validate(b,1)
    aa=nominal(a,0);bb=nominal(b,60)
    chk,r,t=compare(aa,bb)
    actual=evaluate(a,b)
    for key in ('hold0','hold1','combined'):
        for group in ('all','p','l'):
            s=t[key][group];o=actual[key][group]
            for name in o['arms']:
                assert s['arms'][name]['correct']==o['arms'][name]['correct']
            for name in o['edited_vs']:
                for field in ('gains','losses','net','speaker_sign'):
                    assert s['edited_vs'][name][field]==o['edited_vs'][name][field]
    chk.update(seal=RECEIPT,observed=actual['primary']['passed'],nominal=t['primary']['passed'],
         both_pass=bool(actual['primary']['passed']and t['primary']['passed']),
         actual_n=2040,nominal_n=2100,missing_counted_as_failures=60)
    save(dest/'scores.json',r);save(dest/'second_score.json',t)
    save(dest/'recorded.json',actual);save(dest/'crosscheck.json',chk)
    for k in ('hold0','hold1','combined'):
        z=r[k]['all']
        print(k,z['n'],{n:v['correct']for n,v in z['arms'].items()},z['edited_vs']['audio'])
    print(chk)
if __name__=='__main__':
    grade(*map(Path,sys.argv[1:]))
