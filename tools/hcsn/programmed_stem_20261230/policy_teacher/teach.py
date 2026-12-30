"""Fixed chronology. Save action banks before training on each subsequent cohort."""
import base64,zlib,sys
import numpy as np
from world import ROOT,cohorts,channel,dump,digest,pack,check
from policy import replay,compiled,logdata,fixed,posterior,diff
sys.path.insert(0,str(ROOT.parent/'stem_capacity'))
from editor import Cell
from bank import physical_score,events
def bits(cell):
    s=physical_score(cell._axes,cell._W)
    assert s.shape==(16,128) and np.isfinite(s).all() and float(abs(s).min())>.9
    return [sum(int(v>0)<<i for i,v in enumerate(row)) for row in s.T],round(float(abs(s).min()),6)
def install(cell,words):
    old,_=bits(cell)
    receipts=[]
    for j,(u,v) in enumerate(zip(old,words)):
        for i in range(16):
            if (u^v)>>i&1:
                token=cell.write(i,j,1 if v>>i&1 else -1)
                assert token is not None
                receipts.append(token)
    decoded,margin=bits(cell)
    assert decoded==words and replay(decoded)==replay(words)
    x,q=events(16)
    for i,j in ((0,1),(4,2),(8,3),(14,64),(15,65)):
        assert (cell.score(x[i],q[j])>0)==bool(decoded[j]>>i&1)
    return decoded,receipts,margin
def undo(cell,receipts,before):
    for token in reversed(receipts):cell.undo(token)
    assert cell._W.tobytes()==before
def saved(cell,receipts,margin):
    raw=cell._W.astype('<f4').tobytes()
    return dict(raw_bytes=len(raw),sha256=digest(raw),zlib_f32=base64.b64encode(zlib.compress(raw,9)).decode(),
                flips=len(receipts),min_abs=margin)
def load(bank):
    raw=zlib.decompress(base64.b64decode(bank['zlib_f32'],validate=True))
    assert len(raw)==bank['raw_bytes']==8192 and digest(raw)==bank['sha256']
    cell=Cell(2048)
    cell._W[:]=np.frombuffer(raw,'<f4').reshape(16,128)
    return bits(cell)[0]
def generate(path,out):
    check()
    # The private adapter hands a stream of stateful comparator callbacks to the teacher.
    classes=[channel(rows) for rows in cohorts(path)]
    cell=Cell(2048)
    stack=[]
    banks=[]
    plans=[]
    history=[]
    control={k:compiled(v,k=='never_repeat') for k,v in fixed().items()}
    learner={'adaptive':control['uniform']}
    guard=0
    for i in range(5):
        old=cell._W.tobytes()
        current=learner['adaptive']
        decoded,receipts,margin=install(cell,current['words'])
        stack.append((receipts,old))
        banks.append(saved(cell,receipts,margin))
        assert load(banks[-1])==decoded
        # A shadow policy with universal retention requirements must not silently advance.
        d=diff(plans[guard]['policies']['adaptive']['words'],decoded) if i else None
        if d and d['dominates']:guard=i
        if i==1:control['pilot']=current
        candidates={**control,**learner}
        # The same neural command format also realizes each control, rolled back before teaching.
        control_cost={}
        for k,p in candidates.items():
            before=cell._W.tobytes()
            _,tickets,m=install(cell,p['words'])
            control_cost[k]=dict(flips=len(tickets),min_abs=m)
            undo(cell,tickets,before)
        rec=dict(control_check=control_cost,index=i,retained=guard,guard=d,bank_sha=banks[-1]['sha256'],policies=candidates)
        plans.append(rec)
        # The written generation is immutable before consumption of the corresponding log.
        dump(out/('G%d.json'%i),rec)
        if i==4:break
        hist=logdata(decoded,classes[i])
        history.append(hist)
        priors=posterior(decoded,current['weights'],hist)
        learner={k:compiled(v) for k,v in priors.items()}
    for i,(tickets,old) in reversed(list(enumerate(stack))):
        assert cell._W.tobytes()==zlib.decompress(base64.b64decode(banks[i]['zlib_f32']))
        if len(tickets)>1:
            try:cell.undo(tickets[-2])
            except ValueError:pass
            else:raise AssertionError('accepted stale undo')
        undo(cell,tickets,old)
    dump(out/'BANKS.json',banks)
    dump(out/'LOGS.json',history)
    files=['BANKS.json','LOGS.json']+['G%d.json'%i for i in range(5)]
    phase={n:digest((out/n).read_bytes()) for n in files}
    phase['LOCK.json']=digest((ROOT/'LOCK.json').read_bytes())
    dump(out/'FREEZE.json',phase)
    return digest(pack(phase))
if __name__=='__main__':print(generate(sys.argv[1],ROOT))
