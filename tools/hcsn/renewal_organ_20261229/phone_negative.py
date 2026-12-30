"""Negative feedback changes the feasible set. It does not identify the correct target."""
import sys,json,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import phone_guards as g
from phone_cone import check,Bins,valid
from sem_frozen import paired,grade,file_sha

# Minimum physical score is >= -121 * 2**48. Sentinel is strictly lower.
SENTINEL=-(1<<60)
def duel(p,s,i,j):
    # Ask for j instead of i in this two-way race. Other classes unconstrained.
    def reduced(x):
        return [int(z) if h in (i,j) else SENTINEL for h,z in enumerate(x)]
    return reduced(p),reduced(s),j

def candidates(row,p,s,feedback):
    ranking=np.argsort(-row,axis=1,kind='stable')
    a,b=ranking[:,:2].T
    pos=[]
    neg=[]
    for j in range(10):
        ids=np.flatnonzero((a==j)&~feedback)
        if len(ids):
            margins=row[ids,j]-row[ids,b[ids]]
            t=ids[np.argmin(margins)]
            neg.append((j,int(b[t]),int(t),duel(p[t],s[t],j,int(b[t]))))
    for t in np.flatnonzero(feedback):pos.append((p[t].tolist(),s[t].tolist(),int(a[t])))
    return pos,neg

def solve(archive):
    obj=Bins(10,128)
    obj.build(archive)
    return obj.best()

def step(current,X,old,answer):
    t0=time.monotonic()
    p,s=g.endpoints()
    a,b=X@p.T,X@s.T
    r=np.array(current)
    scores=(128-r)*a+r*b
    y=scores.argmax(1)
    bit=answer(y.copy())
    check(bit.shape==(len(X),) and bit.dtype==np.bool_,'one bit')
    pos,neg=candidates(scores,a,b,bit)
    old.extend(pos)
    check(valid(old,current,128),'precondition')
    retained=[]
    skipped=[]
    for i,j,t,challenge in neg:
        check(not valid([challenge],current,128),'not a new constraint')
        proposal=solve(old+[challenge])
        if proposal is None:skipped.append([i,j])
        else:
            retained.append([i,j,t])
            old.append(challenge)
    after=solve(old)
    check(after is not None and valid(old,after,128),'postcondition')
    v=(128-np.array(after))*a+np.array(after)*b
    y2=v.argmax(1)
    check(np.array_equal(y[bit],y2[bit]),'protected prior answer')
    for i,j,t in retained:
        check(y2[t]!=i and v[t,j]-v[t,i]>=int(i<j),'duel')
    if retained:check(current!=after,'strict progress')
    return after,dict(steps=after,positive=len(pos),prior_bits=len(y),
         accepted=[item[:2] for item in retained],rejected=skipped,
         changed=int((y2!=y).sum()),constraints=len(old),protected_losses=0,
         seconds=time.monotonic()-t0)

def run(base,library,reference,out):
    out.mkdir(mode=0o700)
    start=time.monotonic()
    lib=g.runtime(library)
    sets=g.data(base)
    profiles=json.loads(reference.read_bytes())
    profiles={k:profiles[k] for k in ('parent','spectrum','positive','blind','round4')}
    expected={}
    history=[]
    tickets=[]
    versions={}
    orig=g.ZERO
    current=orig
    for i,k in enumerate(g.SPLITS[:4],1):
        X,truth=sets[k]
        submitted=g.dispatch(lib,X,current)
        def feedback(v):
            check(np.array_equal(v,submitted),'observed parent')
            return v==truth
        r,record=step(current,X,history,feedback)
        key='negative'+str(i)
        versions[key]=g.snapshot(out,key,r)
        artifact=out/(key+'.json')
        decoded=json.loads(artifact.read_bytes())
        restored=tuple(decoded['steps'])
        check(np.array_equal(g.merge(*g.endpoints(),restored),decoded['rows']),'rows')
        child=g.dispatch(lib,X,restored)
        record['details']=paired(child,submitted,truth)
        check(not record['details']['losses'],'new positives')
        expected[k]=(X[submitted==truth],submitted[submitted==truth])
        count=0
        for sub,target in expected.values():
            if len(target):
                check(np.array_equal(g.dispatch(lib,sub,restored),target),'native retention')
                count+=len(target)
        record['verified_answers']=count
        check(np.array_equal(g.dispatch(lib,X,current),submitted),'restore')
        tickets.append(record)
        profiles[key]=r
        current=r
    X,y=sets['B']
    controls={k:g.dispatch(lib,X,r) for k,r in profiles.items()}
    scores={k:dict(correct=grade(v,y)['correct'],macro=grade(v,y)['macro'],vs_first=paired(
        v,controls['negative1'],y),vs_original=paired(v,controls['parent'],y),
        vs_fixed=paired(v,controls['round4'],y),vs_positive=paired(v,controls['positive'],y))
        for k,v in controls.items()}
    path=[scores['negative'+str(i)] for i in range(1,5)]
    return dict(steps=tickets,versions=versions,final_rank=scores,reference=file_sha(reference),
         native_library=g.LIB,feedback_bits=sum(a['prior_bits'] for a in tickets),gradient_steps=0,
         passes=all(path[-1][m]>path[0][m] for m in ('macro','correct')),
         monotone=all(right[m]>=left[m] for left,right in zip(path,path[1:]) for m in ('macro','correct')),
         elapsed=time.monotonic()-start)

if __name__=='__main__':
    print(json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
