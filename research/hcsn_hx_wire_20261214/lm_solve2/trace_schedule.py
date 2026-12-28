"""Validate longer causal-trace runs with cosine annealing."""
from trace_fit import fit, Eligibility, train, data, Path, sys, mixer, clock, json

SEARCH=[
    (144,32,8.,1,.65),(160,32,12.,1,.65),(176,32,9.,1,.5),
    (224,24,8.,1,.65),(288,16,8.,1,.65),(224,24,12.,1,.8),
    (224,24,12.,1,.45),(224,24,8.,2,.5)
]

if __name__=="__main__":
    x,valid,_,_=train.read(Path(sys.argv[1]))
    rows=data.windows(x)
    op,tag,reader=mixer("put")
    elig=Eligibility("put")
    result=[]
    for setting in SEARCH:
        begin=clock()
        p=fit(op,tag,reader,elig,rows,13,*setting,cosine=True)
        v,_=train.evaluate(op,reader,p,valid)
        rec=dict(settings=setting,val=float(v.mean()),cpu_s=clock()-begin)
        print(rec,flush=True)
        result.append(rec)
        Path(sys.argv[2]).write_text(json.dumps(result,allow_nan=False,indent=2)+"\n")
