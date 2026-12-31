"""Post-freeze, reference-free identifiability check. Does not affect the scoring protocol."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from rq_frame import frame
from sheet_split import check,sha,write,canonical
def signature(q):
    if q is None:return None
    j,a,x=q
    return (j,a,frozenset((c,op,str(v).lower())for c,op,v in x))
def bounds(folder,output,pin):
    raw=(output/'rq_seal.json').read_bytes()
    check(sha(raw)==pin,'locked')
    seal=json.loads(raw)
    b=(output/'private_predictions.json').read_bytes()
    check(sha(b)==seal['predictions'],'prediction')
    data=json.loads(b);t,q,groups,meta=frame(folder,seal['partition'])
    check(meta==seal['data'] and len(groups)==len(data),'dataset')
    out={}
    for name in ('ewma','expiry','coupled','erase','bag'):
        poss=defaultdict(int);ct=Counter()
        for arms,(key,clean)in zip(data,groups,strict=True):
            if not clean:continue
            main=arms['clock'];other=arms[name]
            ct['rows']+=1
            ct['different_ast']+=int(signature(main)!=signature(other))
            if canonical(main)!=canonical(other):
                ct['different']+=1
                poss[key]+=1
        # Any benefit needs a different prediction. Structural equality alone
        # is insufficient for this bound when SQLite types differ.
        n=len(poss)
        out[name]=dict(count=ct,max_distinct_clusters=n,
            best_single_sided='2^(-'+str(n)+')',can_reach_one_percent=n>=7,
            best_gain_numerator=sum(poss.values()),denominator=meta['clean_n'])
    return dict(partition=seal['partition'],seal=pin,summary=out)
if __name__=='__main__':
    folder=Path(sys.argv[1]);output=Path(sys.argv[2])
    obj=bounds(folder,output,sys.argv[3])
    print(write(output/'rq_witness.json',obj))
    print(json.dumps(obj))
