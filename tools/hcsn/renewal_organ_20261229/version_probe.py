"""CPU-only real HCSNStem loader, strict versions, output/state continuation and export."""
import argparse
import gc
import json
import math
import os
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
import numpy as np
os.environ['CUDA_VISIBLE_DEVICES']=''
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from version_stage import check, digest, STEM, OLD_MODEL, NEW_MODEL
from version_build import catalog

def values(output,heads):
    return dict(hidden=output['hidden'],state=torch.stack([torch.stack(v) for v in output['state']]),
                heads=torch.stack([output['heads'][n] for n in heads]))

def compare(reference,query,limit=5e-5):
    diffs={}
    for name,w in reference.items():
        check(query[name].shape==w.shape,name+' shape')
        error=float((w-query[name]).abs().max())
        check(math.isfinite(error) and error<=limit,(name,error,limit))
        diffs[name]=error
    return diffs

def payload(model,manifest):
    actual=dict(model.named_parameters())
    check(len(actual)==len(manifest['tensors']),'parameters')
    out=sha256()
    for rec in manifest['tensors']:
        key=rec['name']
        param=actual[key]
        check(param.device.type=='cpu' and param.is_contiguous() and not param.requires_grad,key)
        check(list(param.shape)==rec['shape'] and param.dtype==torch.float32,key)
        d=digest(memoryview(param.detach().numpy()).cast('B'))
        check(d==rec['payload_sha256'],key+' bytes')
        out.update(key.encode()+bytes.fromhex(d))
    return out.hexdigest()

def probe(model,consumer,directory,tag,export):
    # Deterministic input and initial state, no samples and no optimization.
    u=torch.arange(2*7*32,dtype=torch.int64).reshape(2,7,32)
    x=((u*37+11)%97-48).float()/48
    n=model.config.width
    v=(torch.arange(2*n).view(2,n)%17).float()/16
    state=[(v,1-v) if i%2==0 else (1-v,v) for i in range(model.config.layers)]
    names=tuple(sorted(model.heads))
    full=consumer.forward_checked(model,x,state)
    ref=values(full,names)
    check(len(names)==7 and all(bool(t.isfinite().all()) for t in ref.values()),'finite outputs')
    check(float(ref['state'].min())>=0 and float(ref['state'].max())<=1,'state bounds')
    first=consumer.forward_checked(model,x[:,:3],state)
    # Persist exactly the boundary available to the next chunk.
    path=directory/(tag+'_boundary.npy')
    np.save(path,values(first,names)['state'].numpy(),allow_pickle=False)
    stored=torch.from_numpy(np.load(path,allow_pickle=False))
    resumed=consumer.forward_checked(model,x[:,3:],[tuple(w) for w in stored])
    cold=consumer.forward_checked(model,x[:,3:])
    suffix={k:v if k=='state' else (v[:,3:] if k=='hidden' else v[:,:,3:]) for k,v in ref.items()}
    continued=compare(suffix,values(resumed,names))
    reset=compare(suffix,values(cold,names),10.)
    parallel=compare(ref,values(consumer.forward_checked(model,x,state,scan_mode='parallel'),names))
    bad=0
    for arg in (state[1:],[(v+1,v)]+state[1:],[(v.to(torch.float64),v)]+state[1:]):
        try:
            consumer.forward_checked(model,x,arg)
        except ValueError:
            bad+=1
    check(bad==3,'initial state guards')
    arrays={k:t.detach().numpy() for k,t in ref.items()}
    np.savez(directory/(tag+'_outputs.npz'),**arrays)
    result=dict(output_sha={k:digest(np.ascontiguousarray(a).tobytes()) for k,a in arrays.items()},
                continuation_max_abs=continued,reset_max_abs=reset,parallel_max_abs=parallel,
                boundary_sha=digest(path.read_bytes()),rejected_states=bad,heads=names)
    if export:
        # Fixed-shape numerical graph, original source. No gradients or fitting.
        with torch.no_grad():
            def flat(output):
                return values(output,names)
            exported=torch.export.export(model,(x,),{'state':state},strict=False)
            model_out=exported.module()(x,state=state)
            result['export_max_abs']=compare(ref,flat(model_out))
            names_actual=dict(model.named_parameters())
            named=dict(exported.state_dict)
            check(set(names_actual)==set(named),'export state')
            for key in named:
                check(torch.equal(named[key],names_actual[key]),key)
            result['exported_parameters']=sum(t.numel() for t in named.values())
            result['export_nodes']=len(list(exported.graph.nodes))
            if tag=='smoke':
                p=directory/'event.pt2'
                torch.export.save(exported,p)
                readback=torch.export.load(p)
                result['export_readback_max_abs']=compare(ref,flat(readback.module()(x,state=state)))
            del exported
    return result

