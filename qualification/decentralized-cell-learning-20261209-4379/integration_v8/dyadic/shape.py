"""Frozen HCSN batch-shape controls. Use on the original unit fixture in an empty fresh directory."""
from pathlib import Path
import argparse, hashlib, json, os, struct, subprocess, sys, time, traceback
from collections import Counter
from statistics import median

def run(root):
    sys.path.insert(0,str(root))
    from replay_repaired_backend import verify_sources,modules,frozen_base,read,decode_tensor,ieee
    verify_sources(root)
    assert not (root/'outputs').exists() and not (root/'shape_result.json').exists()
    data=read(root/'DATA.json')
    assert hashlib.sha256((root/'DATA.json').read_bytes()).hexdigest()=='32d5146bdf2b3224cb023daa6b2a61753c7d35b9942dfd3e2680c1720a542a37'
    env=modules(root)
    torch=env['torch'];rec=env['tensor_record']
    fixture,frozen=frozen_base(root,env)
    # Flow is frozen. New diagnostic wrapper only reads the existing transport arguments and return.
    class Probed(env['BatchedFlow']):
        def _transport(self,written,generator,event,spatial,duration):
            y,j,h=super()._transport(written,generator,event,spatial,duration)
            self.retain=(spatial*duration,h,y,j)
            return y,j,h
    flow=Probed(env['FlowConfig'](**frozen['backend']['config']))
    with torch.no_grad():
        for k,p in flow.named_parameters():
            p.copy_(env['tensor_restore'](frozen['parameters']['flow'][k],p.shape))
    flow.requires_grad_(False)
    bins=flow.config.bins
    assert bins==4 and flow.feature_names[3]=='risk'
    def series(A):
        # Last component of interest is the lower absorbing bin, not the upper exit.
        e=A.new_zeros((len(A),A.shape[-1]));e[:,bins]=1
        y=e
        for i in range(18,0,-1):
            z=A[:,:,0]*y[:,0,None]
            for j in range(1,A.shape[-1]):z=z+A[:,:,j]*y[:,j,None]
            y=e+z/i
        return y[:,:bins]
    def native(A):
        return torch.matrix_exp(A)[:,:bins,bins]
    def singles(A):
        return torch.cat([native(m.contiguous().clone())for m in A.split(1)])
    def features(indices):
        state=None;rows={}
        for t,tick in enumerate(data['ticks']):
            def fetch(key):
                return decode_tensor(tick[key],torch)[indices].clone()
            dt=struct.unpack('>d',bytes.fromhex(tick['dt_bits_hex']))[0]
            x=fetch('inputs');boundary=fetch('boundary')
            b0=flow.initial_state(len(x),like=x)if state is None else state
            _,alive,jump,_=flow._remap(b0,boundary)
            f,state,_=flow.step(x,b0,dt=dt,boundary_override=boundary)
            A,h,y,j=flow.retain
            assert torch.equal(h,native(A))
            stable=series(A)
            risk=jump[:,0]+(alive*h).sum(-1)
            changed=jump[:,0]+(alive*stable).sum(-1)
            assert torch.equal(f[:,3],risk)
            for i,ep in enumerate(indices):
                record={k:ieee(v[i],rec) for k,v in dict(A=A,h=h,density=y,increment=j,
                     features=f,alive=alive,jump=jump[:,0:1],series=stable,newrisk=changed[:,None]).items()}
                rows[f'{ep}-{t}']=record
        return rows
    records={'single':{**features([0]),**features([1])},'pair':features([0,1]),'reverse':features([1,0])}
    def unhex(b):return struct.unpack('>d',bytes.fromhex(b))[0]
    anchors={k:torch.tensor([unhex(x)for x in r['A']],dtype=torch.float64).view(6,6)
              for k,r in records['pair'].items()}
    assert all(float(a.abs().sum(1).max())<1 for a in anchors.values())
    keys=sorted(anchors)
    reports={};calls={'native':native,'singles':singles,'series':series}
    for k,anchor in anchors.items():
        single=anchor[None,:,:]
        reports[k]={}
        for b in [1,2,3,4,8,16,32,64]:
            batch=single.expand(b,-1,-1).contiguous().clone()
            mixed=torch.stack([anchors[keys[(keys.index(k)+j)%4]]for j in range(b)])
            o={}
            for kind,inp in [('copy',batch),('mix',mixed)]:
                by={}
                for name,fn in calls.items():
                    res=fn(inp)
                    by[name]=dict(first=ieee(res[0],rec),rows=b,exact_anchor_copies=sum(
                        ieee(v,rec)==ieee(res[0],rec)for j,v in enumerate(res)if torch.equal(inp[j],anchor)))
                o[kind]=by
            reports[k][str(b)]=o
    # Independent microtimings on the isolated lower-exit column, excluding model construction.
    control={}
    for b in [1,2,8,32,64]:
        batch=torch.stack([anchors[keys[j%4]]for j in range(b)])
        ts={k:[]for k in calls}
        for fn in calls.values():fn(batch)
        for repeat in range(9):
            names=list(calls)
            for name in names[repeat%3:]+names[:repeat%3]:
                t=time.perf_counter_ns();result=calls[name](batch)
                ts[name].append(time.perf_counter_ns()-t)
        control[str(b)]={name:dict(ns=a,median=median(a))for name,a in ts.items()}
    # Each invocation is local to this offline job. No attempt to recover or repeat a provider request.
    c=subprocess.run([sys.executable,'-B',str(root/'replay_dyadic.py'),'--root',str(root)],cwd=str(root),
                      capture_output=True,text=True,timeout=300,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
    ctrl=dict(returncode=c.returncode,stdout=c.stdout[-120:],stderr=c.stderr[-450:])
    if (root/'outputs/RESULT.json').is_file():
        v3=read(root/'outputs/RESULT.json')
        ctrl['v3_gate_passed']=v3['v3_gate_passed']
        ctrl['v2_result_unchanged']=v3['v2_result_unchanged']
    out=dict(schema='hepta-shape-research-v1',unit_fixture_only=True,
        implemented_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),runtime=env['runtime'],
        retained=records,repeated=reports,timing=control,dyadic_control=ctrl)
    verify_sources(root)
    (root/'shape_result.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':'))+'\n')
    print(json.dumps(dict(samples=len(keys),runtime=env['runtime'],control=c.returncode)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True)
    run(p.parse_args().root.resolve())
