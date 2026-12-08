"""Paired-budget comparison on restored original AudioMNIST data.

Example:
  OPENBLAS_NUM_THREADS=1 python run_receiver_comparison.py --source ORIGINAL_DIR
    --law law.npz --models evidence/models --data ORIGINAL_DATA --out NEW_OUTPUT
    --budgets 3 15 45

No test arrays or labels are decoded during fit. A distinct process evaluates only after
every candidate and its source identities are sealed. Defaults to the first
prespecified budget rung; all rungs must be explicitly named for a full run.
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
from fit_receiver_jvp import fit_direct_jvp

SEEDS=(271,577,911)
ARMS=('direct_finite_difference','direct_jvp','bp','lora')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dump(path,obj):path.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')


def original(source):
    sys.path.insert(0,str(source))
    spec=importlib.util.spec_from_file_location('original_audio_fit',source/'fit.py')
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def load_parent(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k] for k in z.files}


def fit(a):
    if (a.out/'SEAL.json').exists():raise FileExistsError('output already sealed; use a fresh directory')
    a.out.mkdir(parents=True,exist_ok=True);(a.out/'models').mkdir(exist_ok=True)
    required=[a.data/(s+'_'+part+'.npz') for s in ('old','new') for part in ('cal','dev')]
    for f in required:
        if not f.is_file():raise FileNotFoundError(f)
    m=original(a.source);law=m.Cell(a.law)
    pools=m.threadpool_info()
    if any(p.get('num_threads',1)>1 for p in pools):
        raise RuntimeError('set OPENBLAS_NUM_THREADS=1, OMP_NUM_THREADS=1 and MKL_NUM_THREADS=1 before startup')
    protocols=[Path(__file__).with_name(n) for n in ('MATCHED_RECEIVER_PROTOCOL.md','receiver_jvp.py','fit_receiver_jvp.py','run_receiver_comparison.py')]
    inputs={str(f):sha(f) for f in required+[a.law]+[a.models/f'parent_{s}.npz' for s in SEEDS]}
    sources={str(f):sha(f) for f in protocols+[a.source/'receiver.py',a.source/'fit.py']}
    roles={'law':sha(a.law),'receiver_source':sha(a.source/'receiver.py'),'fit_source':sha(a.source/'fit.py'),
           'parents':{str(s):sha(a.models/f'parent_{s}.npz') for s in SEEDS},
           'calibration_development':{f.name:sha(f) for f in required},
           'implementation':{f.name:sha(f) for f in protocols}}
    dump(a.out/'RUN_MANIFEST.json',{'budgets':a.budgets,'seeds':SEEDS,'arms':ARMS,'clock':'single-thread process CPU',
         'inputs':inputs,'sources':sources,'roles':roles,'scope':'cached-feature same-site editing and historical replay; no fresh generalization claim',
         'test_labels_loaded_during_fit':False,'numpy_version':np.__version__,
         'scipy_version':sys.modules['scipy'].__version__,'python':sys.version,'platform':platform.platform(),
         'threadpools':pools})
    prep={};receipts=[]
    for si,seed in enumerate(SEEDS):
        wall=time.perf_counter();cpu=time.process_time()
        p=load_parent(a.models/f'parent_{seed}.npz')
        cal={s:m.panel(a.data,s+'_cal',p,law,True) for s in ('old','new')}
        dv={s:m.panel(a.data,s+'_dev',p,law) for s in ('old','new')}
        base=m.dev_metrics(dv,p['W'],p,law)
        prep[str(seed)]={'cpu':time.process_time()-cpu,'wall':time.perf_counter()-wall,'base_dev':base}
        for budget in a.budgets:
            for offset in range(len(ARMS)):
                arm=ARMS[(si+offset)%len(ARMS)]
                if arm.startswith('direct_'):
                    method=arm[len('direct_'):]
                    w,receipt=fit_direct_jvp(seed,budget,p,law,cal,dv,base,original_fit=m,jacobian=method)
                else:
                    w,receipt=m.fit_arm(seed,budget,arm,p,law,cal,dv,base)
                name=f'{arm}_{seed}_{budget:g}'
                file=a.out/'models'/(name+'.npz');np.savez_compressed(file,W=w)
                receipt['candidate_sha256']=sha(file);receipt['file']=str(file.relative_to(a.out));receipt['arm']=arm
                dump(a.out/(name+'.json'),receipt);receipts.append(receipt)
                print('FIT_COMPLETE',name,flush=True)
    dump(a.out/'PREPARATION.json',prep)
    seals={str(p.relative_to(a.out)):sha(p) for p in sorted(a.out.rglob('*')) if p.is_file()}
    dump(a.out/'SEAL.json',{'files':seals,'candidate_count':len(receipts),'time_unix':time.time(),
                          'test_labels_loaded':False,'test_source_hashes':{s:sha(a.data/(s+'_test.npz')) for s in ('old','new')}})


def intervals(diffs,speaker):
    labels=np.unique(speaker);means=np.array([diffs[:,speaker==s].mean(1) for s in labels])
    rng=np.random.default_rng(81208);sample=rng.integers(0,len(labels),size=(5000,len(labels)))
    vals=means[sample].mean((1,2))*100
    return np.quantile(vals,[.025,.975]).tolist()


def evaluate(a):
    seal=json.loads((a.out/'SEAL.json').read_text())
    for rel,identity in seal['files'].items():
        if sha(a.out/rel)!=identity:raise ValueError('sealed artifact changed: '+rel)
    manifest=json.loads((a.out/'RUN_MANIFEST.json').read_text())
    if a.budgets!=manifest['budgets'] or list(SEEDS)!=manifest['seeds'] or list(ARMS)!=manifest['arms']:
        raise ValueError('evaluation settings do not match the sealed fit')
    for path,identity in {**manifest['sources'],**manifest['inputs']}.items():
        if sha(Path(path))!=identity:raise ValueError('input/source changed: '+path)
    # Validate the files actually selected by the evaluation CLI, not only the
    # original path strings. Equal-content relocation is allowed.
    roles=manifest['roles']
    actual=[(a.law,roles['law']),(a.source/'receiver.py',roles['receiver_source']),
            (a.source/'fit.py',roles['fit_source'])]
    actual += [(a.models/f'parent_{s}.npz',roles['parents'][str(s)]) for s in SEEDS]
    actual += [(a.data/name,value) for name,value in roles['calibration_development'].items()]
    actual += [(Path(__file__).with_name(name),value) for name,value in roles['implementation'].items()]
    for file,identity in actual:
        if sha(file)!=identity:raise ValueError('actual evaluation role differs from sealed fit: '+str(file))
    for s in ('old','new'):
        if sha(a.data/(s+'_test.npz'))!=seal['test_source_hashes'][s]:raise ValueError('test source changed')
    m=original(a.source);law=m.Cell(a.law)
    pools=m.threadpool_info()
    if any(p.get('num_threads',1)>1 for p in pools):
        raise RuntimeError('evaluation must use the same single-thread BLAS policy as fitting')
    loadmark=time.perf_counter()
    data={s:m.load_data(a.data,s+'_test') for s in ('old','new')}
    common_test_load_wall=time.perf_counter()-loadmark
    prep=json.loads((a.out/'PREPARATION.json').read_text())
    methods=['keep']+[f'{arm}_{budget:g}' for budget in a.budgets for arm in ARMS]
    allcorrect={key:{s:[] for s in ('old','new')} for key in methods};rows=[];saved={}
    for split in data:
        saved[split+'_labels']=data[split][1];saved[split+'_speakers']=data[split][2]
    for seed in SEEDS:
        p=load_parent(a.models/f'parent_{seed}.npz')
        mark=time.perf_counter();keys={s:m.encode(data[s][0],p,law) for s in data};keywall=time.perf_counter()-mark
        for key in methods:
            evaluationmark=time.perf_counter()
            if key=='keep':w=p['W'];arm='keep';budget=0
            else:
                arm,budgettext=key.rsplit('_',1);budget=float(budgettext)
                with np.load(a.out/'models'/f'{arm}_{seed}_{budget:g}.npz') as z:w=z['W']
            row={'seed':seed,'method':key,'test_key_wall':keywall}
            mark=time.perf_counter();cpu=time.process_time()
            for s in data:
                z,_=m.scores(keys[s],w,p,law);y=data[s][1];correct=z.argmax(1)==y
                saved[f'{key}_{seed}_{s}_scores']=z
                allcorrect[key][s].append(correct)
                row[s+'_accuracy']=float(correct.mean());row[s+'_brier']=float(m.brier(z,y).mean())
            row['score_cpu']=time.process_time()-cpu;row['score_wall']=time.perf_counter()-mark
            row['candidate_load_and_score_wall']=time.perf_counter()-evaluationmark
            receipt={} if key=='keep' else json.loads((a.out/f'{arm}_{seed}_{budget:g}.json').read_text())
            row['fit_cpu']=receipt.get('cpu',0.);row['fit_wall']=receipt.get('wall',0.)
            row['cached_editing_scoring_wall_subtotal']=prep[str(seed)]['wall']+row['fit_wall']+common_test_load_wall+keywall+row['candidate_load_and_score_wall']
            rows.append(row)
    summary={}
    for key in methods:
        if key=='keep':continue
        changes={s:(np.asarray(allcorrect[key][s],float)-np.asarray(allcorrect['keep'][s],float)) for s in data}
        gains=changes['new'].mean(1);loss=changes['old'].mean(1)
        summary[key]={'new_accuracy':float(np.mean(allcorrect[key]['new'])),'old_accuracy':float(np.mean(allcorrect[key]['old'])),
                      'new_delta_pp':float(gains.mean()*100),'old_delta_pp':float(loss.mean()*100),
                      'pass_by_parent':((gains>=.02-1e-12)&(loss>=-.02-1e-12)).tolist(),
                      'new_paired_speaker_ci95_pp':intervals(changes['new'],data['new'][2]),
                      'old_paired_speaker_ci95_pp':intervals(changes['old'],data['old'][2])}
    pairs={}
    for budget in a.budgets:
        for other in ('direct_finite_difference','bp','lora'):
            jkey=f'direct_jvp_{budget:g}';okey=f'{other}_{budget:g}'
            pairs[f'{jkey}_minus_{okey}']={}
            for s in data:
                delta=np.asarray(allcorrect[jkey][s],float)-np.asarray(allcorrect[okey][s],float)
                pairs[f'{jkey}_minus_{okey}'][s]={'delta_pp':float(delta.mean()*100),'speaker_ci95_pp':intervals(delta,data[s][2])}
    np.savez_compressed(a.out/'REPLAY_PREDICTIONS.npz',**saved)
    dump(a.out/'REPLAY_RESULT.json',{'scope':'Historical test replay, after model seal; cached features, no fresh unseen-data claim.',
                                  'pipeline_clock_scope':'Cached editing+scoring wall subtotal: cal/dev keys and frozen parent load + fit + test data load + test keys + candidate load/score. Excludes waveform preprocessing, acquisition, original parent training, process startup/imports, law load, source/input hashing, candidate save/hash, seal and role verification, final report/bootstrap/serialization. CPU fields separately cover prep, fit and scores only; no complete CPU pipeline claim.',
                                  'prediction_sha256':sha(a.out/'REPLAY_PREDICTIONS.npz'),
                                  'methods':summary,'paired':pairs,'per_parent':rows,'seal_sha256':sha(a.out/'SEAL.json')})
    print('REPLAY_COMPLETE',str(a.out/'REPLAY_RESULT.json'),flush=True)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,required=True);ap.add_argument('--law',type=Path,required=True)
    ap.add_argument('--models',type=Path,required=True);ap.add_argument('--data',type=Path,required=True);ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--budgets',type=float,nargs='+',default=[3]);ap.add_argument('--phase',choices=['all','fit','evaluate'],default='all')
    a=ap.parse_args()
    if any(x not in (3.,15.,45.) for x in a.budgets):raise ValueError('prespecified budget rungs are 3,15,45')
    if a.budgets!=sorted(set(a.budgets)):raise ValueError('budgets must be unique and increasing')
    all_start=time.perf_counter()
    if a.phase in ('fit','all'):
        mark=time.perf_counter();cpu=time.process_time();fit(a)
        dump(a.out/'FIT_PHASE_TIMING.json',{'wall_seconds':time.perf_counter()-mark,'process_cpu_seconds':time.process_time()-cpu,
             'scope':'Entire fit function including source/law/data/parent loads, hashing, all arms, preparation, candidate writes, and seal; Python startup/imports before main excluded. Aggregate across arms, not per-method time.'})
    if a.phase=='evaluate':
        mark=time.perf_counter();cpu=time.process_time();evaluate(a)
        dump(a.out/'EVALUATE_PHASE_TIMING.json',{'wall_seconds':time.perf_counter()-mark,'process_cpu_seconds':time.process_time()-cpu,
             'scope':'Entire evaluation function including source/role/seal checks, loads, scoring, bootstrap, predictions and report serialization; Python startup/imports before main excluded. Aggregate across arms, not per-method time.'})
    elif a.phase=='all':
        args=[v for v in sys.argv[1:]]
        if '--phase' in args:
            i=args.index('--phase');args[i+1]='evaluate'
        else:args+=['--phase','evaluate']
        subprocess.run([sys.executable,str(Path(__file__).resolve()),*args],check=True,env=os.environ.copy())
        dump(a.out/'ALL_PHASE_TIMING.json',{'wall_seconds':time.perf_counter()-all_start,
             'scope':'Complete fit plus separate evaluation child process, including child startup and both phase timing receipts; initial interpreter startup/imports and this final receipt write excluded. Aggregate study time, not an architecture speed ratio.'})


if __name__=='__main__':main()