def specialize(work,version,out,sizes,export):
    global torch
    sys.path.insert(0,str(work/version))
    import torch
    from tools.hcsn.direct_stem_20261227 import consumer,program
    from tools.hcsn.direct_stem_20261227.hia_renewal import native_renewal as nr
    from tools.hcsn.direct_stem_20261227.upstream.model import affine_coefficients
    from tools.hcsn.foundation_20261227.artifacts import ArtifactError
    torch.set_num_threads(4)
    check(torch.version.cuda is None,'requires CPU-only build')
    out.mkdir(mode=0o700,parents=True)
    pin={'v1':OLD_MODEL,'v2':NEW_MODEL}[version]
    check(nr.MODEL_SHA==program.check_upstream_source()['model.py']==pin,'identity')
    result=dict(torch=torch.__version__,numpy=np.__version__,cuda=None,model=pin,profiles={})
    with tempfile.TemporaryDirectory(dir='/dev/shm') as td:
        trace=nr.NativeReturnPrefix(td)
        try:
            native=nr.NativeRenewal(Path(nr.__file__).parent,trace)
            result['hia']=nr.compare_upstream(native,work/version)
            trace.finish('scientific_checks_completed')
            check(native.calls==308 and trace.returned==308,'HIA retention')
            result['hia_calls']=native.calls
        except Exception:
            if not trace.closed and not trace.poisoned:
                trace.finish('failed')
            raise
        finally:
            trace.release()
    # Wider than the deployed clock. Identify formula instability, not observed in-domain failure.
    extremes={}
    for dtype,duration in [(torch.float32,1024.),(torch.float64,8192.)]:
        q=affine_coefficients(torch.tensor([-10.],dtype=dtype),torch.zeros(1,dtype=dtype),
                             duration,duration)
        invalid=[k for k in nr.NAMES if not torch.isfinite(q[k]).all()]
        check(bool(invalid)==(version=='v1'),'negative-gap stress')
        extremes[str(dtype)]=dict(duration=duration,nonfinite=invalid)
    result['extended_duration']=extremes
    other='v2' if version=='v1' else 'v1'
    try:
        consumer.load_direct_stem(work/other/'smoke')
    except ArtifactError as exc:
        check('not a direct-stem checkpoint' in str(exc),'unexpected schema rejection')
    else:
        raise ValueError('cross-profile load admitted')
    result['cross_profile_rejected']=True
    for size in sizes:
        folder=work/version/size
        model,receipt=consumer.load_direct_stem(folder)
        manifest=json.loads((folder/'manifest.json').read_bytes())
        identity=payload(model,manifest)
        check(identity==catalog(folder)['ordered_payload'],'aggregate')
        numerical=probe(model,consumer,out,size,export)
        result['profiles'][size]=dict(assigned=receipt['assigned_scalars'],
            tensors=receipt['parameter_tensors'],rng_unchanged=receipt['cpu_rng_unchanged'],
            assigned_payload=identity,**numerical)
        del model
        gc.collect()
        print(version,size,'complete',flush=True,file=sys.stderr)
    return result

def main(work,out,sizes,export):
    import subprocess
    out.mkdir(mode=0o700,parents=True)
    profiles={}
    for ver in ('v1','v2'):
        flags=['--no-export'] if not export else []
        raw=subprocess.check_output([sys.executable,'-B','-I',str(Path(__file__).resolve()),
            str(work),str(out/ver),'--profile',ver,*flags,'--sizes',*sizes])
        profiles[ver]=json.loads(raw)
    diffs={}
    for size in sizes:
        def read(ver):
            with np.load(out/ver/(size+'_outputs.npz'),allow_pickle=False) as z:
                return {k:z[k] for k in z.files}
        a,b=read('v1'),read('v2')
        diffs[size]={k:dict(absolute_max=float(np.max(np.abs(v-b[k]))),
                      unequal=int(np.count_nonzero(v!=b[k])),elements=int(v.size)) for k,v in a.items()}
        check(max(r['absolute_max'] for r in diffs[size].values())<5e-5,'version drift')
    return dict(profiles=profiles,differences=diffs,export=export,
                inputs=[2,7,32],optimization_steps=0)

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('work',type=Path)
    cli.add_argument('out',type=Path)
    cli.add_argument('--profile',choices=('v1','v2'))
    cli.add_argument('--sizes',nargs='+',default=['smoke','0.1B','0.5B','1B'])
    cli.add_argument('--no-export',action='store_true')
    args=cli.parse_args()
    args.work=args.work.resolve()
    args.out=args.out.resolve()
    if args.profile:
        result=specialize(args.work,args.profile,args.out,args.sizes,not args.no_export)
    else:
        result=main(args.work,args.out,args.sizes,not args.no_export)
    print(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
