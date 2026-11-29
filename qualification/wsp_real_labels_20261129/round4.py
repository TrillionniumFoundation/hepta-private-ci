"""Single objective-matching ablation; no new BP fit or held-based penalty."""
import argparse
import hashlib
import json
from pathlib import Path
import tarfile
import time
import numpy as np
import core
import objective_compiler
import radius_exact
import run_study
from run_study import arrays, save, sha, SEEDS

HERE = Path(__file__).resolve().parent
BASELINES = {'prior_kl_capped_fisher':'one_gradient_exact_fisher',
             'prior_bp128':'prior_bp_full_function'}


def validate(p):
    for name,expected in p['source_sha256'].items():
        if sha(HERE/name) != expected:
            raise ValueError(('source changed',name))


def fit(p,out,baseline):
    validate(p);out.mkdir(exist_ok=False);began=time.perf_counter()
    for name,expected in p['baseline_sha256'].items():
        if sha(baseline/name) != expected:raise ValueError(('baseline changed',name))
    save(out/'NUMERICAL.json',objective_compiler.numerical())
    prior=json.loads((baseline/'SELECTION.json').read_text());heads={};raw={};records={}
    with np.load(baseline/'SELECTED_HEADS.npz',allow_pickle=False) as old:
        for seed in SEEDS:
            with tarfile.open(run_study.SOURCES[seed],'r') as archive:
                if hashlib.sha256(archive.extractfile('parent.pt').read()).hexdigest()!=p['inputs'][str(seed)]['parent.pt']:
                    raise ValueError('actual parent identity')
            data=arrays(seed,'basis.npz',p)
            x,t,w,dev=(data[k].astype('float64') for k in ('train','text','W0','dev'))
            started=time.perf_counter();delta,math=objective_compiler.compile_head(x,t,data['train_y'],w)
            compile_s=time.perf_counter()-started
            selection=time.perf_counter();candidates=[('keep',w.astype('float32'))];admission=[]
            for scale in (.25,.5,1.):
                candidate,receipt=radius_exact.represented_candidate(w,delta,scale)
                receipt['norm_ratio']=float(np.linalg.norm(candidate.astype('float64')-w)/np.linalg.norm(w))
                receipt['f32_head_sha256']=hashlib.sha256(candidate.astype('<f4').tobytes()).hexdigest()
                candidates.append((f'scale{scale:g}',candidate));admission.append(receipt)
            selected,decision=core.choose(dev,t,data['dev_y'],w,candidates)
            if not radius_exact.admitted(selected,w):raise ValueError('final F32 radius')
            decision.update({'math':math,'admission':admission,'compile_s':compile_s,
                             'selection_and_admission_s':time.perf_counter()-selection,
                             'total_method_s':time.perf_counter()-started})
            rows={'objective_matched':decision,'parent':{'name':'keep'}}
            heads[f'{seed}/objective_matched']=selected;heads[f'{seed}/parent']=w.astype('float32')
            raw[f'{seed}/objective_matched']=delta
            for name,source in BASELINES.items():
                heads[f'{seed}/{name}']=old[f'{seed}/{source}'].copy()
                choice=prior['parents'][str(seed)][source]
                rows[name]=choice.get('copied_prior_selection',choice)
            records[str(seed)]=rows
            print(json.dumps({'seed':seed,'choice':decision['name'],'method_s':decision['total_method_s']}),flush=True)
    np.savez_compressed(out/'SELECTED_HEADS.npz',**heads);np.savez_compressed(out/'RAW_DELTAS.npz',**raw)
    save(out/'SELECTION.json',{'protocol_sha256':sha(HERE/'ROUND4_PROTOCOL.json'),
        'heads_sha256':sha(out/'SELECTED_HEADS.npz'),'deltas_sha256':sha(out/'RAW_DELTAS.npz'),
        'parents':records,'held_decoded_this_round':False,'historical_held_known':True,
        'fit_wall_s':time.perf_counter()-began,'finished_unix_ns':time.time_ns()})


