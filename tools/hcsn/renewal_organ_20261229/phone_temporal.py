"""Recompute hidden effects of temporal chunk shape and checkpoint semantics on fixed v2."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import stem_precise as d
from stem_precise import np,torch,check
import phone_evaluate as ev

def diff(a,b):
    return dict(changed=int((a!=b).sum()),n=a.numel(),maximum=float((a.double()-b).abs().max()))

def both(state):
    return torch.stack([torch.stack(t) for t in state])

def heads(o):
    return torch.cat([a[:,-1] for k,a in sorted(o['heads'].items())],-1)

def checkpoint(state,path):
    t=both(state)
    with path.open('xb') as f:np.save(f,t.numpy(),allow_pickle=False)
    y=torch.from_numpy(np.load(path,allow_pickle=False))
    path.unlink()
    check(torch.equal(y,t),'disk')
    return [tuple(z) for z in y]

def profile(m,u,call,path):
    one=call(m,u)
    half=call(m,u[:,:3])
    two=call(m,u[:,3:],checkpoint(half['state'],path))
    def step(reload):
        value=None
        for i in range(6):
            value=call(m,u[:,i:i+1].contiguous(),None if i==0 else value['state'])
            if i==2 and reload:value['state']=checkpoint(value['state'],path)
        return value
    each=step(False)
    again=step(True)
    check(d.same(each,again),'canonical')
    def v(x,y):
        return dict(hidden=diff(x['hidden'][:,-1],y['hidden'][:,-1]),
            protected=diff(x['hidden'][:,-1,:120],y['hidden'][:,-1,:120]),
            state=diff(both(x['state']),both(y['state'])),last_heads=diff(heads(x),heads(y)))
    x=m.input_projection(u)
    left=m.input_projection(u[:,:3])
    right=m.input_projection(u[:,3:])
    first=diff(x,torch.cat((left,right),1))
    layers=[]
    for index,block in enumerate(m.blocks):
        x,s1,a=block(x,return_cache=True)
        left,s0,b=block(left,return_cache=True)
        right,s2,c=block(right,s0,return_cache=True)
        changes={}
        for k in ('normalized_input','drive_pre','time_pre','gate_pre','db','da','g','rb','ra','b','ready',
                  'gate','mix','out_linear','output'):
            cmp=diff(a[k],torch.cat([b[k],c[k]],1))
            if cmp['changed']:changes[k]=cmp
        layers.append(dict(layer=index,first=next(iter(changes),None),
            last=diff(x[:,-1],right[:,-1]),largest=max([0]+[z['maximum'] for z in changes.values()])))
        if changes and sum(l['first'] is not None for l in layers)==1:layers[-1]['first_detail']=changes
        del a,b,c
    check(torch.equal(x,one['hidden']) and torch.equal(right,two['hidden']),'layer replay')
    return dict(projection=first,layers=layers,half_vs_whole=v(one,two),
                step_vs_whole=v(one,each),step_checkpoint_vs_step=v(each,again))

@torch.inference_mode()
def run(base,version,out):
    out.mkdir(mode=0o700)
    sys.path.insert(0,str(version))
    from tools.hcsn.direct_stem_20261227 import consumer
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients
    size='0.1B'
    m,r=consumer.load_direct_stem(version/size)
    original=d.payload(m,json.loads((version/size/'manifest.json').read_bytes()))
    corpus,sets,meta=ev.ds.partition(base)
    x=ev.features(ev.ds.signals(corpus,sets['A'][:64]))
    update,_,curve=d.body(m,affine_coefficients)
    d.write(m,update)
    w,b=ev.design.rows()
    pg=d.make_page(m,4*w,b)
    d.use_page(m,torch.zeros((1,m.config.width)),pg)
    u=d.stream(x/4,curve)
    results={str(n):profile(m,u[:n],consumer.forward_checked,out/'state.tmp.npy') for n in (1,41,64)}
    # After use_page, the last real PERC page is active; other heads left at their original coefficients.
    return dict(original=original,root=meta['sets']['A']['digest'],profile=results,
        canonical_equal=True,passes=all(r['half_vs_whole']['hidden']['changed']==0 for r in results.values()))

if __name__=='__main__':
    torch.set_num_threads(5)
    check(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    print(json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True,allow_nan=False))
