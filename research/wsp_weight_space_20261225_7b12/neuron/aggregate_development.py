"""Require all44 arms before original Actor/PMF gates and model selection."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[key]='1'
import argparse,copy,gzip,hashlib,io,json,resource,signal,sys,time,traceback,zipfile
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import io_tools as c
HERE=Path(__file__).resolve().parent
RESTORED=HERE.parent/'root/transfer/qp_originals'

def protocol_pair():
    paths=[HERE/'cloud_development44_v3/DEVELOPMENT44_PROTOCOL.json',HERE/'cloud_development44_v4/DEVELOPMENT44_PROTOCOL.json']
    p3,p4=[c.load(path) for path in paths]
    additions={'inherited_completed_shard0','failed_predecessor_shard1','ast_serialization_contract'}
    assert set(p4)==set(p3)|additions
    assert all(p3[k]==p4[k] for k in p3 if k not in ('execution_revision','code_pins'))
    assert [name for name in p3['code_pins'] if p3['code_pins'][name]!=p4['code_pins'][name]]==['cloud_features.py']
    assert p4['execution_revision']['number']==4
    assert p4['execution_revision']['previous_protocol_sha256']==c.pin(c.read(paths[0]))['sha256']
    c.read(HERE/'AST_SERIALIZATION_COMPATIBILITY_V4.json')
    return paths,[p3,p4]

def shard_records(paths,protocols):
    records={};receipts=[]
    for shard,path in enumerate(paths):
        protocol=protocols[shard]
        with zipfile.ZipFile(path) as z:
            names=z.namelist();assert len(names)==len(set(names))
            assert sum(x.file_size for x in z.infolist())<=32*1024**2
            assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
            manifest=json.loads(z.read('MANIFEST.json'))
            assert set(manifest)==set(names)-{'MANIFEST.json'}
            for name,identity in manifest.items():assert c.pin(z.read(name))==identity
            summary=json.loads(z.read('SUMMARY.json'));p=json.loads(z.read('PROTOCOL.json'))
            arms=protocol['arms'][:24] if shard==0 else protocol['arms'][24:]
            expected=dict(protocol,shard=shard,arms=arms,shard_expected_arms=len(arms))
            assert p==expected and summary['protocol_sha256']==c.pin(c.encoded(p))['sha256']
            assert summary['completed'] is True,'provider success is not scientific success'
            assert summary['feature_qualification']['completed']
            assert summary['feature_qualification']['array_pins']==protocol['array_pins']
            assert [x['id'] for x in summary['attempts']]==[x['id'] for x in arms]
            for arm,row in zip(arms,summary['attempts']):
                assert arm['id'] not in records
                raw=z.read(row['result']['file']);assert c.pin(raw)=={k:row['result'][k] for k in ('bytes','sha256')}
                result=json.loads(raw)
                assert result['configuration']==arm['configuration'] and result['target']==arm['target_id']
                assert result['completed'] and result['new_worlds']==0 and result['confirmation_worlds_read']==0
                theta=z.read(result['theta147']['file']);action=z.read(result['actions']['file'])
                assert c.pin(theta)=={k:result['theta147'][k] for k in ('bytes','sha256')}
                assert c.pin(action)=={k:result['actions'][k] for k in ('bytes','sha256')}
                assert len(theta)==1176 and len(action)==76984
                records[arm['id']]=dict(result=result,theta=theta,actions=action)
            receipts.append(summary)
    assert len(records)==44 and set(records)=={x['id'] for x in protocols[0]['arms']}
    assert c.pin(c.read(paths[0]))==protocols[1]['inherited_completed_shard0']['result']
    return records,receipts

def exact_interval(value):
    scale=10**18
    return [str(F(value.numerator*scale//value.denominator,scale)),str(F(-((-value.numerator*scale)//value.denominator),scale))]

def freeze(paths):
    import numpy as np
    protocol_paths,protocols=protocol_pair()
    shard_records(paths,protocols)
    files=[HERE/'aggregate_development.py',HERE/'io_tools.py',HERE/'development_data.py',HERE/'AST_SERIALIZATION_COMPATIBILITY_V4.json']
    files+=list((HERE/'reference/evaluation').glob('*.py'))
    files+=list((RESTORED/'materials/evaluator').glob('*.py'))
    files+=[RESTORED/'materials/fresh_interfaces_4304.py',RESTORED/'materials/source_closure/SOURCE_IDENTITY.json']
    identity=c.load(RESTORED/'materials/source_closure/SOURCE_IDENTITY.json')
    files += [RESTORED/'materials/source_closure'/name for name in identity['files']]
    p=dict(schema='hepta-matched-development44-evaluation-v1',
        development_protocols=[dict(file=str(path),**c.pin(c.read(path))) for path in protocol_paths],
        shards=[dict(file=str(Path(path).resolve()),**c.pin(c.read(path))) for path in paths],
        external_execution_receipts=[dict(file=str(path),**c.pin(c.read(path))) for path in
            (HERE.parent/'root/runs/adam_shard0_v3/EXECUTION_RESULT.json',
             HERE.parent/'root/runs/adam_shard1_v4/EXECUTION_RESULT.json',
             HERE.parent/'root/runs/adam_shard1_colab_v3/SUMMARY.json',
             HERE.parent/'root/runs/adam_shard1_colab_v4/SCIENTIFIC_NOT_SUBMITTED_RECEIPT.json')],
        code_and_original_sources={str(path):c.pin(c.read(path)) for path in files},
        parent_model=dict(file=str(HERE/'inputs/e6.json.gz'),**c.pin(c.read(HERE/'inputs/e6.json.gz'))),
        comparison_models={name:dict(file=str(HERE/'inputs'/(name+'.json.gz')),**c.pin(c.read(HERE/'inputs'/(name+'.json.gz'))))
                           for name in ('e6','target012','adam_old','r3')},
        original_QP_inputs=dict(file=str(HERE/'development_inputs_v1/DATASET.json'),**c.pin(c.read(HERE/'development_inputs_v1/DATASET.json'))),
        output_root=str(HERE/'matched_development_evaluation_v1'),
        runtime=dict(python=sys.version,numpy=np.__version__),
        budget=dict(CPU_seconds=900,wall_seconds=1200,single_core=True,AS_bytes=2*1024**3),
        criteria='same frozen44 development selection; all44 required before originalActor; no posthoc threshold change',
        no_new_worlds=True,production_adoption=False)
    receipt=c.save(HERE,'MATCHED_EVALUATION_PROTOCOL.json',p)
    print(c.encoded(receipt).decode(),end='')

def run(path,digest):
    p=c.load(path);assert c.pin(c.read(path))['sha256']==digest
    for name,identity in p['code_and_original_sources'].items():c.read(name,identity)
    for identity in p['shards']:c.read(identity['file'],identity)
    for identity in p['external_execution_receipts']:c.read(identity['file'],identity)
    root=Path(p['output_root']);root.mkdir(exist_ok=False)
    started,cpu=time.monotonic(),time.process_time();counts=Counter()
    result=dict(schema='hepta-matched-development44-evaluation-result-v1',completed=False,
        protocol=c.pin(c.read(path)),new_worlds=0,entropy_calls=0,parameter_updates_by_evaluator=0)
    c.save(root,'START.json',p)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(880,900));resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    def expired(*args):raise TimeoutError('frozen fullActor/PMF evaluator budget')
    signal.signal(signal.SIGALRM,expired);signal.signal(signal.SIGXCPU,expired);signal.alarm(1200)
    try:
        import numpy as np
        assert p['runtime']==dict(python=sys.version,numpy=np.__version__)
        protocols=[c.load(identity['file'],identity) for identity in p['development_protocols']]
        protocol=protocols[0]
        attempts,shard_cost=shard_records([x['file'] for x in p['shards']],protocols)
        result['all44_verified']=True;result['shard_cost_receipts']=shard_cost
        models={name:c.load(v['file'],v) for name,v in p['comparison_models'].items()};norms={}
        parent=models['e6'];w=np.asarray(parent['network']['w2']);b=np.asarray(parent['network']['b2'])
        theta0=np.column_stack((w[:3],b[:3]))
        family={}
        for name,item in attempts.items():
            theta=np.frombuffer(item['theta'],dtype='<f8').reshape(3,49)
            assert np.isfinite(theta).all()
            model=copy.deepcopy(parent);model['network']['w2'][:3]=theta[:,:48].tolist();model['network']['b2'][:3]=theta[:,48].tolist()
            norm2=sum(((F(float(x))-F(float(y)))**2 for x,y in zip(theta.flat,theta0.flat)),F(0));norms[name]=norm2
            family[name]=dict(checkpoint=c.save(root,'models/'+name+'.json.gz',model),
                              cached_gate=item['result']['gate'],norm_squared_exact=str(norm2))
            if item['result']['gate']['passed']:
                assert norm2<=F(protocol['radius_exact'])**2
                models[name]=model
        c.save(root,'ALL44_MODELS_BEFORE_ACTOR.json',family)
        result['cached_qualified_arms']=[name for name in attempts if name in models]
        d=c.load(p['original_QP_inputs']['file'],p['original_QP_inputs'])
        cases=[dict(case,world=dict(case['world'],file=str(HERE/'development_inputs_v1'/case['world']['file']))) for case in d['cases']]
        evaluations=evaluate_family(models,cases,root,counts,np)
        c.save(root,'ALL_EVALUATIONS.json',evaluations)
        statistics=analyze(root,evaluations,attempts,norms,protocol)
        result['statistics']=c.save(root,'SELECTION_RESULT.json',statistics)
        selected=statistics['selected']
        result['selected_model']=c.save(root,'SELECTED_ADAM.json.gz',models[selected])
        result['selected']=selected;result['completed']=True
    except BaseException as error:
        result.update(error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(counts=dict(counts),CPU_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        c.save(root,'RESULT.json',result)
    print(c.encoded({k:result[k] for k in ('completed','CPU_seconds','wall_seconds','counts')}).decode(),end='')
    return 0 if result['completed'] else 1

def evaluate_family(models,cases,root,counts,np):
    sys.path.insert(0,str(HERE/'reference/evaluation'))
    sys.path.insert(0,str(RESTORED/'materials/evaluator'))
    import prospective_worker
    wrapper=c.module(RESTORED/'materials/fresh_interfaces_4304.py','original_matched_evaluation_interfaces')
    I=wrapper.load_interfaces(np,RESTORED/'materials/source_closure')
    return prospective_worker.evaluate(I,models,cases,root,counts,np,{})

def analyze(root,evaluations,attempts,norms,protocol):
    import bootstrap_pmf
    rows=[c.load(root/x['file'],x) for x in evaluations]
    names=list(rows[0]['laws']['learned']);table={};exact_gains={};gates={}
    dataset=c.load(HERE/'development_inputs_v1/DATASET.json')
    frozen=c.load(RESTORED/'runs/qp_constraint_freeze_v2/TARGETS_V2.json')
    targets={x['id']:x for x in frozen['targets']}
    world_rows={row['name']:row for row in rows}
    bad={law:__import__('numpy').frombuffer(gzip.decompress(c.read(HERE/'development_inputs_v1'/('inputs/BAD_'+law+'.u8.gz'))),dtype='u1').reshape(76984,6) for law in ('learned','independent')}
    for name in attempts:
        if name not in names:continue
        actions=b''.join(bytes.fromhex(row['actions'][name]['hex']) for row in rows)
        gates[name]=dict(full_Actor_cached_actions_match=actions==attempts[name]['actions'],
            bad_counts={law:sum(int(mask[i,a]) for i,a in enumerate(actions)) for law,mask in bad.items()})
        target=targets[attempts[name]['result']['target']]
        gates[name]['designated_root_action_matches']=actions[target['root_index']]==target['target']
        gates[name]['designated_root_bound']={law:F(world_rows[target['name']]['laws'][law][name]['gain'])>=F(adv)
                                           for law,adv in target['exact_advantages'].items()}
    for law in ('learned','independent'):
        table[law]={}
        pmfs={name:[{F(x['payoff']):F(x['mass']) for x in row['laws'][law][name]['pmf']} for row in rows] for name in names if name in rows[0]['laws'][law]}
        risks={name:bootstrap_pmf.exact_tail(values,[1]*len(values)) for name,values in pmfs.items()}
        for name in pmfs:
            data=[row['laws'][law][name] for row in rows];base=[row['laws'][law]['e6'] for row in rows]
            gains=[F(x['value'])-F(b['value']) for x,b in zip(data,base)]
            mean=sum((F(x['value']) for x in data),F(0))/len(data)
            calls=sum((F(x['calls']) for x in data),F(0))/len(data)
            dm=sum(gains,F(0))/len(data);dr=risks[name]-risks['e6']
            dc=sum((F(x['calls'])-F(b['calls']) for x,b in zip(data,base)),F(0))/len(data)
            exact_gains.setdefault(name,{})[law]=dm
            table[law][name]=dict(mean=exact_interval(mean),calls=exact_interval(calls),pooled_CVaR95=exact_interval(risks[name]),
                delta_mean=exact_interval(dm),delta_calls=exact_interval(dc),delta_pooled_CVaR95=exact_interval(dr),
                research_NDU_delta=exact_interval(dm-F(1,4)*dr-F(1,100)*dc),
                positive_roots=sum(x>0 for x in gains),zero_roots=sum(x==0 for x in gains),negative_roots=sum(x<0 for x in gains),
                per_root_risk_increases=sum(F(x['cvar95'])>F(b['cvar95']) for x,b in zip(data,base)),
                pooled_hard_gate=dm>0 and dr<=0 and dc<=0)
    eligible=[name for name in gates if gates[name]['full_Actor_cached_actions_match'] and not any(gates[name]['bad_counts'].values())
        and gates[name]['designated_root_action_matches'] and all(gates[name]['designated_root_bound'].values())
        and all(table[law][name]['pooled_hard_gate'] for law in table)]
    selected=min(eligible,key=lambda name:(-min(exact_gains[name].values()),norms[name],name)) if eligible else 'e6'
    return dict(schema='hepta-matched-adam-development44-selection-v1',completed=True,full_Actor_gates=gates,
        metrics=table,eligible=eligible,selected=selected,new_worlds=0,confirmation_claim=False,
        production_adoption=False,selection_rule=protocol['selection'],reference_policies_privileged=True)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--freeze',action='store_true');ap.add_argument('--shards',nargs=2,type=Path)
    ap.add_argument('--protocol',type=Path);ap.add_argument('--sha256');args=ap.parse_args()
    if args.freeze:freeze(args.shards)
    else:raise SystemExit(run(args.protocol,args.sha256))
