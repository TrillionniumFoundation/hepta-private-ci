"""One label-free second-moment program for the actual fixed hidden receiver.

Compile does not decode labels. Development selection is a separate process.
There is no path for loading test arrays or a new bias parameter.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import numpy as np

SEEDS=(271,577,911)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def receiver(path):
    spec=importlib.util.spec_from_file_location('stat_wsp_original_receiver',path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def load_parent(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k] for k in z.files}


def sqrt_pair(matrix):
    if not np.isfinite(matrix).all():raise ArithmeticError('nonfinite moment matrix')
    values,vectors=np.linalg.eigh((matrix+matrix.T)/2)
    if not np.isfinite(values).all() or values.min()<=0:raise ArithmeticError('nonpositive spectrum')
    root=(vectors*np.sqrt(values))@vectors.T
    inverse=(vectors/np.sqrt(values))@vectors.T
    return root,inverse,values


def compile_all(a):
    if (a.out/'CANDIDATE_SEAL.json').exists():raise FileExistsError('existing sealed study')
    a.out.mkdir(exist_ok=True,parents=True)
    start=time.perf_counter();cpu=time.process_time();module=receiver(a.receiver);law=module.Cell(a.law)
    identities={'receiver':sha(a.receiver),'law':sha(a.law),'implementation':sha(Path(__file__)),
                'protocol':sha(Path(__file__).with_name('STATISTICAL_WSP_PROTOCOL.md')),
                'parents':{str(s):sha(a.parents/f'parent_{s}.npz') for s in SEEDS},
                'data':{f'{domain}_{part}.npz':sha(a.data/f'{domain}_{part}.npz')
                        for domain in ('old','new') for part in ('cal','dev')}}
    dump(a.out/'SOURCE_MANIFEST.json',{'identities':identities,'numpy':np.__version__,
          'python':sys.version,'platform':platform.platform(),'seeds':SEEDS,
          'calibration_labels_decoded':False,'test_inputs_or_labels_accessed':False})
    xcal={}
    for domain in ('old','new'):
        with np.load(a.data/f'{domain}_cal.npz',allow_pickle=False) as z:xcal[domain]=z['x'].astype(np.float64)
    for seed in SEEDS:
        mark=time.perf_counter();seedcpu=time.process_time()
        p=load_parent(a.parents/f'parent_{seed}.npz');w=p['W'];d=w.shape[0]
        keys={domain:module.encode(x,p,law) for domain,x in xcal.items()}
        if not np.isfinite(w).all() or any(not np.isfinite(k).all() for k in keys.values()):
            raise ArithmeticError('malformed input or parent: nonfinite keys/weights')
        flat={domain:k.reshape(-1,d) for domain,k in keys.items()}
        moments={domain:k.T@k/len(k) for domain,k in flat.items()}
        cold,cnew=moments['old'],moments['new']
        if not np.isfinite(cold).all() or not np.isfinite(cnew).all():
            raise ArithmeticError('input moments overflowed')
        eps=1e-3*(np.trace(cold)+np.trace(cnew))/(2*d)
        A=cnew+eps*np.eye(d);B=cold+eps*np.eye(d)
        status='compiled'
        try:
            root,inv,an=sqrt_pair(A);mid,_,_=sqrt_pair(root@B@root)
            transport=inv@mid@inv;transport=(transport+transport.T)/2
            if not np.isfinite(transport).all():raise ArithmeticError('nonfinite transport')
        except (ArithmeticError,np.linalg.LinAlgError) as error:
            transport=np.eye(d);status='KEEP: '+str(error)
        delta=(transport-np.eye(d))@w
        norm=float(np.linalg.norm(delta));alpha_max=min(1.,.5*float(np.linalg.norm(w))/norm) if norm else 0.
        original_score=module.scores(keys['old'],w,p,law)[0]
        if not np.isfinite(original_score).all():raise ArithmeticError('nonfinite parent outputs')
        pred=original_score.argmax(1);checks=[];chosen=w.copy();alpha=0.
        for candidate_alpha in [alpha_max*2.**(-j) for j in range(13)]+[0.]:
            candidate=w+candidate_alpha*delta
            score=module.scores(keys['old'],candidate,p,law)[0]
            disagreement=float(np.mean(score.argmax(1)!=pred))
            checks.append({'alpha':candidate_alpha,'old_label_free_disagreement':disagreement,
                           'old_score_rms_drift':float(np.sqrt(np.mean((score-original_score)**2)))})
            if np.isfinite(score).all() and disagreement<=.01+1e-12:
                chosen=candidate;alpha=candidate_alpha;break
        effective=np.eye(d)+alpha*(transport-np.eye(d))
        transformed=flat['new']@effective
        residual=np.linalg.norm(transformed@w-flat['new']@chosen)/max(np.linalg.norm(flat['new']@chosen),1e-30)
        if residual>1e-11:raise ArithmeticError('compiled transport is not equivalent')
        singular=np.linalg.svd(flat['old'],compute_uv=False)
        rank=int(np.count_nonzero(singular>singular[0]*1e-10))
        const_coef=np.linalg.lstsq(flat['old'],np.ones(len(flat['old'])),rcond=1e-10)[0]
        const_res=float(np.linalg.norm(flat['old']@const_coef-1)/np.sqrt(len(flat['old'])))
        post=effective.T@cnew@effective
        np.savez_compressed(a.out/f'candidate_{seed}.npz',W=chosen)
        np.savez_compressed(a.out/f'statistics_{seed}.npz',C_old=cold,C_new=cnew,
            mean_old=flat['old'].mean(0),mean_new=flat['new'].mean(0),
            transport=transport,effective_transport=effective,old_singular_values=singular,
            old_parent_scores=original_score,old_candidate_scores=score)
        receipt={'seed':seed,'status':status,'alpha':alpha,'alpha_max':alpha_max,'ridge':float(eps),'checks':checks,
          'old_key_rank':rank,'feature_dimension':d,'constant_feature_rms_residual':const_res,
          'regularized_transport_relative_residual':float(np.linalg.norm(transport.T@A@transport-B)/max(np.linalg.norm(B),1e-30)),
          'raw_moment_relative_gap_before':float(np.linalg.norm(cnew-cold)/max(np.linalg.norm(cold),1e-30)),
          'raw_moment_relative_gap_after':float(np.linalg.norm(post-cold)/max(np.linalg.norm(cold),1e-30)),
          'drive_compilation_relative_residual':float(residual),'changed_parameters':int(np.count_nonzero(chosen!=w)),
          'relative_weight_change':float(np.linalg.norm(chosen-w)/max(np.linalg.norm(w),1e-30)),
          'calibration_records':{k:len(v) for k,v in keys.items()},'cpu_seconds':time.process_time()-seedcpu,
          'wall_seconds':time.perf_counter()-mark,'candidate_sha256':sha(a.out/f'candidate_{seed}.npz')}
        dump(a.out/f'compile_{seed}.json',receipt)
        print('STAT_COMPILE_COMPLETE',seed,flush=True)
    dump(a.out/'COMPILE_TIMING.json',{'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu,
         'scope':'Whole compile function through candidate/statistics writes; includes source/law/parent/data load/hash, cal encoding, roots, output checks. Excludes Python startup and final seal write.'})
    dump(a.out/'CANDIDATE_SEAL.json',{'files':{p.name:sha(p) for p in sorted(a.out.iterdir()) if p.is_file()},
         'development_labels_decoded':False,'calibration_labels_decoded':False,'test_accessed':False})


def develop(a):
    start=time.perf_counter();cpu=time.process_time()
    seal=json.loads((a.out/'CANDIDATE_SEAL.json').read_text())
    for name,value in seal['files'].items():
        if sha(a.out/name)!=value:raise ValueError('frozen candidate changed: '+name)
    ids=json.loads((a.out/'SOURCE_MANIFEST.json').read_text())['identities']
    current={'receiver':sha(a.receiver),'law':sha(a.law),'implementation':sha(Path(__file__)),
             'protocol':sha(Path(__file__).with_name('STATISTICAL_WSP_PROTOCOL.md')),
             'parents':{str(s):sha(a.parents/f'parent_{s}.npz') for s in SEEDS},
             'data':{f'{domain}_{part}.npz':sha(a.data/f'{domain}_{part}.npz')
                     for domain in ('old','new') for part in ('cal','dev')}}
    if ids!=current:raise ValueError('actual roles differ from frozen source identities')
    module=receiver(a.receiver);law=module.Cell(a.law);data={}
    for domain in ('old','new'):
        with np.load(a.data/f'{domain}_dev.npz',allow_pickle=False) as z:
            data[domain]=(z['x'].astype(np.float64),z['y'],z['speaker'])
    rows=[];saved={}
    for domain,(_,y,speaker) in data.items():saved[domain+'_y']=y;saved[domain+'_speaker']=speaker
    for seed in SEEDS:
        p=load_parent(a.parents/f'parent_{seed}.npz')
        with np.load(a.out/f'candidate_{seed}.npz') as z:candidate=z['W']
        row={'seed':seed}
        for domain,(x,y,speaker) in data.items():
            keys=module.encode(x,p,law)
            for name,w in [('keep',p['W']),('compiled',candidate)]:
                score=module.scores(keys,w,p,law)[0]
                row[domain+'_'+name]=float(np.mean(score.argmax(1)==y))
                saved[f'{domain}_{name}_{seed}_scores']=score
        row['new_gain_pp']=100*(row['new_compiled']-row['new_keep'])
        row['old_change_pp']=100*(row['old_compiled']-row['old_keep'])
        row['accept']=row['new_gain_pp']>=2-1e-10 and row['old_change_pp']>=-2-1e-10
        rows.append(row)
    np.savez_compressed(a.out/'DEVELOPMENT_SCORES.npz',**saved)
    result={'scope':'One predeclared development selection only; no historical test/reserve accessed, no refit.',
            'parents':rows,'accepted_parents':sum(r['accept'] for r in rows),
            'mean_new_gain_pp':float(np.mean([r['new_gain_pp'] for r in rows])),
            'mean_old_change_pp':float(np.mean([r['old_change_pp'] for r in rows])),
            'scores_sha256':sha(a.out/'DEVELOPMENT_SCORES.npz'),
            'wall_seconds':time.perf_counter()-start,'cpu_seconds':time.process_time()-cpu}
    dump(a.out/'DEVELOPMENT_RESULT.json',result);print('STAT_DEVELOPMENT_COMPLETE',json.dumps(result),flush=True)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--receiver',type=Path,required=True);ap.add_argument('--law',type=Path,required=True)
    ap.add_argument('--parents',type=Path,required=True);ap.add_argument('--data',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True);ap.add_argument('--phase',choices=['all','compile','develop'],default='all')
    a=ap.parse_args()
    if a.phase in ('all','compile'):compile_all(a)
    if a.phase=='develop':develop(a)
    elif a.phase=='all':
        args=list(sys.argv[1:])
        if '--phase' in args:args[args.index('--phase')+1]='develop'
        else:args+=['--phase','develop']
        env={**os.environ,'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','MKL_NUM_THREADS':'1'}
        subprocess.run([sys.executable,str(Path(__file__).resolve()),*args],check=True,env=env)


if __name__=='__main__':main()
