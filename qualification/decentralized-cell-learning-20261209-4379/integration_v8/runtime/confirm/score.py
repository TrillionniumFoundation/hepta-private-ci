"""One frozen readout. No split, regularizer, or feature layer chosen by measured accuracy."""
from pathlib import Path
import hashlib, json, math, re, sys
from collections import Counter
import numpy as np
from threadpoolctl import threadpool_limits

def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def norm(x):
    d=np.linalg.norm(x,axis=1,keepdims=True)
    return x/np.where(d==0,1,d)
def words(t):return re.findall(r'\w+',t.lower())
def chars(t):return [t.lower()[i:i+k] for k in (3,4,5) for i in range(len(t)+1-k)]
def counts(rows,train,f):
    strings=[canonical(v['body']).decode() for v in rows]
    lex=sorted({t for j in train for t in f(strings[j])})
    return norm(np.array([[h[w] for w in lex] for h in map(Counter,map(f,strings))],dtype=np.float64))
def ridge(x,y,train):
    x0=x[train];offset=x0.mean(0);xx=x0-offset
    base=np.eye(4)[y[train]];intercept=base.mean(0);target=base-intercept
    G=xx@xx.T;lam=float(np.trace(G)/len(train))
    assert lam>0
    alpha=np.linalg.solve(G+lam*np.eye(len(train)),target)
    W=xx.T@alpha
    res=xx.T@(xx@W-target)+lam*W
    assert np.linalg.norm(res)/np.linalg.norm(xx.T@target)<1.e-10
    return (x-offset)@W+intercept,lam
def classify(scores):
    assert np.isfinite(scores).all()
    s=np.sort(scores,axis=1)
    return np.where(s[:,-1]-s[:,-2]>1.e-12,np.argmax(scores,axis=1),-1)
def grade(rows,pred,y,test):
    out={};groups=sorted(set(rows[i]['group'] for i in test))
    correct=pred[test]==y[test]
    pairs=[]
    for g in groups:
        subset=[i for i in test if rows[i]['group']==g]
        assert len(subset)==4 and sorted(y[subset])==list(range(4))
        by_y={y[i]:i for i in subset}
        for i in subset:
            other=rows[i]['pair']
            if other is not None and other>int(y[i]):
                j=by_y[other]
                assert Counter(words(canonical(rows[i]['body']).decode()))==Counter(words(canonical(rows[j]['body']).decode()))
                pairs.append((i,j))
    out['n']=len(test);out['correct']=int(sum(correct));out['abstain']=int(sum(pred[test]<0))
    out['blocks']=len(groups);out['complete']=sum(all(pred[i]==y[i] for i in test if rows[i]['group']==g) for g in groups)
    out['twins']=len(pairs);out['both_correct']=sum(bool(pred[i]==y[i] and pred[j]==y[j]) for i,j in pairs)
    out['both_swapped']=sum(bool(pred[i]==y[j] and pred[j]==y[i]) for i,j in pairs)
    out['twin_same_output']=sum(bool(pred[i]==pred[j]) for i,j in pairs)
    return out

def run(root):
    read=lambda name:json.loads((root/name).read_bytes())
    rows=read('PANEL.json');p=read('PROTOCOL.json');f=read('FREEZE.json')
    assert f['panel_sha256']==p['panel_sha256']==sha((root/'PANEL.json').read_bytes())
    assert f['protocol_sha256']==sha((root/'PROTOCOL.json').read_bytes())
    actions=['sum','count','maximum','minimum']
    y=np.array([actions.index(r['action']) for r in rows])
    for i,r in enumerate(rows):
        v=r['body']['readings']; op=(sum(v),len(v),max(v),min(v))
        assert len(set(op))==4 and op[y[i]]==r['value'] and sha(canonical(r['body']))==r['key']
    fit=np.array([i for i,r in enumerate(rows) if r['split']=='train'])
    tests={name:[i for i,r in enumerate(rows) if r['split']==name] for name in ('english','chinese')}
    tests['combined']=tests['english']+tests['chinese']
    assert all(Counter(y[idx])=={i:len(idx)//4 for i in range(4)} for idx in [fit,*tests.values()])
    assert len(fit)==24 and len(tests['combined'])==48
    result={'source_sha256':sha(Path(__file__).read_bytes()),'protocol_sha256':f['protocol_sha256'],
            'numpy':np.__version__,'actions':actions,'order':[r['key'] for r in rows],
            'random_expectation':0.25,'train_independent_blocks':6,'test_independent_blocks':12,
            'tests':tests,'model_evidence':None,'results':{}}
    def evaluate(name,s,reg=None):
        pred=classify(s)
        result['results'][name]=dict(lambda_sum=reg,choices=pred.tolist(),metrics={k:grade(rows,pred,y,t) for k,t in tests.items()})
    evaluate('majority_tie',np.zeros((len(rows),4)))
    names=np.array([[int(a in words(r['body']['request'])) for a in actions] for r in rows])
    evaluate('operator_name',names)
    for label,fun in [('word',words),('char',chars)]:
        evaluate(label,*ridge(counts(rows,fit,fun),y,fit))
    if (root/'q24.bin').exists():
        z=read('VERIFIED.json')
        raw=(root/'q24.bin').read_bytes()
        assert z['q24_sha256']==sha(raw) and z['keys']==result['order']
        result['model_evidence']=z['q24_sha256']
        X=np.frombuffer(raw,dtype='<i4').astype(np.float64).reshape(len(rows),1024)/2**24
        assert np.max(abs(np.linalg.norm(X,axis=1)-1.0))<1e-6
        evaluate('qwen_primary',*ridge(X,y,fit))
        evaluate('qwen_centroid',norm(X)@norm(np.array([X[fit[y[fit]==a]].mean(0) for a in range(4)])).T)
        for k in range(1,6):
            idx=np.array([i for i in fit if rows[i]['group']<k])
            assert len(idx)==k*4
            evaluate('qwen_train_groups_'+str(k),*ridge(X,y,idx))
    dst='SCORES.json' if result['model_evidence'] else 'BASELINES.json'
    with (root/dst).open('x') as out:json.dump(result,out,indent=2)
    for name,v in result['results'].items():
        print(name,[(k,m['correct'],m['abstain'],m['complete'],m['both_correct'],m['both_swapped']) for k,m in v['metrics'].items()])
if __name__=='__main__':
    with threadpool_limits(limits=1):run(Path(__file__).resolve().parent)
