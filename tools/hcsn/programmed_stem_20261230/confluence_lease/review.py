"""Local HIA/NumPy contract and state probes. No network, external effect or training."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
from hashlib import sha256
import numpy as np

HERE = Path(__file__).resolve().parent
MANIFEST = 'c313ecd5f2f1751babe120d149d6fb47da4c410600da5dc908f0ec67153e073e'


def admitted(root):
    folder = root/'tools/hcsn/leased_stem_20261230'
    doc = (folder/'MANIFEST.json').read_bytes()
    assert sha256(doc).hexdigest()==MANIFEST
    entries = json.loads(doc)['files']
    for row in entries:
        raw = (folder/row['path']).read_bytes()
        assert len(raw)==row['bytes'] and sha256(raw).hexdigest()==row['sha256']
    deps = json.loads((folder/'SOURCE_DEPENDENCIES.json').read_bytes())
    for row in deps:
        assert sha256((root/row['path']).read_bytes()).hexdigest()==row['sha256']
    assert len(entries)==25 and len(deps)==8
    return folder


def caught(f,*a,**kw):
    try:
        f(*a,**kw)
    except ValueError:
        return 1
    raise AssertionError('rejection expected')


def compare_step(model,native):
    from tools.hcsn.leased_stem_20261230.model import affine_coefficients
    from stem_capacity.bank import step
    from stem import advance
    # Sweep both sides of the hit branch and the coincidence of the decay rates.
    low,high = -1.,1.
    def hit(d):
        u=.825-d
        return (.625+.5*u)*np.exp(-2*u)
    for _ in range(60):
        m=(low+high)/2
        if hit(m)<.25: low=m
        else: high=m
    drives = np.array([-1.,0.,.8,.825,.825-1e-9,.825+1e-9,1.,low,high,
                       low-1e-5,high+1e-5])
    times = np.array([-40.,-1.,np.log(.30/.65),0.,1.,40.])
    d,t,b,a = [v.ravel() for v in np.meshgrid(drives,times,[0.,.5,1.],[0.,.5,1.])]
    q = affine_coefficients(d,t,model.config.dt_min,model.config.dt_max)
    before = native.calls
    b1,a1 = native.step(b,a,q)
    npair = (q['db']*b+q['g']*a+q['rb'],q['da']*a+q['ra'])
    assert np.array_equal(b1,npair[0]) and np.array_equal(a1,npair[1])
    working = np.stack([b1,a1])
    f32 = np.stack(step(*[v.astype('<f4') for v in (d,q['dt'],b,a)]))
    f64 = np.stack([advance(d[i:i+1],b[i:i+1],a[i:i+1],float(q['dt'][i]))
                    for i in range(len(d))])[:,:,0].T
    deviations = np.max(abs(f32-working)),np.max(abs(f64-working))
    assert working.min()>=0 and working.max()<=1 and deviations[0]<1e-6 and deviations[1]<1e-14
    return dict(probes=len(d), calls=native.calls-before,numpyExact=True,
                vsF32=float(deviations[0]),vsF64=float(deviations[1]))


def compressed(model,native,dense):
    """Matched-layer calculation. No imported scores or bits in the forward function."""
    from tools.hcsn.leased_stem_20261230.model import affine_coefficients
    from bridge import pair
    c = model.config
    W = model.readout[:,:c.width]
    assert np.array_equal(W,np.eye(28,c.width,k=32)*4096)
    assert not model.readout[:,c.width:].any()
    assert np.array_equal(model.core['input_projection.weight'],np.eye(1024,32))
    assert not model.core['input_projection.bias'].any()
    calls = native.calls
    full, no_source = [],[]
    for layer in range(c.layers):
        def part(key):
            return model.core['blocks.'+str(layer)+'.'+key]
        d,g,o = [part(name+'.weight') for name in ('drive','gate','out')]
        t = part('time.bias').astype('f8')
        assert not part('time.weight').any() and np.all(t==t[0])
        assert not part('drive.bias').any() and not part('out.bias').any()
        assert not d[:,8:].any() and np.array_equal(d,np.repeat(d[::128],128,axis=0))
        assert not g[:,:12].any() and not g[:,27:].any() and not g[:,17:20].any()
        assert np.array_equal(g,np.tile(g[:128],(8,1)))
        bias = part('gate.bias').astype('f8')
        assert np.array_equal(bias,np.tile(bias[:128],8)) and not o[:32].any()
        x = d[::128,:8].astype('f8').T/np.sqrt(1./c.width+c.rms_eps)
        q = np.stack([pair(layer,0,k)[1] for k in range(128)])
        logits = q @ g[:128,:32].T/np.sqrt(12./c.width+c.rms_eps)+bias[:128]
        gate = 1/(1+np.exp(-logits))
        def update(x,b,a):
            coeff = affine_coefficients(x,np.full_like(x,t[0]),c.dt_min,c.dt_max)
            return native.step(b,a,coeff)
        def read(b):
            out = o[32:60].reshape(28,8,128).transpose(1,2,0).reshape(8,128*28)
            val = (6*(b-.375) @ out).reshape(8,128,28)
            return (gate @ val)*c.effective_residual_scale*4096
        half = np.full_like(x,.5)
        b,a = update(x,half,half)
        full.append(read(update(np.zeros_like(x),b,a)[0]))
        no_source.append(read(update(np.zeros_like(x),half,half)[0]))
    scores = np.stack(full).reshape(24,1024,28)
    ablated = np.stack(no_source).reshape(scores.shape)
    result = dict(addresses=24*1024,calls=native.calls-calls,minimum=float(abs(scores).min()),
                  different=int(((scores>0)!=(dense[:24]>0)).sum()),
                  maxError=float(np.max(abs(scores-dense[:24]))),
                  resetBetweenEventsFlips=int(((ablated>0)!=(dense[:24]>0)).sum()),
                  resetWeak=int((abs(ablated)<.9).sum()))
    assert result['different']==0 and result['minimum']>.9 and result['resetBetweenEventsFlips']>0
    return result


def probe(model,native,dense):
    from bridge import pair,proposed
    coords = [(i,(7*i+3)%8,(11*i+1)%128) for i in range(24)]
    coords += [(23,0,1),(23,1,2),(23,2,4),(23,3,8),(23,3,16),
               (23,4,64),(20,0,7),(19,3,16)]
    calls = native.calls
    worst = 0.
    low = 10.
    legal = []
    for layer,s,q in coords:
        x,y = pair(layer,s,q)
        _,a,_ = model.step(x,elapsed=0.,native=native)
        z,b,_ = model.step(y,a,elapsed=0.,native=native)
        assert b.receipt==0 and b.cursor==2 and b.physical_time==0 and np.all(b.memory==.5)
        assert not np.array_equal(a.boundary,b.boundary)
        ref = dense[layer,s*128+q]
        assert np.array_equal(z>0,ref>0)
        low = min(low,float(np.min(abs(z))))
        worst = max(worst,float(np.max(abs(z-ref))))
        legal.append(proposed(z)['bits'])
    assert legal[-1][5:10]==[0,0,0,0,1] and legal[-2][5:10]==[1,0,1,0,1]
    controls = np.array(legal[-8:-2])
    assert not controls[:,-1].any()
    nxt = (controls[:,:3] @ np.array([1,2,4])).tolist()
    assert nxt==[1,2,3,4,5,7]
    full_calls = native.calls-calls
    assert full_calls==2*len(coords)*(2*24*1024+2*4*15)
    # Bypass the pair encoder only to measure unallocated types.
    illegal = []
    for code in range(24,32):
        x,y = pair(0,0,0)
        y[12:17] = 2*((code>>np.arange(5)) & 1)-1
        _,a,_ = model.step(x,native=native)
        z,b,_ = model.step(y,a,native=native)
        illegal.append(float(abs(z).max()))
        assert caught(proposed,z)==1
    assert max(illegal)<.01
    x,y = pair(23,0,1)
    _,a,_ = model.step(x,elapsed=0.,native=native)
    z0,b0,_ = model.step(y,a,elapsed=0.,native=native)
    _,a,_ = model.step(x,elapsed=1.,native=native)
    z1,b1,_ = model.step(y,a,elapsed=1.,native=native)
    assert np.array_equal(z0,z1) and np.array_equal(b0.ready,b1.ready)
    assert not np.array_equal(b0.memory,b1.memory)
    _,a,_ = model.step(x,b1,native=native)
    continued,_,_ = model.step(y,a,native=native)
    return dict(addresses=len(coords),calls=full_calls,additionalCalls=native.calls-calls-full_calls,
                different=0,minimum=low,maxError=worst,rejectedTags=len(illegal),illegalMax=max(illegal),
                thetaReadoutEffect=float(abs(z0-z1).max()),thetaStateChange=float(abs(b0.memory-b1.memory).max()),
                repeatedWithoutResetFlips=int(((continued>0)!=(z1>0)).sum()),
                repeatedWithoutResetMaxError=float(abs(continued-z1).max()),
                states=nxt,decimal='0.38+0.67=1.05')


def profiles(model,native):
    from bridge import ReceiptCell,pair,AddressCell
    from tools.hcsn.leased_stem_20261230.owner import Owner
    # A deliberately invalid semantic composition of two valid numeric encoders.
    observed = []
    for source in range(8):
        x,y = pair(23,source,1)
        _,a,_ = model.step(x,elapsed=0.,native=native)
        z,b,_ = model.step(y,a,elapsed=0.,native=native)
        observed.append(int(np.argmax(z[20:24])))
        assert np.array_equal(b.memory,np.full((4,15),.5))
    assert observed==[1]+[2]*7
    owner = Owner(':memory:',native=native)
    owner.register('example','readout',model)
    owner.begin('example','local')
    for i,v in enumerate((0.,1.,0.,-1.,0.)):
        x=np.zeros(32)
        x[0]=v
        rec=owner.step('local',i,x)
        assert rec==owner.step('local',i,x)
    _,last = owner.snapshot('local')
    before = native.calls
    failures = caught(owner.step,'local',4,np.ones(32))
    failures += caught(owner.step,'local',8,np.zeros(32))
    failures += caught(owner.step,'local',5,np.full(32,.25))
    failures += caught(owner.step,'local',5,np.full(32,np.inf))
    assert last.cursor==5 and owner.snapshot('local')[1].cursor==5
    owner.divide('local','another','branch','analysis')
    owner.step('branch',5,np.ones(32))
    assert owner.snapshot('branch')[1].receipt==1 and owner.snapshot('local')[1].receipt==-1
    owner.finish('branch')
    failures += caught(owner.step,'branch',6,np.zeros(32))
    owner.revoke(model.identity)
    failures += caught(owner.step,'local',5,np.zeros(32))
    owner.close()
    assert native.calls-before==376
    receipt = ReceiptCell(model,native)
    for invalid in ('offer','confirmed','issue','done',1,True,None,pair(23,0,1)[0]):
        failures += caught(receipt.observe,0,invalid)
    seq = ('no_observation','local_mismatch','no_observation','local_match','no_observation')
    outputs = [receipt.observe(i,event) for i,event in enumerate(seq)]
    receipt.close()
    labels = [v['last_numeric_result'] for v in outputs]
    assert labels==['abstain','retry','retry','done','done']
    assert all(v['authority']=='DENY_ALL' and not v['external_actions'] for v in outputs)
    assert not outputs[-1]['observed_now']
    return dict(untypedSourceACT=observed,typedACT=labels,negative=failures,
                finalObservationMissing=True,repeatedEventCursor=last.cursor,external_actions=0)


def lease_trial(joint,model,native,raw):
    from bridge import AddressCell,ReceiptCell,pair
    invalid = [(24,0,0),(0,8,0),(0,0,128),(0,True,1),(-1,0,0),(0,0,1.)]
    n = sum(caught(pair,*v) for v in invalid)
    n += caught(ReceiptCell,joint,native)+caught(AddressCell,model,native)
    n += caught(joint.validate_state,model.initial())+caught(model.validate_state,joint.initial())
    calls = native.calls
    cell = AddressCell(joint,native)
    candidate = cell.read(23,0,1)
    assert candidate['bits']==raw[23,1].tolist()
    assert candidate['authority']=='DENY_ALL' and not candidate['external_actions']
    assert candidate['bits'][-1]==0
    cell.close()
    actual = native.calls-calls
    assert actual==98544
    # Only this local verification result can set the small receipt coordinate.
    ack = ReceiptCell(model,native)
    refused = caught(ack.observe,0,candidate)
    observed = []
    for seq,expected in enumerate((None,raw[23,2],raw[23,1],None)):
        tag = 'no_observation' if expected is None else (
            'local_match' if candidate['bits']==expected.tolist() else 'local_mismatch')
        value = ack.observe(seq,tag)
        assert value['authority']=='DENY_ALL' and value['external_actions']==0
        observed.append(value['last_numeric_result'])
    ack.close()
    assert observed==['abstain','retry','done','done']
    return dict(rejected=n+refused,addresses=1,addressCalls=actual,
                epoch=candidate['epoch'],comparison=observed,external_actions=0)


def main():
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser()
    for name in ('source','compiler','joint'):
        p.add_argument(name,type=Path)
    args=p.parse_args()
    folder = admitted(args.source)
    sys.path[:0]=[str(args.source.resolve()),str(HERE),str(HERE.parent)]
    from tools.hcsn.leased_stem_20261230 import hia_kernel as h, qualify
    from bridge import EXPECTED, Stem, convert, sha
    checkpoint = folder/'hepta_hcsn_leased_stem_v1.npz'
    artifact = json.loads((folder/'artifact_consumer.json').read_bytes())
    ref = json.loads((folder/'HIA_KERNEL_QUALIFICATION.json').read_bytes())['build']
    model=Stem.loads(checkpoint.read_bytes())
    assert model.identity==artifact['model'] and model.core_id==artifact['core']
    raw=(args.joint/'augmented.u8').read_bytes()
    assert sha(raw)==EXPECTED
    dense=(args.joint/'augmented.f32').read_bytes()
    assert sha(dense)==json.loads((HERE.parent/'confluence_growth/SHIFT.json').read_bytes())['dense']
    dense=np.frombuffer(dense,'<f4').reshape(32,1024,28)
    assert (dense[:24]>0).astype('u1').tobytes()==raw
    with tempfile.TemporaryDirectory() as scratch:
        build = h.compile_kernel(args.compiler,scratch)
        assert build['source_sha256']==ref['source_sha256']
        assert build['build']['artifact_sha256']==ref['build']['artifact_sha256']
        native=h.NativeAffineStep(scratch)
        replay=qualify.consume_artifact(checkpoint,native)
        assert replay==artifact and native.calls==9024
        out=dict(manifest=MANIFEST,dependencies=8,deliveryFiles=25,originalCalls=native.calls,
                 original=replay,source=build['source_sha256'],compiler=build['compiler_implementation_sha256'],
                 kernel=build['build']['artifact_sha256'],stream=EXPECTED)
        out['single']=compare_step(model,native)
        start=native.calls
        out['profiles']=profiles(model,native)
        out['profiles']['calls']=native.calls-start
        joint=convert(args.joint/'augmented',model)
        out['model']=joint.identity
        out['core']=joint.core_id
        out['tensors']=len(joint.core)
        out['f32']=sum(t.size for t in joint.core.values())+joint.readout.size
        assert out['f32']==100824092+28*6
        out['compact']=compressed(joint,native,dense)
        out['full']=probe(joint,native,dense)
        out['owner']=lease_trial(joint,model,native,np.frombuffer(raw,'u1').reshape(24,1024,28))
        out['allCalls']=native.calls
        print(json.dumps(out,sort_keys=True,indent=2))


if __name__=='__main__':
    main()
