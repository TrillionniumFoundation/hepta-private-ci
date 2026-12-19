"""Recreate every strictly held-out message and run the local HIA arbiters."""
from pathlib import Path
import json
import platform
import subprocess
import sys
import tempfile

from program import HERE,sha,exchange
from host import prepare,exhaustive
from bench import measure,benchmark
sys.path.insert(0,str(HERE.parent/'graph'))
from confidence import encode,decode,d,X,y,np

BASE = HERE.parent/'graph'


def vote(raw):
    a,m,_ = decode(raw,False)
    weighted = np.eye(27)[a]*m[:,:,None]
    return weighted.sum(axis=1).argmax(1).astype('u1').tobytes()


def messages():
    alias = np.unique(X,axis=0,return_inverse=True)[1]
    seen = np.zeros(len(y),int)
    payload = np.empty((len(y),3),dtype='u1')
    fold_count = 0
    for f,blocks,te in d.splits(True):
        outer = np.concatenate(blocks)
        split = (f%5+1)%5
        link = outer[d.fold[outer]==split]
        fit = outer[(d.fold[outer]!=split)&~np.isin(d.prefix[outer],d.prefix[link])
                    &~np.isin(alias[outer],alias[link])]
        for col in (d.owner,d.prefix,alias):
            assert not np.intersect1d(col[fit],col[link]).size
        inputs = np.r_[link,te]
        sources = sorted(set(map(int,d.source[fit])))
        assert len(sources)==3
        heads = []
        for j,src in enumerate(sources):
            scores = d.scores(d.rebuild(fit[d.source[fit]==src]),inputs)[len(link):]
            packet = encode(scores[:,None,:],False)
            assert len(packet)==len(te)
            payload[te,j] = np.frombuffer(packet,'u1')
            heads.append(scores)
        assert payload[te].tobytes()==encode(np.stack(heads,axis=1),False)
        seen[te] += 1
        fold_count += 1
    assert fold_count==20 and len(y)==15607 and (seen==1).all()
    return payload.tobytes()


def replay(raw,funcs):
    p = vote(raw)
    expected = json.loads((BASE/'confidence.json').read_text())['gap_sum']
    for fn in funcs.values():
        assert b''.join(exchange(fn,raw[i:i+3]) for i in range(0,len(raw),3))==p
    labels = np.frombuffer(p,'u1')
    correct = labels==y
    proof = dict(total=int(correct.sum()),active=int((correct&(y!=0)).sum()),
                 extra=int(((labels!=0)&(y==0)).sum()),digest=sha(p))
    assert proof=={key:expected[key] for key in proof}
    sums = np.zeros((len(y),27),dtype=np.int16)
    for words in np.frombuffer(raw,dtype='u1').reshape(-1,3).T:
        sums[np.arange(len(y)),words//9] += 2*(words%9)+1
    assert (sums.argmax(1)==labels).all()
    tied = int(((sums==sums.max(1,keepdims=True)).sum(1)>1).sum())
    return p,dict(payload=sha(raw),in_bytes=len(raw),out_bytes=len(p),ties=tied,**proof)


def run(repo,timing):
    with tempfile.TemporaryDirectory() as folder:
        (funcs,lib,meta),cold = measure(lambda:prepare(repo,Path(folder)))
        all_inputs,checked = measure(lambda:exhaustive(funcs,lib))
        raw,rebuild = measure(messages)
        (pred,held),cost = measure(lambda:replay(raw,funcs))
        timed = None
        if timing:
            runs = benchmark(lib,funcs,raw,pred,vote)
            timed = dict(cpu_wall_ns=dict(build=cold,audit=checked,regenerate=rebuild,validate=cost),
                         ns_per_case=runs,arch=platform.machine(),python=platform.python_version(),
                         cpu=next((s.partition(':')[2].strip() for s in Path('/proc/cpuinfo').read_text().splitlines()
                                   if s.startswith('model name')),'unknown'),
                         numpy=np.__version__,compiler=subprocess.check_output(
                         ['g++','--version'],text=True).splitlines()[0])
    smoke = bytes([63,54,45,27,27,64,28,27,64,243,1,2,1,2])
    command = [sys.executable,'-B',str(HERE/'serve.py'),repo]
    answer = subprocess.check_output(command,input=raw+smoke)
    assert answer==pred+bytes([5,7,3,255,255])
    return dict(code=meta,all_inputs=all_inputs,held=held),timed


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    result,timing = run(sys.argv[1],'--time' in sys.argv)
    if '--verify' in sys.argv:
        assert result==json.loads((HERE/'results.json').read_text())
        print('ok',file=sys.stderr)
    elif timing is None:
        print(json.dumps(result,sort_keys=True,indent=2))
    if timing is not None:
        print(json.dumps(timing,sort_keys=True,separators=(',',':')))
