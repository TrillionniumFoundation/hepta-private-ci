"""Sealed CPU job. Verify all original bytes before loading scientific inputs."""
import base64
import hashlib
import io
import json
import lzma
import os
from pathlib import Path
import resource
import sys
import time


def digest(b):
    return hashlib.sha256(b).hexdigest()


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def verify(inputs):
    for k,spec in inputs.items():
        b = Path(k).read_bytes()
        require(len(b)==spec['bytes'] and digest(b)==spec['sha256'],'input')


def run():
    t0 = time.perf_counter()
    cpus = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{min(cpus)})
    cap = 2**31
    resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
    require(__debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES') and
            len(os.sched_getaffinity(0)) == 1 and resource.getrlimit(resource.RLIMIT_AS)==(cap,cap),'limits')
    spec = json.loads(Path('FREEZE.json').read_bytes())
    verify(spec['files'])
    require(digest(Path('science.py').read_bytes())==spec['science_sha256'],'entry')
    import numpy as np
    import scipy
    import torch
    from policy.residual_hcsn_replay_20261229 import replay
    from policy.residual_controller_20261229.policy_residual import quantize

    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    require(torch.get_num_threads()==torch.get_num_interop_threads()==1 and not torch.cuda.is_initialized(),'CPU')
    start = time.perf_counter()
    protocol = json.loads(Path('PRE_RUN.json').read_bytes())
    prereq = json.loads(Path('OLD_PROTOCOL.json').read_bytes())
    require(prereq['upstream_sha256']==replay.PINS,'upstream')
    limits = prereq['thresholds']
    def load(name):
        with np.load(name+'.npz',allow_pickle=False) as data:
            return dict(data)
    source,scored,grid,old = map(load,('CONTINUOUS_SOLUTIONS','SCORED_POLICIES','GRID_SCORES','OLD_FLOW'))
    contexts = source['contexts']
    require(contexts.shape==(61,3) and np.array_equal(contexts[24:],scored['contexts']) and
            np.array_equal(source['raw_q'][:,24:],scored['raw_q']),'context order')
    p = [replay.Profile(budget=b,deadline_probability=d,service_cost=c) for b,d,c in contexts]
    profiles = dict(cold=p, warm=p[24:]*4, slsqp=p[24:]*4, late_only=p*4, raw=p*4, refined=p[24:]*4)
    groups = dict(cold=source['conditional_q'],warm=source['warm_q'].reshape(-1,5,4),
                  slsqp=source['slsqp_q'].reshape(-1,5,4),late_only=source['late_only_q'].reshape(-1,5,4),
                  raw=source['raw_q'].reshape(-1,5,4), refined=scored['refined_q'].reshape(-1,5,4))
    methods = tuple(groups)
    counts = {}
    output = {}
    gates = []
    def bound(metrics,k,x,y,eps):
        e = float(np.max(np.abs(x-y)))
        require(np.isfinite(e),'finite '+k)
        metrics[k] = e
        if e >= eps:
            gates.append((current,k,e,eps))

    cuts = {name: (60 if name in ('cold','late_only','raw') else 36) for name in methods}
    observed = {name:(np.broadcast_to(a[24:],(4,37,5,4)) if name=='cold' else
                      a.reshape(4,-1,5,4)[:,-37:]) for name,a in groups.items()}
    for n,units in enumerate((12,24)):
        for m,name in enumerate(methods):
            label = name+'_'+str(units)
            policies = np.stack([quantize(q,units)[0] for q in observed[name].reshape(-1,5,4)])
            if m>=4:
                require(np.array_equal(policies,scored['integer_q'][:,:,n,m-4].reshape(-1,5,4)),'quantized order')
            groups[label] = policies
            profiles[label] = p[24:]*4
    model = replay.load_flow(Path('upstream'))
    stats = {}
    for current,q in groups.items():
        n = len(q)
        require(n==len(profiles[current]) and n==protocol['rows'][current] and replay.feasible(q),'shape')
        counts[current] = n
        batch = replay.PolicyBatch(profiles[current])
        budgets = torch.tensor([o.budget for o in batch.profiles],dtype=torch.float64)
        qt = torch.tensor(q,dtype=torch.float64,requires_grad=True)
        early,final,flow = replay.actual_outputs(model,qt,budgets)
        e,f = early.detach().numpy(),final.detach().numpy()
        actual = replay.solve_actual(q,e,f,batch)
        ref = batch.evaluate(q)
        metrics = stats[current] = {'flow':flow,'root_residual':actual['root_residual'],
                                    'late_residual':actual['late_residual']}
        if max(flow.values())>=2e-13:
            gates.append((current,'flow',max(flow.values()),2e-13))
        y0 = -np.expm1(-batch.alpha[:,None]*q[:,0])/batch.denominator[:,None]
        y1 = -np.expm1(-batch.alpha[:,None,None]*(q[:,:1]+q[:,1:]))/batch.denominator[:,None,None]
        bound(metrics,'early',e,y0,limits['output_error'])
        bound(metrics,'final',f,y1,limits['output_error'])
        for k in ('value','z','late_value'):
            bound(metrics,k,actual[k],ref[k],limits['z_error' if k=='z' else 'value_error'])

        # Each row has disjoint controls. Implicit weights use actual solved roots.
        to = lambda x:torch.as_tensor(x,dtype=torch.float64)
        stop = 2*early-1-early.square().sum(1,keepdim=True)
        terminal = -(final-torch.eye(4,dtype=torch.float64)).square().sum(2)
        weight = to(actual['weights'])
        price = to(batch.cost)
        rhs = (weight[:,:4]*stop).sum(1) - price/to(actual['h0'])*qt[:,0].sum(1)
        rhs = rhs + (weight[:,4:]/to(actual['h1'])*(terminal-price[:,None]*qt[:,1:].sum(2))).sum(1)
        grad = torch.autograd.grad(rhs.sum(),qt)[0].detach().numpy()
        bound(metrics,'gradient',grad,ref['gradient'],limits['full_gradient_error'])
        for key,data in [('early',e),('final',f),('value',actual['value']),('z',actual['z']),
                         ('late_value',actual['late_value']),('gradient',grad)]:
            require(np.isfinite(data).all(),'saved array')
            output[current+'_'+key] = np.ascontiguousarray(data)
        if current in methods:
            ix = cuts[current]
            row,ad = replay.autograd_checks(model,profiles[current][ix],q[ix])
            metrics['directions'] = row
            bound(metrics,'known_gradient',ad['actual_gradient'],grad[ix],limits['full_gradient_error'])
            for k in ('directions','directional_autograd','directional_fd'):
                output[current+'_'+k] = np.ascontiguousarray(ad[k])
            if current in ('raw','refined'):
                for k,t in [('early',limits['output_error']),('final',limits['output_error']),
                            ('value',limits['value_error']),('z',limits['z_error'])]:
                    a = output[current+'_'+k]
                    aligned = a.reshape(4,-1,*a.shape[1:])[:,-37:].reshape(148,*a.shape[1:])
                    bound(metrics,'historic_'+k,aligned,old[current+'_actual_'+k],t)
            if current=='cold':
                for k in ('value','z','late_value'):
                    bound(metrics,'frozen_'+k,actual[k],source['conditional_'+k],limits['value_error'])
        else:
            method,size = current.rsplit('_',1)
            h,m = (12,24).index(int(size)),methods.index(method)
            targets = grid['value'][:,:,h,m] if m<4 else scored['integer_value'][:,:,h,m-4]
            bound(metrics,'frozen_integer',actual['value'].reshape(4,37),targets,limits['value_error'])
    require(counts==protocol['rows'] and sum(counts.values())==2769 and not torch.cuda.is_initialized(),'coverage')
    verify(spec['files'])
    done = time.perf_counter()
    buf = io.BytesIO()
    np.savez(buf,**output)
    payload = lzma.compress(buf.getvalue(),preset=4)
    report = dict(schema='hepta.hcsn.condition.flow.1', ok=not gates, gates=gates, rows=counts, metrics=stats,
                  input_freeze=digest(Path('FREEZE.json').read_bytes()), cpu_threads=1, limit_as=cap,
                  torch=str(torch.__version__),numpy=np.__version__,scipy=scipy.__version__,
                  python=sys.version.split()[0], training_steps=0,updates=0,cuda_initialized=False,
                  science_seconds=done-start, setup_seconds=start-t0, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  arrays=len(output),bytes=len(buf.getvalue()),sha256=digest(buf.getvalue()),
                  xz_bytes=len(payload),xz_sha256=digest(payload))
    return dict(report=report,arrays_b85=base64.b85encode(payload).decode('ascii'))


if __name__=='__main__':
    try:
        print(json.dumps(run(),allow_nan=False,separators=(',',':')))
    except Exception as exc:
        import traceback
        print(json.dumps(dict(error=type(exc).__name__,
              frames=[[Path(s.filename).name,s.lineno] for s in traceback.extract_tb(exc.__traceback__)[-8:]])))
        sys.exit(1)
