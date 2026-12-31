"""Post-hoc comparison of two repetitions from the same source. No per-source export."""
from pathlib import Path
import sys,json
import numpy as np
from grade_fresh import load,need


def cases(a,b):
    return [int(x.sum())for x in (a&b,a&~b,~a&b,~a&~b)]


def run(folder):
    idx,book,stamp=load(folder)
    where={i:j for j,i in enumerate(idx)}
    report={}
    for condition in ('clean','noise'):
        out={}
        for head in ('native','small'):
            block={}
            for tag in ('prior','main'):
                v=book[condition+'_'+head+'_'+tag]
                row={}
                for d in [6,8]:
                    refs=[(g*10+d,480+2*g+int(d==8))for g in range(48)]
                    matched=[(where[p],where[q])for p,q in refs if p in where and q in where]
                    need(len(matched)>0)
                    i,j=np.array(matched).T
                    detail={}
                    for t,key in [(0,'forced'),(1,'candidate')]:
                        a,b=v[i,t],v[j,t]
                        hit=cases(a==d,b==d)
                        wrong=cases(a==14-d,b==14-d)
                        detail[key]=dict(correct=hit,swapped=wrong,
                            count_37=np.bincount(a.astype(int)+1,minlength=11).tolist(),
                            count_43=np.bincount(b.astype(int)+1,minlength=11).tolist())
                    row[d]=dict(groups=len(matched),cases=detail)
                block[tag]=row
            out[head]=block
        report[condition]=out
    return dict(digest=stamp,repeated=report)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
