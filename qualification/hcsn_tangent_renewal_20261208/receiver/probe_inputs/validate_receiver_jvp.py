"""Check the AudioMNIST receiver JVP against independent reverse/FD paths.

Optionally supply --law and --parent restored from the repository. Without a
law, this generates a deterministic synthetic interpolation table strictly for
the derivative test. It never reports a synthetic table as scientific evidence
for the original He-Xiong or AudioMNIST model.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from time import perf_counter
import numpy as np
from receiver_jvp import scores_jvp, branch_changes


def load_module(path):
    spec=importlib.util.spec_from_file_location('audited_receiver',path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


def synthetic_law(path):
    u,x=np.meshgrid(np.linspace(-1,1,81),np.linspace(0,1.2,97),indexing='ij')
    fields=np.stack([
        .6*np.expm1(x)*(1+.2*u)+.1*u*u,
        np.exp(-.8*x)*(1+.15*u)+.02*u*x*x,
        np.exp(-.7*x)*(1-.1*u),
        .18+.04*np.tanh(.3*u+.8*x)
    ],axis=-1)
    np.savez(path,fields=fields,center=np.array([.2,.8,0.,0.]),k=.23)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--receiver',type=Path,required=True)
    ap.add_argument('--law',type=Path)
    ap.add_argument('--parent',type=Path)
    ap.add_argument('--keys',type=Path,help='Optional NPZ with a keys array only; no labels are read')
    ap.add_argument('--out',type=Path,default=Path(__file__).with_name('receiver_jvp_validation.json'))
    args=ap.parse_args();original=load_module(args.receiver)
    rng=np.random.default_rng(81208)
    if args.law is None:
        law_path=Path(__file__).with_name('synthetic_law_derivative_fixture.npz')
        synthetic_law(law_path);source='synthetic derivative fixture'
    else:law_path=args.law;source='restored actual law table'
    law=original.Cell(law_path)
    width=12;steps=6
    if args.parent:
        with np.load(args.parent,allow_pickle=False) as z:parent={k:z[k] for k in z.files}
        width=parent['W'].shape[1];steps=len(parent['hm'])//(width*4)
    else:
        parent={'W':rng.normal(scale=.2,size=(width,width)),
                'head':rng.normal(scale=.1,size=(steps*width*4,10)),
                'hm':rng.normal(scale=.1,size=steps*width*4),
                'bias':rng.normal(scale=.1,size=10)}
    if args.keys:
        with np.load(args.keys,allow_pickle=False) as z:
            if z.files!=['keys']:raise ValueError('unlabelled probe file must contain only keys')
            keybank=z['keys'].astype(np.float64)
        if keybank.ndim!=3 or keybank.shape[1:]!=(steps,parent['W'].shape[0]) or len(keybank)<240:
            raise ValueError('need at least 240 compatible unlabelled key sequences')
        keys=keybank[:9]
    else:
        keybank=None
        keys=rng.normal(scale=.5,size=(9,steps,parent['W'].shape[0]))
    dirs=rng.normal(size=(16,)+parent['W'].shape)
    dirs/=np.linalg.norm(dirs,axis=(1,2),keepdims=True)
    scores,jac,diag=scores_jvp(keys,parent['W'],parent,law,dirs,diagnostics=True)
    reference=original.scores(keys,parent['W'],parent,law)[0]
    forward_error=float(np.max(np.abs(scores-reference)))
    target=rng.normal(size=scores.shape)
    reverse=original.delta_grad(keys,parent['W'],parent,law,target)
    reverse_direction=np.einsum('ij,rij->r',reverse,dirs)
    jvp_direction=np.einsum('no,nor->r',2*(scores-target)/scores.size,jac)
    reverse_error=float(np.max(np.abs(reverse_direction-jvp_direction)))
    sweep=[]
    for h in (.018,.003,.001,.0001,.00001,.000001,.0000001,.00000001):
        fd=[];crossings=0
        for direction in dirs:
            plus,_,pd=scores_jvp(keys,parent['W']+h*direction,parent,law,dirs[:1],diagnostics=True)
            minus,_,md=scores_jvp(keys,parent['W']-h*direction,parent,law,dirs[:1],diagnostics=True)
            # Values are also checked independently through the original path.
            native_plus=original.scores(keys,parent['W']+h*direction,parent,law)[0]
            native_minus=original.scores(keys,parent['W']-h*direction,parent,law)[0]
            assert np.allclose(plus,native_plus,atol=1e-12,rtol=1e-12)
            assert np.allclose(minus,native_minus,atol=1e-12,rtol=1e-12)
            fd.append((native_plus-native_minus)/(2*h))
            crossings+=branch_changes(diag,pd)+branch_changes(diag,md)
        fd=np.stack(fd,axis=-1)
        sweep.append({'step':h,'absolute_max_error':float(np.max(np.abs(fd-jac))),
                      'relative_frobenius_error':float(np.linalg.norm(fd-jac)/np.linalg.norm(jac)),
                      'branch_coordinate_changes':crossings})
    assert forward_error<1e-10,(forward_error,source)
    assert reverse_error<1e-10,(reverse_error,source)
    smooth_checks=[r for r in sweep if r['branch_coordinate_changes']==0]
    assert smooth_checks,'No tested finite-difference step stayed inside the baseline pieces'
    best_smooth=min(smooth_checks,key=lambda r:r['relative_frobenius_error'])
    assert best_smooth['relative_frobenius_error']<1e-5,best_smooth
    # Isolate directional-Jacobian assembly only. Full pipelines are not timed.
    benchkeys=keybank[:240] if keybank is not None else rng.normal(scale=.5,size=(240,steps,parent['W'].shape[0]))
    def run_jvp():return scores_jvp(benchkeys,parent['W'],parent,law,dirs)
    def run_fd():
        base=original.scores(benchkeys,parent['W'],parent,law)[0]
        allj=[]
        for direction in dirs:
            hi=original.scores(benchkeys,parent['W']+.018*direction,parent,law)[0]
            lo=original.scores(benchkeys,parent['W']-.018*direction,parent,law)[0]
            allj.append((hi-lo)/.036)
        return base,np.stack(allj,axis=-1)
    run_jvp();run_fd();times={'jvp':[],'finite_difference':[]}
    for i in range(15):
        methods=[('jvp',run_jvp),('finite_difference',run_fd)]
        if i%2:methods.reverse()
        for name,fn in methods:
            start=perf_counter();fn();times[name].append(perf_counter()-start)
    timing={name:{'median_seconds':float(np.median(values)),
                  'min_seconds':float(np.min(values)),
                  'max_seconds':float(np.max(values))} for name,values in times.items()}
    report={'law_kind':source,'law_file':str(law_path),
            'law_sha256':hashlib.sha256(law_path.read_bytes()).hexdigest(),
            'receiver_source':str(args.receiver),
            'receiver_sha256':hashlib.sha256(args.receiver.read_bytes()).hexdigest(),
            'parent_kind':'restored checkpoint' if args.parent else 'synthetic weights',
            'keys_kind':'recorded real waveform-derived boundary keys, labels absent' if args.keys else 'synthetic keys',
            'keys_sha256':hashlib.sha256(args.keys.read_bytes()).hexdigest() if args.keys else None,
            'forward_max_abs_error':forward_error,
            'reverse_direction_max_abs_error':reverse_error,
            'best_within_piece_finite_difference':best_smooth,
            'finite_difference_sweep':sweep,
            'branch_diagnostics':{k:v for k,v in diag.items() if k!='branch_states'},
            'jacobian_microbenchmark':timing,
            'jacobian_assembly_speed_ratio_fd_over_jvp':timing['finite_difference']['median_seconds']/timing['jvp']['median_seconds'],
            'timing_scope':'240 key sequences (see keys_kind), 6 steps unless parent overrides, 16 tangent directions, 15 balanced repeats; excludes data, direction-bank, solves, line-search, dev/test and agent costs; not a task-quality or end-to-end speed result.'}
    args.out.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
