"""After-only, exact comparison of retained V92 and V91 original results."""
import gzip,hashlib,io,json,math,os,resource,signal,stat,struct,sys,tarfile,time
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
START,CPU=time.monotonic(),time.process_time()
resource.setrlimit(resource.RLIMIT_CPU,(20,21))
resource.setrlimit(resource.RLIMIT_AS,(256*1024**2,256*1024**2))
resource.setrlimit(resource.RLIMIT_FSIZE,(4*1024**2,4*1024**2))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(30)
sys.set_int_max_str_digits(200000)
os.umask(0o077)
OUT=Path('/tmp/wsp601614-v92-retained-comparison-20261220')
ARCHIVE=Path('/tmp/wsp601614-v92-rn32-margin-originals-20261220.tar.gz')
APIN={'bytes':4220764,'sha256':'7068969e01ff5ac940b7253d2bb2f3b29e16fe79cfc8c82fa7aaa853b842ca1d'}
NEW='target012_quantization_guard_RN32'
OLD='target_012'
ADAM='adam_anchor_occupancy_r0.0001_lr0.001_s1000_a0.25'
NAIVE='target012_q147_RN32_read_f64'
READS=[]
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def scalar(v):return {'exact':str(v),'display':float(v)}
def save(name,value):
    raw=value if isinstance(value,bytes) else (json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    assert len(raw)<=4*1024**2 and Path(name).name==name
    with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return {'file':name,**pin(raw)}
def read(path,identity,cap=8*1024**2):
    path=Path(path);a=path.lstat()
    assert stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size<=cap
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:raw=f.read(cap+1)
    b=path.lstat()
    assert all(getattr(a,k)==getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))
    assert pin(raw)=={k:identity[k] for k in ('bytes','sha256')},str(path)
    READS.append({'path':str(path),**pin(raw)})
    return raw
def decoded(raw):return json.loads(gzip.decompress(raw) if raw[:2]==b'\x1f\x8b' else raw)
def pmf(v):
    p={F(a['payoff']):F(a['mass']) for a in v['pmf']}
    assert len(p)==len(v['pmf']) and sum(p.values(),F(0))==1
    assert all(m>=0 for m in p.values())
    assert sum((r*m for r,m in p.items()),F(0))==F(v['value'])
    return p
def qvalues(model):
    n=model['network']
    assert len(n['w2'])==len(n['b2'])==4 and all(len(r)==48 for r in n['w2'])
    return [float(x) for j in range(3) for x in [*n['w2'][j],n['b2'][j]]]
def qbytes(model):return struct.pack('<147d',*qvalues(model))
def protected(model):
    x=json.loads(json.dumps(model))
    for i in range(3):x['network']['w2'][i]=None;x['network']['b2'][i]=None
    return x
def diffs(a,b):
    assert len(a)==len(b)==147
    d=[F(x)-F(y) for x,y in zip(a,b)]
    return {'word_changes':sum(struct.pack('<d',x)!=struct.pack('<d',y) for x,y in zip(a,b)),
            'numerical_changes':sum(v!=0 for v in d),'L2_squared':scalar(sum((v*v for v in d),F(0))),
            'Linf':scalar(max(map(abs,d)))}
OUT.mkdir(mode=0o700,exist_ok=False)
SOURCE=sys.orig_argv[sys.orig_argv.index('-c')+1].encode()
save('analyze_retained_v1.py',SOURCE)
report={'schema':'wsp-v92-exact-retained-comparison-v1','completed':False,'source':pin(SOURCE),
        'new_Actor_or_solver_or_DP_calls':0,'new_worlds':0,'independent_confirmation':False,
        'scope':'exact retained records only; no inference or new policy selection'}
