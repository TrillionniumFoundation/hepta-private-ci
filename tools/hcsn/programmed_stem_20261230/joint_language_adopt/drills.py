"""Synthetic probes outside the main score. Only aggregates and pass/fail values are exported."""
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parent))
import adopt as a


def broken(k):
    import struct
    b=lambda *x:struct.pack('<'+'Q'*len(x),*x)
    good=b(*([1]*65))
    denied={}
    for name,p,z in [('tag',b'\0'*52,good),('empty',k.program,b(0)),('size',k.program,good[:-1]),
                     ('late_byte',k.program,good[:-8]+b(256)),('too_many',k.program,b(0)*4161)]:
        denied[name]=a.rejects(k.call,'observe',1<<20,p,z)
    left=b(0,65536)
    wrong=[('zero',b(0,0)),('origin',b(0,65536+8192)),('too_deep',b(0,65536+2304)),
        ('past_history',b(1,65536)),('start_mass',b(0,100353<<16)),
        ('sum_mass',left+b(0,(100352<<16)+4096)),('duplicate',left+left),
        ('reverse',b(0,65537)+left),('reverse_origin',b(0,65536+4096)+left)]
    for name,x in wrong:
        denied[name]=a.rejects(k.call,'reduce',len(x),x)
    result=k.call('reduce',32,left+b(0,65536+4096))
    assert result==b(0,2<<16,0,0)
    return dict(rejections=denied,distinct_origins_summed=True,failed_outputs_cleared=True)


def bundle(k,clock):
    # All bytes, repeated rows, extrema, saturated/short histories, and a dense random stream.
    import numpy as np
    seqs=[bytes(8193),bytes([255])*8193,bytes(range(256))*32+b'\0',
          np.random.default_rng(491).integers(0,256,size=8193,dtype='u1').tobytes()]
    rows=[]
    for t,z in enumerate(seqs):
        left=k.observe(z[:4097])
        right=k.observe(z[4096:])
        joined=k.combine(left,right,8192)
        assert joined==k.combine(right,left,8192)==a.shift_weights(z)
        data,_=a.batch(clock,z)
        stats=a.Model(joined,clock).assess(data,k=k)
        rows.append(dict(rows=(len(joined)-4)//14,writes=70144,
            same_bytes=left==right,same_direct=True,native=stats['native']))
    return rows


def ambiguities(k,clock):
    # One legal source alias and an independent denied scope. Equal bytes cannot attest provenance.
    x=bytes(4097)
    h=k.observe(x)
    pair=a.combine(k,'a',[a.Patch('a',0,h),a.Patch('a',1,h)],[a.sha(h),a.sha(h)])
    assert pair==a.shift_weights(bytes(8193))
    # Naively summing the two continuation tables double-counts the sole distinct predecessor.
    model=lambda z:a.Model(z,clock)
    assert model(h).kn.N==model(pair).kn.N==1
    y=bytes([255])*8193
    cand=k.combine(pair,k.observe(y[:4097]),12288)
    bad=a.batch(clock,bytes(4097))[0]
    worse=a.difference(model(cand).assess(bad)['kn8'],model(pair).assess(bad)['kn8'])
    assert not a.local(worse)
    key=a.sha(cand)
    base=a.sha(pair)
    owner=a.Owner(pair,{'a':(key,False)})
    a.rejects(owner.stage,0,'a','a',base,cand)
    assert owner.epoch==0 and owner.read(0,'a','a')==pair
    corrupt=cand[:-1]+bytes([cand[-1]^1])
    owner=a.Owner(pair,{'a':(key,True)})
    a.rejects(owner.stage,0,'a','a',base,corrupt)
    # A host that vouches for the wrong binding presents identical request bits to this readout.
    owner.stage(0,'a','a',base,cand)
    assert owner.read(1,'a','a')==cand
    owner.withdraw(1,'a')
    a.rejects(owner.stage,0,'a','a',base,cand)
    restarted=a.Owner(pair,{'a':(key,True)})
    restarted.stage(0,'a','a',base,cand)
    assert restarted.read(1,'a','a')==cand
    return dict(repeated_data_in_two_declared_slots=True,stale_live_epoch_rejected=True,
                identical_relabel_not_distinguishable=True,fresh_owner_accepts_earlier_epoch=True,
                source_truth_requires_host=True,corrupt_rejected=True,
                naive_predecessors=2,merged_predecessors=1,
                rejected_harmful_change=True,forced_delta=worse)


def run(work):
    ref=a.setup(work)
    code,_=a.v.measure(work,ref)
    clock=a.radix.Clock(code)
    with tempfile.TemporaryDirectory(dir=a.D) as target:
        k=a.na.Native(work,Path(target),code)
        return dict(native=broken(k),streams=bundle(k,clock),failures=ambiguities(k,clock))


if __name__=='__main__':
    sys.stdout.buffer.write(a.blob(run(Path(sys.argv[1]).resolve())))
