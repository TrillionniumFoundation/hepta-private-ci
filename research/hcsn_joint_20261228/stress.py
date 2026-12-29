"""All original 234 tied-competition probes, no fee search or model selection."""
import argparse
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import zlib
import numpy as np
from research.hcsn_route_20261228.fusion import SIZES
from tools.hcsn.device_readout_20261228.tie import paired_inputs
from tools.hcsn.device_readout_20261228.interval import certified
from tools.hcsn.retain_20261228.protocol import operations
if __package__:
    from .joint import Joint,WideOuter,original,require,digest,read_parent,REPO,Q24,encode_control
    from .control import differences
else:
    from joint import Joint,WideOuter,original,require,digest,read_parent,REPO,Q24,encode_control
    from control import differences

PINS = {
    '0.1B':'4bccea23cadafb7cde1240cd75cff59c34833c84ad21dcd6ad4f75f1680d7daa',
    '0.5B':'7418907b139a925b70b8a36a2b76b94e156e5fb42070569b2ec4876f11d8251e',
    '1B':'684184aac0b9311888236ecfe64353bcc606532d4c30530c7dbdfa4504d95601',
}
NAMES = ['archived_input','parent_q24','exact','folded','direct','intermixed']


def act(v,legal):
    eligible = np.where(legal&(v['VERIFY']>0),v['ACT'],-np.inf)
    return np.column_stack((np.zeros(len(legal)),eligible)).argmax(axis=1)


def run(args,size):
    start = perf_counter()
    record = json.loads(original.pinned(REPO/('research/hcsn_device_readout_20261228/tie_cpu_'+size+'.json'),
                                        PINS[size]))
    source,i,j,legal = paired_inputs(record['fees'])
    require(digest(source)==record['inputs'],'fixed input representation')
    target = np.frombuffer(zlib.decompress(base64.b64decode(record['raw'])),dtype='<f4').reshape(-1,4)
    require(digest(target)==record['sha256'],'archived CPU rows')
    x = source[:,0]
    with TemporaryDirectory(dir=Path.cwd()) as tmp:
        model = Joint(size,args.models,args.drives,args.patch,WideOuter(tmp))
    for r,(_,s,k,op,val) in enumerate(operations()):
        if r==240:
            break
        model.write(s,k,op,val,r)
    require(model.generation==240,'filled version')
    base = original.Model(args.models,args.drives,size,'base')
    p = base.tensor('input_projection.weight')
    require(not base.tensor('input_projection.bias').any(),'bias')
    n = len(x)
    rng = np.random.default_rng(41419)
    flag = rng.integers(0,2,size=(n,73),dtype=np.int32)
    a,b = [rng.integers(-16,17,size=(n,k),dtype=np.int32) for k in (12,23)]
    a[:,0] = b[:,0] = 16
    q = encode_control(x)
    packed = model.synthesize(flag,a,b,np.arange(n)%733,np.arange(n)%80,q)
    h,returned = model.decode(packed)
    require(np.array_equal(returned,q),'control transport')
    qx,decoded = [w.astype('<f4')/np.float32(Q24) for w in (q,returned)]
    old,off,_ = read_parent(size,args.models,args.drives)
    full = [x@p.T,qx@p.T,decoded@p.T]
    states = full+[full[-1].copy() for _ in range(3)]
    denom = np.sqrt(np.mean(full[2]**2,axis=1,keepdims=True)+1.e-6)
    overrides = [[original.normalize(y)@w.T+bias for w,bias in zip(old,off)] for y in full]
    reduced = [decoded@(w.astype(float)@p.astype(float)).astype('<f4').T/denom+bias for w,bias in zip(old,off)]
    overrides.extend([reduced,model.affine(original.normalize(full[2])),model.affine(h)])
    del old,model
    base.used.update('blocks.0.'+k for k in ('drive.weight','drive.bias','time.weight','time.bias'))
    def linear(data,name):
        w,bias = base.tensor(name+'.weight'),base.tensor(name+'.bias')
        return [v@w.T+bias for v in data]
    for layer in range(base.layers):
        label = 'blocks.'+str(layer)+'.'
        z = [original.normalize(s) for s in states]
        if layer==0:
            d,t = zip(*overrides)
        else:
            d,t = linear(z,label+'drive'),linear(z,label+'time')
        gate = linear(z,label+'gate')
        mixed = []
        for a,b,g in zip(d,t,gate):
            y = original.renewal(a[:,None,:],b[:,None,:])[0][:,0]
            mixed.append(y/(1.+np.exp(-g)))
        del d,t,gate,z
        updates = linear(mixed,label+'out')
        for arr,change in zip(states,updates):
            arr += np.float32(base.layers**-.5)*change
        del mixed,updates
    head = {k:linear(states,'heads.'+k) for k in original.HEADS}
    require(base.used==set(base.tensors),'missing original matrix')
    out = [{k:v[lane] for k,v in head.items()} for lane in range(len(states))]
    decisions = [act(v,legal) for v in out]
    r = np.arange(n)
    reconstructed = np.column_stack([out[0][name][r,idx] for name in ('ACT','VERIFY') for idx in (i,j)])
    masked = np.where(target[:,2:]>0,target[:,:2],-np.inf)
    ranking = np.column_stack((np.zeros(len(x)),masked)).argmax(axis=1)
    expected = np.choose(ranking,[np.zeros(n,dtype=int),i+1,j+1])
    result = dict(size=size,n=n,first_drive_fill=240,source=digest(source),new_source=digest(q),
                  original_archive_peak=differences(target,reconstructed),
                  original_archive_decisions_changed=int((expected!=decisions[0]).sum()),cases={})
    for k,label in enumerate(NAMES):
        logits = out[k]
        fixed = certified(logits['ACT'],logits['VERIFY'],legal)
        raw = decisions[k]
        anchor = decisions[1]
        delta = max(differences(logits[j],out[1][j]) for j in original.HEADS)
        result['cases'][label] = dict(peak_vs_q24=delta,
              changed_vs_q24=int((raw!=anchor).sum()),changed_vs_archive=int((raw!=expected).sum()),
              conditional_accepted=int((fixed>=0).sum()),conditional_disagreements=int(((fixed>=0)&(fixed!=anchor)).sum()),
              meets_error_hypothesis=bool(delta<=1.e-4),actions=digest(raw.astype('u1')))
    require(result['cases']['exact']['peak_vs_q24']==0,'exact replay')
    result['seconds'] = perf_counter()-start
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser()
    for name in ['models','drives','patch']:
        p.add_argument(name,type=Path)
    p.add_argument('--size',nargs='+',choices=SIZES,default=list(SIZES))
    args = p.parse_args()
    for name in args.size:
        print(json.dumps(run(args,name),sort_keys=True,allow_nan=False),flush=True)
