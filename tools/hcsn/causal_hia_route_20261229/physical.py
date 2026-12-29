"""Regenerate hidden keys, affine scores and route decisions without reading prior scores."""
from pathlib import Path
import tempfile,json,sys
import numpy as np
from check import Route,Q,sha,require
ROOT=Path(__file__).resolve().parent
STEM=ROOT.with_name('causal_stem_20261229')
sys.path.insert(0,str(STEM))
from stem import Stem,HEADS
from shadow import quantize,Readout
from native import Native
from program import pick


def emit(name,raw,write):
    f=ROOT/name
    if write:
        with f.open('xb') as output:output.write(raw)
    require(raw==f.read_bytes(),name)


def process(size,x,expected,write):
    p=STEM/'results'/size
    st=Stem.load(p/'weights.npz')
    edited=Stem.load(p/'ci_prior.npz')
    meta=st.materialize()
    require(meta==json.loads((p/'manifest.json').read_bytes()) and meta['sha256']==expected,'model')
    require(HEADS.index('ACT')==5 and np.array_equal(st.head[20:24],edited.head[20:24]),'ACT identity')
    with tempfile.TemporaryDirectory() as td:
        body=Native(td)
        heads=Readout(td)
        guard=Route(td)
        h,state=st.run(x,native=body)
        features=h[0,:,:-1].copy()
        y=np.concatenate([heads(h[0,:2],st.head),heads(h[0,2:],edited.head)])
        require(y.shape==(4,7,4),'readout')
        A=st.head[20:24].copy()
        fixture=features.astype('<f4').tobytes()+A.astype('<f4').tobytes()
        emit(size+'.f32',fixture,write)
        shadow=quantize(A)
        results=[]
        float_mismatch=0
        for frame,(z,scores) in enumerate(zip(quantize(features),y[:,5],strict=True)):
            numerators=[int(r[-1])*Q+sum(int(k)*int(w) for k,w in zip(z,r[:-1],strict=True)) for r in shadow]
            fp=A@h[0,frame]
            for mask in range(16):
                row=guard.check(numerators,mask)
                require(row['raw_q24']==scores.tolist(),'native Q24 affine')
                av=np.array([bool(mask>>j&1) for j in range(4)])
                float_mismatch+=int(int(pick(fp,av))!=row['selected'])
                results.append(dict(size=size,frame=frame,mask=mask,**row))
        report=dict(size=size,width=st.d,model=expected,fixture_sha256=sha(fixture),
                    fixture_bytes=len(fixture),state_sha256=sha(state.astype('<i8').tobytes()),
                    body=body.report,heads=heads.report,guard=guard.meta,cases=len(results),
                    abstentions=sum(r['selected']==4 for r in results),fp32_different=float_mismatch)
        return report,results


def run(write):
    p=json.loads((ROOT/'INPUT.json').read_bytes())
    x=np.asarray(p['events'],dtype=np.float32)[None]/np.float32(Q)
    require(x.shape==(1,4,32),'test frames')
    rows=[]
    summary=[]
    for name in ('0.1B','0.5B','1B'):
        info,actions=process(name,x,p['models'][name],write)
        print(name,info['fixture_sha256'],info['fp32_different'],info['abstentions'])
        summary.append(info)
        rows.extend(actions)
    require(len(rows)==192,'coverage')
    data=(json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n').encode()
    report=dict(authority='DENY_ALL',external_actions=0,numpy=np.__version__,sizes=summary,rows_sha256=sha(data))
    emit('HIA_ROWS.json',data,write)
    emit('PHYSICAL.json',(json.dumps(report,sort_keys=True,indent=2)+'\n').encode(),write)
    print('data',sha(data))


if __name__=='__main__':run(sys.argv[1:]==['--record'])
