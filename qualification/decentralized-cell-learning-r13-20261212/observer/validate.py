"""Shadow replay using consent fixtures and only anonymized public task projections."""
import json
from pathlib import Path
import sys
from host import Observer, hashlib
import os

for name in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:
    os.environ[name]='1'
import numpy as np

schema = hashlib.sha256(b'public-trace.first.61.27.v1').digest()
f = np.load(Path(__file__).resolve().parents[1]/'wsp'/'cases.npz')
X = f['X'].astype('i8')
y, account, teacher, fold, prefix = f['Z'].T
code = X @ (1 << np.arange(61))
A = np.column_stack([X,np.ones(len(X))])
B = np.eye(27)[y]
n = len(y)

def rejected(error, fn, *args):
    try:
        fn(*args)
    except error:
        return
    raise AssertionError((error,fn))

def check(exe):
    # A revocation cannot implicitly publish the pending rows of another account.
    mixed = Observer(exe,schema)
    for who in [0,1]:
        for role in ["user","provider"]:
            mixed.decide(who,0,0,role,True)
        mixed.observe(who,0,0,0,1,2)
    mixed.decide(0,0,0,'provider',False)
    assert mixed.predict(1,0,0,1) is None and mixed.flush()[0]==1
    assert mixed.predict(1,0,0,1)==2
    mixed.close()
    node = Observer(exe,schema)
    # Only consent fixtures. No external user or provider participated.
    for u,p in sorted(set(zip(account.tolist(),teacher.tolist()))):
        node.decide(u,p,0,'user',True)
        rejected(PermissionError,node.observe,u,p,0,0,1,2)
        node.decide(u,p,0,'provider',True)
    def key(j):
        return int(account[j]),int(teacher[j]),0
    rejected(ValueError,node.observe,*key(0),1,1<<61,0)
    rejected(ValueError,node.observe,*key(0),1,1,27)
    rejected(ValueError,node.predict,*key(0),'text')
    assert node.predict(*key(0),int(code[0])) is None
    order = np.arange(n)
    guesses = []
    history = []
    unmatched = 0
    for start in range(0,n,128):
        ids = order[start:start+128]
        guesses.extend(node.predict(*key(j),int(code[j])) for j in ids)
        if start:
            w = np.linalg.solve(A[:start].T@A[:start]+4*np.eye(62),A[:start].T@B[:start])
            unmatched += int(np.sum((A[ids]@w).argmax(1) != guesses[-len(ids):]))
        for j in ids:
            args = (*key(j),int(j),int(code[j]),int(y[j]))
            assert node.observe(*args)
            if j==0:
                rejected(ValueError,node.observe,*key(0),0,int(code[0]),int((y[0]+1)%27))
            assert not node.observe(*args)
        size,h = node.flush()
        assert size == start+len(ids)
        history.append(h)
    assert all(v is None for v in guesses[:128])
    assert unmatched==0
    arr=np.array(guesses[128:])
    sample = np.flatnonzero(account != account[0])[:512]
    before = [node.predict(*key(j),int(code[j])) for j in sample]
    for p in sorted(set(teacher[account==account[0]].tolist())):
        node.decide(int(account[0]),p,0,'user',False)
        rejected(PermissionError,node.decide,int(account[0]),p,0,'user',True)
        rejected(PermissionError,node.predict,int(account[0]),p,0,0)
    a = node.flush()
    after = [node.predict(*key(j),int(code[j])) for j in sample]
    ref = Observer(exe,schema)
    for j in np.flatnonzero(account != account[0])[::-1]:
        for role in ['user','provider']:
            ref.decide(*key(j),role,True)
        ref.observe(*key(j),int(j),int(code[j]),int(y[j]))
    assert a==ref.flush() and a[1]!=history[-1]
    assert after==[ref.predict(*key(j),int(code[j])) for j in sample]
    result=dict(pending_isolation=True, observed=n, rejected_replays=n, cold=128, batches=len(history), evaluated=len(arr),
                correct=int(np.sum(arr==y[128:])), always_wait=int(np.sum(y[128:]==0)),
                float_reference_mismatches=unmatched,
                prequential_sha=hashlib.sha256(arr.astype('u1').tobytes()).hexdigest(),
                installed=history[-1], after_revoke=a[1], removed=n-a[0], reverse_order_retrain=True,
                changed_in_512=sum(x!=z for x,z in zip(before,after)))
    ref.close()
    node.close()
    rejected(RuntimeError,node.flush)
    return result

if __name__=='__main__':
    if not __debug__:raise RuntimeError("enable assertions")
    print(json.dumps(check(sys.argv[1]),sort_keys=True,indent=2))
