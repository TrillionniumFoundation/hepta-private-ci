"""Post hoc I8 diagnostics and independent compact regeneration from the frozen source."""
import json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from storage import Store,quant,DT,h
from study import Execution,result
from portable import info,record,Compact


def per_column(mat):
    scale=np.max(abs(mat),axis=0)/np.float32(127)
    scale[scale==0]=1
    raw=np.rint(mat/scale).clip(-127,127).astype('i1')
    return raw.astype(DT)*scale


def package(key,base,delta,st):
    g=st.g
    probe=info(key)
    compressed=probe['results']['compact']
    reports={}
    for tag,overlay in (('base',None),('child',delta)):
        obj=Compact(key,base,overlay)
        y=obj.scores(np.arange(g.W*g.numtypes))
        candidate=h((y[:g.I]>0).astype('u1').tobytes())
        assert candidate==probe['source' if tag=='base' else 'target']
        assert abs(y[:g.I]).min()>.9 and abs(y[g.I:]).max()<.01
        reports[tag]=dict(labels=candidate,low=float(abs(y[:g.I]).min()),
                          high=float(abs(y[g.I:]).max()),score=h(y.tobytes()),
                          sameBytes=h(y.tobytes())==compressed[tag]['project']['scores'])
    faults=0
    def flip(b):
        offset=len(b)//2
        return b[:offset]+bytes([b[offset]^1])+b[offset+1:]
    for left,right in ((base[:-1],None),(flip(base),None),(base,delta[:-1]),(base,flip(delta))):
        try:
            Compact(key,left,right)
        except ValueError:
            faults+=1
    assert faults==4
    reports.update(failuresRejected=faults,packet=h(base),overlay=h(delta))
    return reports


def run(work,key):
    st=Store(work,key)
    g=st.g
    first=info(key)
    rec=first['results']['fix8']
    flagged=set()
    for tag in ('base','child'):
        item=rec[tag]['project']
        assert item['rejected']==len(item['firstRejected'])
        flagged.update(item['firstRejected'])
    ids=np.unique(np.array(first['probeIds']+sorted(flagged)))
    trunks={}
    for mode in ('fix8','column8','out16'):
        ex=Execution(st,'fix8',ids)
        ex.add(st,'fix8')
        trunks[mode]=ex
    packet,overlay=bytearray(),bytearray()
    for i in range(g.L):
        pars,raw,patch=st.layer(i)
        a,b=record(st,i,pars,raw,patch)
        packet.extend(a)
        overlay.extend(b)
        q={name:tuple(quant(v,'i8') for v in pair) for name,pair in pars.items()}
        for name,ex in trunks.items():
            def convert(x):
                if x is None:
                    return None
                if name=='column8':
                    return per_column(x)
                return quant(x,'f16' if name=='out16' else 'i8')
            main,child=convert(raw),convert(patch)
            ex.project(i,q,main,child)
            ex.dense(i,q,main,child)
            del main,child
        del raw,patch
    compact=package(key,bytes(packet),bytes(overlay),st)
    arms={}
    for name,ex in trunks.items():
        reader=ex.heads['fix8']['reader']
        observed={}
        for tag,y in zip(('base','child'),ex.states,strict=True):
            dense=(y@reader.T)[len(ids):]
            observed[tag]=[dict(address=k,
                      denseMin=float(abs(dense[np.searchsorted(ids,k)]).min())) for k in sorted(flagged)]
        metrics=result(st,{0:ex},ids,{},None)['results']['fix8']
        if name=='fix8':
            for tag in ('base','child'):
                assert rec[tag]['project']==metrics[tag]['project']
        # Original I8 storage already includes one F32 scale per tensor.
        extra={'fix8':0,'column8':4*(g.W-1),'out16':g.W**2-4}[name]
        metrics['storageBytes']+=extra*g.L
        metrics['overlayBytes']+=extra
        metrics['flaggedProbes']=observed
        arms[name]=metrics
    return dict(probes=ids.tolist(),flagged=sorted(flagged),compact=compact,results=arms)


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True))