def confirm(p,out):
    validate(p);seal=json.loads((out/'SELECTION.json').read_text())
    if seal['protocol_sha256']!=sha(HERE/'ROUND4_PROTOCOL.json') or seal['heads_sha256']!=sha(out/'SELECTED_HEADS.npz'):
        raise ValueError('seal changed')
    started=time.perf_counter();rows={};scores={};losses={};actors0=None
    with np.load(out/'SELECTED_HEADS.npz',allow_pickle=False) as heads:
        for seed in SEEDS:
            d=arrays(seed,'held.npz',p);x,t=(d[k].astype('float64') for k in ('held','text'));y=d['held_y']
            actors=np.array([str(v).split('_')[0] for v in d['held_ids']])
            if actors0 is not None and not np.array_equal(actors,actors0):raise ValueError('held identity')
            actors0=actors;w=heads[f'{seed}/parent'].astype('float64');parent=core.metrics(core.scores(x,t,w),y)
            for arm,choice in seal['parents'][str(seed)].items():
                c=heads[f'{seed}/{arm}'];admitted=radius_exact.admitted(c,w)
                if not admitted:raise ValueError('sealed exact F32 admission')
                z=core.scores(x,t,c.astype('float64'));m=core.metrics(z,y)
                devpass=arm!='parent' and choice['candidates'][choice['index']]['quality_pass']
                rows[f'{seed}/{arm}']={'metrics':m,'parent':parent,'dev_pass':devpass,
                    'held_pass':core.quality_pass(m,parent),'admitted':admitted,
                    'joint_pass':bool(devpass and core.quality_pass(m,parent))}
                scores[f'{seed}/{arm}']=z;losses[seed,arm]=-core.logsoftmax(z)[np.arange(len(y)),y]
    arms=tuple(seal['parents']['137']);summary={}
    for arm in arms:
        summary[arm]={'joint_passes':sum(rows[f'{s}/{arm}']['joint_pass'] for s in SEEDS),
            'mean':{g:{v:float(np.mean([rows[f'{s}/{arm}']['metrics'][g][v] for s in SEEDS]))
                       for v in ('nll','top1')} for g in ('new','old','all')}}
    unique=np.unique(actors);draws=np.random.default_rng(229711).integers(len(unique),size=(4000,len(unique)))
    contrasts={}
    for arm in ('parent','prior_kl_capped_fisher','prior_bp128'):
        delta=np.mean([losses[s,'objective_matched']-losses[s,arm] for s in SEEDS],axis=0);pair={}
        for group,mask in {'new':y<36,'old':y>=36,'all':np.ones(len(y),dtype=bool)}.items():
            n=np.array([np.sum(mask&(actors==a)) for a in unique]);total=np.array([np.sum(delta[mask&(actors==a)]) for a in unique])
            boot=total[draws].sum(1)/n[draws].sum(1)
            pair[group]={'mean':float(delta[mask].mean()),'percentile95':np.quantile(boot,[.025,.975]).tolist()}
        contrasts[arm]=pair
    np.savez_compressed(out/'HELD_SCORES.npz',**scores,labels=y,ids=d['held_ids'])
    result={'summary':summary,'rows':rows,'objective_matched_minus_nll':contrasts,
        'selection_sha256':sha(out/'SELECTION.json'),'scores_sha256':sha(out/'HELD_SCORES.npz'),
        'held_replay_s':time.perf_counter()-started,'new_optimizer_updates':0,
        'analytic_head_gradients':3,'analytic_jvps':48,'new_finite_probes':0,
        'new_blind_test':False,'production_promotion':False,'equal_quality_speedup_claim':False}
    save(out/'RESULTS.json',result);print(json.dumps(summary,indent=1),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=('fit','confirm','numerical'))
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--baselines',type=Path,default=HERE/'results_v3b')
    parser.add_argument('--inputs',type=Path);a=parser.parse_args()
    if a.mode=='numerical':print(json.dumps(objective_compiler.numerical()));raise SystemExit
    if a.inputs:run_study.SOURCES={s:a.inputs/f'basis-parent-{s}.tar' for s in SEEDS}
    p=json.loads((HERE/'ROUND4_PROTOCOL.json').read_text())
    if a.mode=='fit':fit(p,a.output,a.baselines)
    else:confirm(p,a.output)