try:
    raw=read(ARCHIVE,APIN)
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:gz') as t:
        members=t.getmembers()
        assert len(members)==222 and len({m.name for m in members})==222
        assert all(m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts and m.size<=4*1024**2 for m in members)
        assert sum(m.size for m in members)<=16*1024**2
        blobs={m.name:t.extractfile(m).read() for m in members}
    manifest=decoded(blobs['COLLECTION_MANIFEST.json'])
    assert set(blobs)==set(manifest['files'])|{'COLLECTION_MANIFEST.json'}
    for n,p in manifest['files'].items():assert pin(blobs[n])==p,n
    assert manifest['model_calls']==manifest['solver_calls']==0 and manifest['source_outputs_unchanged']
    report['original_archive']={**APIN,'original_files':len(manifest['files']),'all_original_bytes_verified':True}
    ev=decoded(blobs['evaluation/RESULT.json']);sol=decoded(blobs['solve/RESULT.json'])
    assert ev['completed'] and ev['eligible'] and ev['classification']=='DEVELOPMENT_QUALITY_PASSED'
    cfg=decoded(blobs['evaluation/CONFIGURATION.json'])
    assert pin(blobs['evaluation/CONFIGURATION.json'])=={'bytes':4430,'sha256':'504507b3284b98b0078d7bcca470ab3bf0111e2b96212a6a8556b9479542bb7a'}
    d=decoded(read(Path(cfg['dataset_root'])/cfg['dataset']['file'],cfg['dataset']))
    pr=Path(cfg['precision_output_root'])
    oldresult=decoded(read(pr/'RESULT.json',cfg['precision_result']))
    priorpins=oldresult['artifacts_before_result']
    oldactname='actions/target012_original_f64.u8'
    oldacts=read(pr/oldactname,priorpins[oldactname])
    oldmodelname='checkpoints/source_target012.original.json.gz'
    oldmodel=decoded(read(pr/oldmodelname,priorpins[oldmodelname]))
    naive_model_name='checkpoints/target012_q147_RN32_read_f64.json.gz'
    naive_model=decoded(read(pr/naive_model_name,priorpins[naive_model_name]))
    newacts=blobs['evaluation/ACTUAL_CANDIDATE_ACTIONS.u8']
    assert len(oldacts)==len(newacts)==76984
    assert newacts==blobs['solve/CACHED_ACTIONS.u8']
    rows=[];lawcounts={l:Counter() for l in ('learned','independent')};offset=0
    for case in d['cases']:
        name=case['name'];n=case['states'];start=case['start'];assert start==offset
        row=decoded(blobs['evaluation/worlds/'+name+'.json.gz'])
        priorname='worlds/'+name+'.json.gz'
        oldrow=decoded(read(pr/priorname,priorpins[priorname]))
        assert row['states']==oldrow['states']==n and row['name']==oldrow['name']==name
        aa,bb=newacts[start:start+n],oldacts[start:start+n]
        assert pin(aa)==row['candidate_actions'] and pin(bb)==oldrow['action_pins']['target012_original_f64']
        r={'name':name,'states':n,'action_differences_vs_old_F64':sum(a!=b for a,b in zip(aa,bb)),
           'old_root_action':bb[0],'new_root_action':aa[0],'laws':{}}
        for law in lawcounts:
            vs=row['laws'][law]
            assert vs[OLD]==oldrow['laws'][law]['target012_original_f64']
            newpmf,oldpmf=pmf(vs[NEW]),pmf(vs[OLD])
            result={'PMF_exactly_equal_old_F64':newpmf==oldpmf,'calls_exactly_equal_old_F64':F(vs[NEW]['calls'])==F(vs[OLD]['calls']),
                    'mean_delta_vs_old_F64':scalar(F(vs[NEW]['value'])-F(vs[OLD]['value'])),
                    'mean_delta_vs_E6':scalar(F(vs[NEW]['value'])-F(vs['e6']['value'])),
                    'CVaR95_delta_vs_E6':scalar(F(vs[NEW]['cvar95'])-F(vs['e6']['cvar95']))}
            assert F(vs[NEW]['cvar95'])==F(vs[OLD]['cvar95']) if newpmf==oldpmf else True
            lawcounts[law]['worlds']+=1
            lawcounts[law]['PMF_equal']+=result['PMF_exactly_equal_old_F64']
            lawcounts[law]['calls_equal']+=result['calls_exactly_equal_old_F64']
            delta=F(vs[NEW]['value'])-F(vs['e6']['value'])
            lawcounts[law]['mean_improved_vs_E6' if delta>0 else 'mean_regressed_vs_E6' if delta<0 else 'mean_equal_vs_E6']+=1
            lawcounts[law]['per_world_CVaR_increased_vs_E6']+=F(vs[NEW]['cvar95'])>F(vs['e6']['cvar95'])
            r['laws'][law]=result
        rows.append(r);offset+=n
    assert len(rows)==177 and offset==76984
    report['per_world']=save('PER_WORLD_COMPARISON.json',rows)
    report['per_law_counts']={k:dict(v) for k,v in lawcounts.items()}
    report['policy_comparison']={'states':76984,'changed_actions_vs_old_F64':sum(a!=b for a,b in zip(newacts,oldacts)),
        'worlds_with_changed_actions':sum(r['action_differences_vs_old_F64']>0 for r in rows),
        'changed_root_actions':sum(r['old_root_action']!=r['new_root_action'] for r in rows),
        'reachability_not_computed':True,'equal_root_PMF_does_not_prove_same_policy':True}
    models={n:decoded(blobs['solve/checkpoints/'+f]) for n,f in {'parent':'E6.original.json.gz','new_raw':'raw_F64_model.json.gz','new_RN32':'RN32_read_F64_model.json.gz'}.items()}
    models['old_F64']=oldmodel;models['old_naive_RN32']=naive_model
    assert all(protected(m)==protected(models['parent']) for m in models.values())
    assert qbytes(models['new_RN32'])==blobs['solve/checkpoints/Q147.f64le']
    qs={k:qvalues(v) for k,v in models.items()}
    report['parameters']={'Q147_only':True,'protected_4177_network_words_and_all_other_model_fields_unchanged':True,
        'new_RN32_vs_original_E6':diffs(qs['new_RN32'],qs['parent']),
        'new_RN32_vs_old_F64':diffs(qs['new_RN32'],qs['old_F64']),
        'new_RN32_vs_old_naive_RN32':diffs(qs['new_RN32'],qs['old_naive_RN32']),
        'new_RN32_vs_new_raw':diffs(qs['new_RN32'],qs['new_raw'])}
    stats=decoded(blobs['evaluation/ALL_COMPARISONS.json.gz'])
    frontiers={}
    for law,allstats in stats.items():
        vals={name:{k:F(v['exact']) for k,v in data.items()} for name,data in allstats['endpoints'].items()}
        v=vals[NEW];data={}
        for base in ('e6',OLD,NAIVE,ADAM,'direct_anchor_occupancy_r0.0001_a0.25'):
            b=vals[base]
            dm=v['mean']-b['mean'];risk=b['pooled_CVaR95_loss']-v['pooled_CVaR95_loss'];calls=b['calls']-v['calls']
            item={'delta_U_definition':'mean_delta + kappa * risk_reduction + c * calls_reduction',
                  'mean_delta':scalar(dm),'risk_reduction':scalar(risk),'calls_reduction':scalar(calls),
                  'dominates_for_all_nonnegative_kappa_c':dm>=0 and risk>=0 and calls>=0 and any(x>0 for x in (dm,risk,calls))}
            if calls>0:item['c_threshold_at_given_kappa']={'intercept':scalar(-dm/calls),'slope':scalar(-risk/calls),'condition':'c >= intercept + slope * kappa; equality is a tie'}
            if risk>0:item['kappa_threshold_at_c_zero']=scalar(-dm/risk)
            data[base]=item
        frontiers[law]=data
    report['NDU_frontiers']=save('NDU_FRONTIERS.json',frontiers)
    report['aggregate_rounded_display']=ev['comparison_display']
    report['prior_information_and_compute_not_matched_Adam']=True
    sf,ef=decoded(blobs['solve/FINALIZATION.json']),decoded(blobs['evaluation/FINALIZATION.json'])
    report['marginal_actual_costs']={'solve_process_CPU':sf['whole_process_CPU_seconds'],'evaluation_process_CPU':ef['whole_process_CPU_seconds'],
        'sum_process_CPU':sf['whole_process_CPU_seconds']+ef['whole_process_CPU_seconds'],
        'solve_wall':sf['wall_seconds_from_program_start'],'evaluation_wall':ef['wall_seconds_from_program_start'],
        'excludes_prior_data_parent_teacher_development_and_planning':True}
    report['input_reads']=save('INPUT_READS.json',READS)
    report.update(completed=True,CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START,
                  peak_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
except BaseException as error:
    report.update(error=repr(error),CPU_seconds=time.process_time()-CPU,wall_seconds=time.monotonic()-START)
res=save('RESULT.json',report)
print(json.dumps({'completed':report['completed'],'result':res,'output':str(OUT),
    'policy_comparison':report.get('policy_comparison'),'per_law_counts':report.get('per_law_counts'),
    'CPU_seconds':report['CPU_seconds'],'wall_seconds':report['wall_seconds'],'new_Actor_or_solver_or_DP_calls':0},sort_keys=True),flush=True)
signal.alarm(0)
raise SystemExit(0 if report['completed'] else 2)
