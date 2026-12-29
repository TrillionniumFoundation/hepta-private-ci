"""Second implementation of scalar PPM paths and lag2 reference comparison."""
from pathlib import Path
import argparse
import json
import math
from collections import Counter
import numpy as np
from crosslex import sources,check_files,make_parent,TARGETS,block_scores,need,Counts,ppm
from replay import predict,prefix


def reference_context(past,support):
    # Unoptimized full scan from the beginning, no persistent count state.
    contexts=[]
    for k in range(min(5,len(past)),-1,-1):
        counts=Counter()
        for tape in (past,support):
            for j in range(k,len(tape)):
                if k==0 or tape[j-k:j]==past[-k:]:
                    counts[tape[j]]+=1
        contexts.append(counts)
    return contexts


def reference_symbol(rows,y,method):
    # Explicit escape recursion for a single symbol. Exclusion uses a boolean vector.
    excluded=np.zeros(256,bool)
    p=1.
    for counter in rows:
        mass=[value for b,value in counter.items() if not excluded[b]]
        if not mass:continue
        n=math.fsum(mass)
        r=len(mass)
        if method=='C':
            escape=r/(n+r)
            q=counter.get(y,0)/(n+r)
        else:
            escape=.5*r/n
            q=(counter.get(y,0)-.5)/n
        for b in counter:
            excluded[b]=True
        if y in counter:
            return p*q/(1-escape if excluded.all() else 1)
        p*=escape
    return p/(256-int(excluded.sum()))


def check_ppm(block):
    highest=0.
    tests=0
    for with_support in (False,True):
        history=Counts()
        support=block[:64] if with_support else b''
        history.feed(support)
        data=block[64:]
        for j in range(320):
            history.append(data[max(0,j-5):j],data[j])
            if j not in (0,1,4,5,31,32,63,64,127,128,255,256,319):
                continue
            rows=reference_context(data[:j+1],support)
            scored=history.context(data[max(0,j-4):j+1])
            need(list(reversed(scored))==rows,'context counts')
            distributions=ppm(reversed(scored))
            for method,dist in zip('CD',distributions):
                oracle=np.asarray([reference_symbol(rows,k,method) for k in range(256)])
                highest=max(highest,float(abs(oracle-dist).max()))
                tests+=1
    return highest,tests


def run(folder):
    check_files()
    f,tables,_=make_parent()
    raw=np.array(tables)
    primary_gap=ppm_gap=0.
    windows=ppm_distributions=0
    for _,blocks in sources(folder):
        for b in blocks:
            support=prefix(b[:64])
            scalar=predict(f.index,tables,b,support,support)
            oracle=np.stack([scalar[start:stop].mean(0) for start,stop in TARGETS])
            result,_=block_scores(b,f.index,raw)
            primary_gap=max(primary_gap,float(abs(result[:,0:4]-oracle[:,[0,7,2,3]]).max()))
            windows+=1
        for pos in sorted({0,len(blocks)//2,len(blocks)-1}):
            gap,count=check_ppm(blocks[pos])
            ppm_gap=max(ppm_gap,gap)
            ppm_distributions+=count
    need(primary_gap<1e-12 and ppm_gap<1e-13,'score mismatch')
    return dict(all_shared_arms=4,windows=windows,means=windows*5*4,max_lag2_gap=primary_gap,
                scalar_ppm_distributions=ppm_distributions,scalar_ppm_cells=ppm_distributions*256,
                max_ppm_gap=ppm_gap)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('development_dir',type=Path)
    print(json.dumps(run(ap.parse_args().development_dir),sort_keys=True,indent=2))
