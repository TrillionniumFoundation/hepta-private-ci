"""Choose sparse direct weight assignments using only the model's cross-view decisions."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import sys,gzip,json
from edits import (load,updates,fold,field,encode,predict,digest,HERE,
                   CONVERT,serialize,LABELS,np,CHANGES)

def require(ok):
    if not ok:
        raise ValueError('invalid source or candidate')

def read(path,part):
    raw=gzip.decompress(Path(path).read_bytes())
    require(sha256(raw).hexdigest()==json.loads((HERE/'SOURCE.json').read_bytes())['views'][part])
    return json.loads(raw)

def frozen():
    p=json.loads((HERE/'PATCHES.json').read_bytes())
    require(p==dict(convert=CONVERT,patches=updates()))
    return p['patches']

def utility(en,zh):
    if zh<0:
        return 0
    if en<0:
        return -1
    return 4 if en==zh else -4

def compare(en,before,after):
    diffs=[utility(a,c)-utility(a,b) for a,b,c in zip(en,before,after,strict=True)]
    return dict(delta=sum(diffs),gains=sum(d>0 for d in diffs),losses=sum(d<0 for d in diffs),
            changed=sum(int(b!=c) for b,c in zip(before,after,strict=True)))

def evolve(rows):
    initial=load()
    blks=frozen()
    require(all(len(r)==3 and all(type(s)==str for s in r) for r in rows))
    order=sorted(rows,key=lambda r:sha256(b'hcsn-unlabeled-field-v1\0'+r[0].encode()).digest())
    require(len({r[0] for r in rows})==len(rows))
    probes=[(a,fold(b)) for _,a,b in order]
    # First half ranks each candidate, second half is reused as a consistency filter.
    # Neither partition estimates population risk.
    mid=len(probes)//2
    targets=[predict(encode(a,initial),initial) for a,_ in probes]
    base=[encode(b,initial) for _,b in probes]
    first=[predict(x,initial) for x in base]
    current=first.copy()
    # Independent sparse delta for each row, compiled directly from the patch.
    sparse={}
    for name,patch in blks.items():
        fragment={'lex':{'zh':patch}}
        sparse[name]={}
        for i,(_,sentence) in enumerate(probes):
            z=encode(sentence,fragment)
            if (z>base[i]).any():
                sparse[name][i]=z
    path=[]
    chosen=[]
    discarded=[]
    calls=0
    x=base.copy()
    while len(chosen)+len(discarded)<len(blks):
        summaries={}
        proposals={}
        for name in sorted(set(blks)-set(chosen)-set(discarded)):
            new=current.copy()
            for i,v in sparse[name].items():
                if (v>x[i]).any():
                    new[i]=predict(np.maximum(v,x[i]),initial)
                    calls+=len(v)*378
            summaries[name]=compare(targets[:mid],current[:mid],new[:mid])
            proposals[name]=new
        winner=min(summaries,key=lambda name:(-summaries[name]['delta'],summaries[name]['losses'],name))
        dev=summaries[winner]
        trial=proposals[winner]
        audit=compare(targets[mid:],current[mid:],trial[mid:])
        joint=compare(targets,current,trial)
        # Require strict improvement in both partitions, and no new disagreement
        # whose previous decision was an exact non-null cross-view match.
        protected=sum(int(a==b and a>=0 and c!=b) for a,b,c in zip(targets,current,trial,strict=True))
        accepted=dev['delta']>0 and audit['delta']>0 and protected==0
        prev=digest(field(initial,blks,chosen))
        proposal=field(initial,blks,chosen+[winner])
        if accepted:
            chosen.append(winner)
            current=trial
            for i,v in sparse[winner].items():
                x[i]=np.maximum(v,x[i])
        else:
            discarded.append(winner)
        newfield=field(initial,blks,chosen)
        require(digest(newfield)==(digest(proposal) if accepted else prev))
        path.append(dict(candidates=summaries,attempt=winner,accepted=accepted,prior=prev,
                  proposed=digest(proposal),after=digest(newfield),confirm=audit,joint=joint,
                  protected_regressions=protected))
    final=field(initial,blks,chosen)
    require(final==field(initial,blks,chosen[::-1]))
    # Recreate every accepted parent by dropping the descendant, not by subtracting entries.
    remaining=list(chosen)
    for fact in reversed(path):
        require(fact['after']==digest(field(initial,blks,remaining)))
        if fact['accepted']:
            require(remaining.pop()==fact['attempt'])
        require(fact['prior']==digest(field(initial,blks,remaining)))
    require(not remaining and digest(initial)==path[0]['prior'])
    for i,(a,b) in enumerate(probes):
        xp=encode(b,final)
        require(np.array_equal(x[i],xp) and predict(xp,final)==current[i])
    return dict(schema=1,origin=digest(initial),child=digest(final),handwritten=digest(blks),
      inputs=len(rows),first_half=mid,attempts=path,accepted=chosen,rejected=discarded,
      off_domain=sum(np.array_equal(a,b) for a,b in zip(base,x,strict=True)),
      weak_delta=compare(targets,first,current),verified_rollbacks=len(chosen),
      calls_in_sparse_trials=calls,authority='DENY_ALL',executed=False,production=False)

if __name__=='__main__':
    print(json.dumps(evolve(read(sys.argv[1],'inputs')),sort_keys=True,indent=1,allow_nan=False))
