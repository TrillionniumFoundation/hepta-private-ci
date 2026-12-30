"""Consume the same locked weights, without a label reader or a per-ablation computation."""
import sys
from pathlib import Path
import numpy as np
from deploy import snapshot,score,allow
import experiment as X

def run(root):
    versions=[snapshot(k) for k in range(11)]
    hashes=[X.sha(m.binary()) for m in versions]
    assert hashes==X.load('CHECK.json')['digests']
    assert all(score(None,m) is None and not allow(None,m) for m in versions)
    proof={}
    for name,tag in (('DEV','dev'),('BLIND','new')):
        d=X.load(name+'.json')
        data=X.data(root,tag)
        assert X.sha(X.pack(data))==d['inputs' if tag=='new' else 'data']
        active=set(a for a,w in versions[-1].patches)
        digest=[]
        for k,model in enumerate(versions):
            if k==0:
                baseline=[score(item,model) for item in data]
                values=baseline
            else:
                values=[score(item,model) if item[0] in active else ref
                        for item,ref in zip(data,baseline,strict=True)]
            assert not any(v==0 for v in values)
            if k==len(versions)-1:
                for item,v in zip(data,values,strict=True):
                    assert allow(item,model)==(v>0)
            digest.append(X.sha(np.asarray(values,dtype='<i8').tobytes()))
        assert digest[0]==d['readings']['parent']['logits']
        assert digest[-1]==d['readings']['continuous']['logits']
        proof[tag]=dict(n=len(data),logit_versions=digest)
    print(X.pack(proof).decode())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    run(Path(sys.argv[1]).resolve())
