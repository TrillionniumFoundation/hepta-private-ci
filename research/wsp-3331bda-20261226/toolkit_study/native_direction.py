"""Recapture the four FP32 directions, solve and independently verify endpoints in HIA."""
import native_readback as r
import transfer as t
from time import process_time_ns as clock
from pathlib import Path
from hard_radius import encode,decode,DEN
import numpy as np

def run():
    g=r.native()
    parent,first,second=r.inputs()
    net,tok,block,w,cfg=t.start()
    assert r.sha(t.pack(cfg))==first['config']==second['config']
    assert t.payload(w)==parent
    obs,signals,seconds=t.capture(net,block,tok)
    assert signals==first['inputs'] and {k:r.sha(v.tobytes()) for k,v in obs.items()}==first['observations']
    h,x,act=(obs[k] for k in ('h','x','a'))
    norm=t.arr(block.post_attention_layernorm.weight)
    gate,up,down=[t.arr(q.weight) for q in (block.mlp.gate_proj,block.mlp.up_proj,block.mlp.down_proj)]
    assert np.array_equal(up,decode(np.frombuffer(parent,'<u2').reshape(up.shape)))
    target=t.arr(net.get_output_embeddings().weight[t.THINK_END])
    records={}
    for name in r.NAMES:
        t.headroom()
        old=first['readouts'][name]
        new=second['readouts'][name]
        ref=new['certificate']
        u,v,_=t.propose(h,norm,gate,up,down,target,x,act,name)
        d=np.outer(u,v).astype('<f4')
        assert float(np.linalg.norm(d.astype('d')))==old['proposed']
        expected=r.verified(r.NEW/(name+'.u16'),new['after'])
        start=clock()
        words,following,solved=g.solve(parent,d,old['radius'])
        a=clock()-start
        k=solved['numerator']
        assert words==expected and following is not None and solved['proven_maximal']
        for key,val in ref.items():
            if key not in ('relative_norm','searches'):assert solved[key]==val,key
        assert encode(up+d.astype('d')*((k+1)/DEN)).tobytes()==following
        start=clock()
        check=g.verify(parent,d,old['radius'],k,expected,following)
        b=clock()-start
        assert check==dict(solved,searches=None)
        failures=[]
        for label,guess,bits,successor in [('below',k-1,expected,following),('missing',k,expected,None),
                              ('tamper',k,bytes([expected[0]^1])+expected[1:],following)]:
            try:g.verify(parent,d,old['radius'],guess,bits,successor)
            except ValueError:failures.append(label)
            else:raise ValueError('invalid projection passed')
        with t.patch(w,words,new):
            assert t.payload(w)==expected
        assert t.payload(w)==parent and solved.pop('origin')==g.origin
        records[name]=dict(receipt=solved,rejected=failures,search_ns=a,verify_ns=b,restored=True)
        print('replayed',name,flush=True)
    t.core.verify_assets()
    assert t.payload(w)==parent==r.parent(r.ROOT/r.WEIGHT,r.sha(parent))
    report=dict(first=r.FIRST,second=r.SECOND,capture_s=seconds,origin=g.origin,rows=records,
                active=False,source=r.sha(Path(__file__).read_bytes()),reader=r.sha(Path(r.__file__).read_bytes()))
    r.emit(report,'native-direction.json')
if __name__=='__main__':
    assert __debug__
    run()
