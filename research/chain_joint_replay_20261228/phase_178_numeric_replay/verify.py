"""Arithmetic and provenance only. No project code, training, inference or network access."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import (BASE, BIND, DIFF, HEAD, PREVIOUS, H, B, R, S, ALLOW, RECEIPT, IMAGES,
                     meta, need, read_outputs, select)

SOURCES='5c3e9cf12028be7dc5bed9d51904039e98dd8bae46b7dfd41ea9f8586e36fda8'
ARCHIVE='1c72fa310cb5c114777dfc759c40b9b1fc90cb249b717b7763e5718719d50366'
MODES=('full_score_and_pathwise','omit_score_ablation')
SEEDS=(281311,281312,281313,281314)
EPS=2e-12
read=lambda n:(HERE/n).read_bytes()
wire=lambda x:json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
near=lambda a,b:math.isclose(a,b,rel_tol=EPS,abs_tol=EPS)


def bind(s, raw):
    m=s['metadata']
    keys=s['blobs']
    need(s['base']==PREVIOUS and s['head']==s['commits'][-1]==HEAD and
         len(set(s['commits']))==5 and s['delta_sha256']==DIFF,'five commits')
    need(len(keys)==31 and len(m)==29 and set(keys)==set(m)|IMAGES,'29 of 31')
    need(set(raw)==ALLOW and len(raw)==13,'retained payload count')
    for name,text in raw.items():
        b=text.encode()
        need(B(b)==keys[name] and meta(b)==m[name], 'scientific blob '+name)
    claimed=set()
    for scope, prefix in [('root_manifest',R),('hcsn_manifest',S)]:
        view=s[scope]
        need(view['source_base_sha']==BASE,'source reference')
        claimed.add(prefix+'ARTIFACTS_SHA256.json')
        for path,identity in view['files'].items():
            name=prefix+path
            claimed.add(name)
            if name not in IMAGES:
                need(identity==m[name],'artifact manifest '+name)
    need(claimed|{RECEIPT}==set(keys),'exact manifest union')
    self_claim=dict(path=RECEIPT,sha256=BIND)
    need(s['hcsn_manifest']['related_execution_receipt']==s['hcsn_readback']['execution_receipt']==self_claim
         and s['root_manifest']['shared_public_execution_receipt']==dict(repository_path=RECEIPT,sha256=BIND)
         and m[RECEIPT]['sha256']==BIND,'one shared receipt')
    deps=s['dependency_map']
    expected=['experiments/multimodal_output_portfolio/initial_state_hcsn_20261228/model.py',
              'tools/hcsn/direct_stem_20261227/upstream/model.py','tools/hcsn/direct_stem_20261227/upstream/config.py']
    need(sorted(deps,key=lambda p:deps[p]['position'])==expected and
         [deps[p]['position']for p in expected]==[0,1,2] and
         {k:dict(sha256=v['sha256'])for k,v in deps.items()}==s['hcsn_manifest']['dependencies'],
         'ordered dependency list')
    return dict(base=PREVIOUS,head=HEAD,source_reference=BASE,changed_files=31,
                original_git_blobs_checked_in_collection=29,original_git_blobs_in_flat_archive=len(raw),
                preexisting_dependencies=3,missing_images=sorted(IMAGES),one_joint_receipt_sha256=BIND)


def joint(s):
    r=s['joint']
    need((r['provider'],r['state'],r['release_phase'])==('colab','COLLECTED','released')
         and r['actual_spec']['accelerator']=='NONE' and r['science_submit_attempts']==1
         and r['outcome']==dict(compute_succeeded=True,provider_terminal_state='succeeded')
         and r['phase_exit_codes']=={'plan':0,'execute':0,'collect':0}
         and r['missing_expected_artifacts']==[] and r['bundle_all_passed'] is True,'shared job')
    need([(p['name'],p['artifact'])for p in r['steps']]==[
        ('r3_v2','sampled_root_results.zip'),('hcsn_sampling','hcsn_sampling_results.zip')],'two entries')
    for t in r['steps']:
        need(t['exit_code']==0 and t['timed_out'] is False and not t['missing_expected_files'],'entry status')
    archives={k:dict(bytes=v['size'],sha256=v['sha256'])for k,v in r['artifacts'].items()}
    need(len(archives)==4 and archives==s['hcsn_readback']['archives']
         and archives['sampled_root_results.zip']['sha256']==s['root_manifest']['colab_bundle_sha256'],
         'archive declarations')
    need(r['scientific_source_sha256']['r3/cloud_runner.py']==s['root_manifest']['frozen_runner']['sha256'],
         'frozen R3 runner reference')
    return dict(provider=r['provider'],jobs=1,execution_phases=[p['name']for p in r['steps']],
                exit_codes=[0,0],archive_digests_crosschecked=4,archive_payloads_reopened=0,
                independent_cloud_replays=0,production=False)


def hcsn(s,raw):
    q=json.loads(raw[S+'QUALIFICATION.json'])
    brief=json.loads(raw[S+'qualification_stdout.log'])
    c=s['hcsn_readback']
    src={k:select(v,'sha256','bytes') for k,v in s['dependency_map'].items()}
    src.update({S+n:s['metadata'][S+n] for n in ('model.py','qualify.py')})
    need(len(c['source_identity'])==5 and {x['path']:select(x,'sha256','bytes')for x in c['source_identity']}==src
         and all(x['cloud_bytes_equal_local'] is True for x in c['source_identity']), 'five source identities')
    linked={n:v['sha256'] for n,v in src.items()}
    need(q['source_sha256']==linked and
         {'torch_repo/'+k:v for k,v in linked.items()}=={k:v for k,v in s['joint']['scientific_source_sha256'].items()
              if k.startswith('torch_repo/')}, 'source binding')
    need(s['hcsn_static_review']==dict(status='static_review_passed',torch_run=False,
          source={n:linked[S+n]for n in ('model.py','qualify.py')}),'static review boundary')
    need(c['qualified_artifacts']=={n:meta(raw[S+n].encode())for n in
         ('QUALIFICATION.json','qualification_stdout.log','qualification_stderr.log')},'three artifacts')
    step=s['joint']['steps'][1]
    for stream in ('stdout','stderr'):
        need(step[stream+'_sha256']==H(raw[S+'qualification_'+stream+'.log'].encode()), 'stream hash')
    timing=c['timings_seconds']
    need(c['actual_horizons']==[2,4,32] and c['all_passed'] is True and q['runtime']['device']=='cpu' and
         timing['sampling_internal']==q['elapsed_seconds'] and timing['sampling_subprocess']==step['elapsed_seconds']
         and timing['combined_bundle']==s['joint']['qualification_elapsed_seconds'],'same HCSN job')
    grad=q['full_parameter_gradient_checks']
    need([(x['mode'],x['eta'])for x in grad]==[('root_ratio',0.0),('root_ratio',1.0),
         ('root_ratio',1e-8),('partition',1.0)] and all(x['sampled_paths']==388 and
         x['connected_parameter_tensors']==29 and x['observed_modalities']==list(range(4))
         and x['empirical_root_cost_max_error']<=EPS for x in grad),'four finite gradient checks')
    peak=max(x['parameter_gradient_max_error'] for x in grad)
    need(peak==c['max_full_parameter_gradient_error'] and 0<=peak<=EPS, 'gradient bound')
    z=q['exhaustive_horizon2_equivalence']
    need(z['paths_per_context']==21 and z['observed_modalities']==list(range(4)) and
         all(0<=v<=EPS for k,v in z.items()if k.endswith('error')), 'horizon 2')
    update=q['actual_four_step_training_update']
    need(update==c['actual_four_step_update'] and update['objective_mode']=='partition'
         and update['sample_count']==128 and update['fixed_shift']==0
         and update['parameter_tensors']==update['gradient_tensors']==29 and not update['gradient_missing_names']
         and update['parameter_displacement_norm']>0 and update['gradient_norm']>0,'single recorded update')
    need(brief==dict(status='passed',elapsed_seconds=q['elapsed_seconds'],full_parameter_gradient_checks=grad,
                     training_update=update),'qualification stdout')
    y=q['long_horizon']
    need(y['horizon']==32 and y['forced_steps']==[32,7] and y['hidden_label_invariance_requests']==128
         and y['hidden_label_log_law_invariant'] and y['unselected_states_preserved']
         and y['sequential_comparison_max_error']<=EPS and y['sequential_log_law_max_error']<=EPS
         and q['numerical_guards']['risk_neutral_overflow_rejected'] is True,'horizon 32 and guards')
    return dict(runtime=q['runtime'],horizons=c['actual_horizons'],exhaustive_paths_per_observed_modality=21,
                exhaustive_path_context_pairs=84,gradient_checks=4,gradient_max_error=peak,
                sampled_paths_per_check=388,optimizer_updates=1,training_horizon=4,
                training_draws=128,gradient_tensors=29,gradient_norm=update['gradient_norm'],
                displacement_norm=update['parameter_displacement_norm'],
                static_review_ran_torch=False,limitations=q['limitations'])


def qualification(s,raw):
    source={n:s['metadata'][R+n]['sha256']for n in ('experiment.py','sampled_root.py','test_sampled_root.py')}
    need(s['root_review']==dict(returncode=0,source_sha256=source),'review source')
    summary=json.loads(raw[R+'cloud_comparison.json'])
    runner=s['root_manifest']['frozen_runner']['sha256']
    need(summary['source_sha256_equal'] is True and runner==summary['runner_sha256']
         and summary['colab_bundle_sha256']==s['root_manifest']['colab_bundle_sha256'],'same v2')
    tests=[]
    for log in ('tests_local.log','tests_colab.log','independent_review_tests.log'):
        text=raw[R+log]
        rows=re.findall(r'(?m)^(test_\w+) .+ \.\.\. ok$',text)
        need(len(set(rows))==len(rows)==8 and re.search(r'Ran 8 tests in [0-9.]+s\n\nOK\n?$',text),'test summaries')
        tests.append(rows)
    need(tests[0]==tests[1]==tests[2],'the same eight tests')
    data=[]
    for key in ('local','colab'):
        result=raw[R+'results_'+key+'.json']
        need(summary['source_results_sha256']['results_'+key+'.json']==H(result.encode()),'result identity')
        obj=json.loads(result)
        check=json.loads(raw[R+'qualification_'+key+'.json'])
        need(check['protocol']=='sampled-root-cloud-v2' and check['all_passed'] is True
             and check['runner_sha256']==runner and check['source_sha256']==source==obj['sources_sha256'],
             'qualification link')
        need([(row['argv'],row['exit_code'])for row in check['commands']]==[
             (['-m','unittest','-v','test_sampled_root.py'],0),(['experiment.py'],0)], 'entry steps')
        need(summary[key+'_runtime']==obj['runtime'] and obj['source_base_sha']==BASE
             and obj['elapsed_seconds']==summary[key+'_experiment_elapsed_seconds'],'runtime context')
        counts=json.loads(raw[R+'experiment_'+key+'.log'])
        need(counts==dict(elapsed_seconds=obj['elapsed_seconds'],ratio_conditions=15,
             roulette_conditions=3,training_runs=8,result='results.json'),'experiment log')
        if key=='colab':
            need(check['elapsed_seconds']==summary['colab_qualification_elapsed_seconds'],'cloud duration')
        need([(r['horizon'],r['theta'],r['eta']) for r in obj['ratio_conditions']]==[(t,0.4,1.5) for t in (4,64,256)]
             and len(obj['roulette']['conditions'])==3, 'fixed conditions')
        for row in obj['ratio_conditions']:
            need([(x['batch'],x['repeats'],x['fixed_batch_bound_violations'])
                  for x in row['sample_size_conditions']]==[(n,512,0)for n in (1,8,64,512,4096)],'fixed batch grid')
        data.append(obj)
    return data[0],data[1],summary


def walk(a,b,path=''):
    need(type(a) is type(b), 'type drift at '+path)
    if isinstance(a,list):
        need(len(a)==len(b),'length drift at '+path)
        for i,(x,y) in enumerate(zip(a,b,strict=True)):
            yield from walk(x,y,f'{path}[{i}]')
    elif isinstance(a,dict):
        need(a.keys()==b.keys(),'key drift at '+path)
        for key in sorted(a):
            yield from walk(a[key],b[key],path+'.'+key)
    elif type(a) in (float,int):
        need(math.isfinite(a) and math.isfinite(b),'finite numbers')
        yield path,a,b
    else:
        need(a==b,'non-numeric drift at '+path)


def stats(rows):
    changed=[(p,abs(x-y)) for p,x,y in rows if x!=y]
    path,delta=max(changed,key=lambda t:t[1],default=(None,0))
    return dict(numeric_leaves=len(rows),different=len(changed),outside=sum(not near(x,y)for _,x,y in rows),
                max_abs=delta,max_abs_path=path)


def trace(a,b,start):
    pairs=list(zip(a,b,strict=True))
    unequal=[i for i,(x,y)in enumerate(pairs) if x!=y]
    far=[i for i,(x,y)in enumerate(pairs) if not near(x,y)]
    def first(seq):
        if not seq:
            return None
        k=seq[0]
        return dict(index=k,update=k+start,absolute_difference=abs(a[k]-b[k]))
    return dict(length=len(pairs),different=len(unequal),outside=len(far),
                first_different=first(unequal),first_outside=first(far))


def trajectories(a,b,summary):
    def check(u,mode,seed):
        need((u['mode'],u['seed'])==(mode,seed) and u['updates']==60 and u['batch']==2048 and
             u['learning_rate']==0.5 and u['projection']==[-3.0,3.0] and u['initial_theta']==0.4,'aligned runs')
        values=u['exact_loss_trace']
        need(len(values)==61 and len(u['gradient_trace'])==60 and
             u['exact_initial_root_loss']==values[0] and u['exact_final_root_loss']==values[-1]
             and u['exact_loss_improvement']==values[0]-values[-1]
             and u['updates_increasing_exact_loss']==sum(y>x for x,y in zip(values,values[1:])),
             'loss counts, initial and final observations')
    results=[]
    by_env={}
    pairs=[(m,k)for m in MODES for k in SEEDS]
    for (mode,seed),x,y,reported in zip(pairs,a['training']['runs'],b['training']['runs'],
                                      summary['adaptive_training_runs'],strict=True):
        expected=dict(mode=mode,seed=seed)
        for tag,run in (('local',x),('colab',y)):
            check(run,mode,seed)
            expected.update({tag+'_final_theta':run['final_theta'],tag+'_final_root_loss':run['exact_final_root_loss'],
                             tag+'_loss_increase_updates':run['updates_increasing_exact_loss']})
            group=by_env.setdefault(tag,{}).setdefault(mode,dict(final_losses=[],increase_count=0))
            group['final_losses'].append(run['exact_final_root_loss'])
            group['increase_count']+=run['updates_increasing_exact_loss']
        need(wire(reported)==wire(expected),'published summary numbers')
        results.append(dict(**expected, gradient=trace(x['gradient_trace'],y['gradient_trace'],1),
                            loss=trace(x['exact_loss_trace'],y['exact_loss_trace'],0)))
    for groups in by_env.values():
        for v in groups.values():
            v['mean_final_loss']=math.fsum(v['final_losses'])/len(v['final_losses'])
    return results,by_env


def compare(a,b,c):
    # The reported rule omits exactly two top-level metadata fields.
    reduced=lambda data:{k:v for k,v in data.items() if k not in ('runtime','elapsed_seconds')}
    pairs=list(walk(reduced(a),reduced(b)))
    diffs=[dict(path=p,local=x,colab=y,within_2e_12=near(x,y))for p,x,y in pairs if x!=y]
    need(wire(diffs)==wire(c['scientific_field_differences']),'all 712 ordered differences and flags')
    need(c['scientific_fields_exact_equal'] is False and c['all_numeric_differences_within_2e_12'] is False,
         'overall verdict')
    fixed=[r for r in pairs if not r[0].startswith('.training.')]
    training=[r for r in pairs if r[0].startswith('.training.')]
    f,t=stats(fixed),stats(training)
    need(f['different']==224 and f['outside']==0 and t['different']==488 and t['outside']==355,
         'fixed and adaptive counts')
    need(c['fixed_theta_comparison']==dict(different_fields=f['different'],
         maximum_absolute_numeric_difference=f['max_abs'],all_pass_isclose_rtol_atol_2e_12=True)
         and select(c['adaptive_training_comparison'],'different_fields','fields_exceeding_2e_12_test',
         'maximum_absolute_numeric_difference')==dict(different_fields=t['different'],
         fields_exceeding_2e_12_test=t['outside'],maximum_absolute_numeric_difference=t['max_abs']),'published maxima')
    parts={k:stats([r for r in training if k in r[0]])for k in ('gradient_trace','exact_loss_trace')}
    parts['other']=stats([r for r in training if 'gradient_trace' not in r[0] and 'exact_loss_trace' not in r[0]])
    need([g['outside']for g in parts.values()]==[180,169,6],'adaptive attribution')
    by_run,by_mode=trajectories(a,b,c)
    return dict(overall=stats(pairs),fixed=f,adaptive=t,adaptive_detail=parts,trace_rows=by_run,
                summary=by_mode,runtimes=dict(local=a['runtime'],colab=b['runtime']),test_names_count=8,
                recorded_test_run_count=3,unique_seeds=4,absolute_tolerance=EPS,relative_tolerance=EPS,
                method='math.isclose',excluded_top_level=['elapsed_seconds','runtime'],
                ordered_differences_sha256=H(wire(diffs).encode()))


def check(origin=False):
    need(H(read('sources.json'))==SOURCES and H(read('science.xz64'))==ARCHIVE,'archived material')
    src=json.loads(read('sources.json'))
    entries=read_outputs()
    if origin:
        from capture import projection
        need(projection()==(src,entries),'29 original blobs / three dependencies')
    provenance=bind(src,entries)
    receipt=joint(src)
    update=hcsn(src,entries)
    root=compare(*qualification(src,entries))
    return dict(provenance=provenance,shared_execution=receipt,hcsn=update,r3=root,
                independent_outer_tasks_established=0,prospective_multigeneration=False,
                decision='HOLD',model_calls_in_this_check=0)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--source',action='store_true',help='also re-read the original, authorized workspace')
    ap.add_argument('--check',action='store_true')
    args=ap.parse_args()
    report=check(args.source)
    b=json.dumps(report,sort_keys=True,indent=2,allow_nan=False).encode()+b'\n'
    if args.check:
        need(read('verified.json')==b,'summary')
        print('Evidence OK, 712 differences, 355 outside tolerance, HOLD:',H(b))
    else:
        sys.stdout.buffer.write(b)
