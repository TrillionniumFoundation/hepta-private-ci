"""Exhaustive physical partial replay of the nine disjoint controller edits."""
import base64,json,sys
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parent
U=D.parent/'story_revise'
sys.path[:0]=[str(U),str(D.parent/'story_tier'),str(D.parent/'story_math'),str(D.parent)]
from revise import KEY,WIDTH,OFFSET,P,K,F,N,ETA,DEPTH,bank
from feedback import h,pack,decode,score_file,OPS,T

def raw(path,receipt,sub):
    assert h((path/'manifest.json').read_bytes())==receipt['manifest']
    m=json.loads((path/'manifest.json').read_bytes())
    t=next(y for y in m['tensors'] if y['name']==KEY)
    first=t['chunks'][0]
    assert first['offset']==0 and first['count']>OFFSET+P*WIDTH
    fn=path/first['file']
    assert h(fn.read_bytes())==first['sha256']
    x=np.load(fn,allow_pickle=False)
    w=x[OFFSET:OFFSET+P*WIDTH].reshape(P,WIDTH)
    assert h(w.tobytes())==sub
    return w
def write_data(file,data):
    with file.open('xb') as out:out.write(pack(data))
def main(physical,base,stage,out):
    result=json.loads((U/'BUILD.json').read_bytes())
    assert h((U/'EDITS.json').read_bytes())==result['edits']
    receipt=json.loads((U/'EDITS.json').read_bytes())['two']
    old=raw(physical,json.loads((T/'WRITE_10.json').read_bytes()),receipt['before'])
    new=raw(stage/'child',result['child'],receipt['after'])
    parent=score_file(base);daughter=score_file(stage/'dense.f32')
    assert h(parent.tobytes())==json.loads((T/'READ_10.json').read_bytes())['scores']
    assert h(daughter.tobytes())==json.loads((U/'DENSE.json').read_bytes())['scores']
    view=decode(parent);edits=json.loads((U/'HISTORY.json').read_bytes())['versions']['two']['changes']
    diags=json.loads((U/'DIAG.json').read_bytes())['by_edit']
    assert len(edits)==9 and len({v['j'] for v in edits})==9
    orig=np.ascontiguousarray(old[:,:K]);target=np.ascontiguousarray(new[:,:K])
    assert np.array_equal(old[:,K:],new[:,K:]) and not old[:,K:].any()
    patches=[]
    for z,g in zip(edits,diags,strict=True):
        assert (z['i'],z['j'])==(g['row'],g['column'])
        indices=[i//WIDTH*K+i%WIDTH for i,a,b in receipt['words'] if i%WIDTH%F==z['j']]
        assert len(indices)==22
        patches.append(dict(i=z['i'],j=z['j'],before=z['was'],after=z['target'],
          old=z['delta'],fresh=g['delta'],n=g['before']['n'],ok=g['after']['right'],bad=g['after']['wrong'],
          words=[[i,int(target.ravel().view('<u4')[i])] for i in indices]))
    B,H,s=bank.physical(bank.compile_layout(WIDTH,DEPTH,N),WIDTH,*bank.events(N))
    mix=np.repeat(B,F,axis=0)*np.tile(H,(N,1))
    assert np.allclose((mix@orig.T)*(s/ETA),parent.reshape(-1,P),atol=.00002)
    drift=0.;margin=2.;vals=[];hist=[];policies=set()
    for m in range(512):
        w=orig.copy()
        expect=view.copy()
        old_gain=0;gain=0
        for k,z in enumerate(patches):
            if m>>k&1:
                for idx,bits in z['words']:w.ravel().view('<u4')[idx]=bits
                expect[z['i'],z['j']]=OPS.index(z['after'])
                old_gain+=z['old'];gain+=z['fresh']
        if m==511:assert w.tobytes()==target.tobytes()
        logits=((mix@w[:5].T)*(s/ETA)).reshape(N,F,5)
        assert (np.isfinite(logits)).all() and ((logits>0).sum(2)==1).all()
        actual=logits.argmax(axis=2)
        assert np.array_equal(actual,expect)
        margin=min(margin,float(abs(logits).min()))
        keep=expect==view
        drift=max(drift,float(abs(logits[keep]-parent[:,:,:5][keep]).max()))
        vals.append(gain);hist.append(old_gain)
        policies.add(h(actual.astype('u1').tobytes()))
    assert len(policies)==512 and max(vals)==0 and margin>.9
    report=dict(versions=len(policies),events=N*F,valid_bits=512*N*F*5,untargeted_changes=0,
      min_margin=margin,max_drift=drift,source=h(orig.tobytes()),child=h(target.tobytes()),
      test=[min(vals),max(vals),vals[-1]],history=[min(hist),max(hist),hist[-1]],
      losses=sum(v<0 for v in vals),ties=vals.count(0),patches=patches)
    write_data(out,dict(report,raw=base64.b64encode(orig.tobytes()).decode()))
    print(json.dumps(report,ensure_ascii=False,indent=1,sort_keys=True))
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    main(*map(Path,sys.argv[1:]))
