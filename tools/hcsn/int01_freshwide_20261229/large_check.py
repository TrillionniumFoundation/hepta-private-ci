"""Check the two larger live fault and recovery runs without substituting smaller model outputs."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from large_job import CASES,OUT,PREVIOUS,cold,fresh,job,need,online,once,package,sha
from large_probe import expected,report
from check_cold import digest,owner,parent,read,receipt_for
from check_online import sources

INDEX={label:'0d8b8430a0b77852693c9a49e9e3c4fea6c622ef5c4c04228116a26f5119a050' for label in CASES}


def recovery(obs,reference,plan,n):
    keys=set()
    offset=n+2
    actual=reference[offset]
    need(actual['generation']==2 and actual['index']==3,'generation')
    row=dict(index=3,input_q24=plan['inputs'][offset],
             **{k:actual[k] for k in ['scores_q24','prediction_q24','before','after']},
             **{k:obs[k][offset] for k in ['latency_micros','observed_memory_bytes','process_peak_bytes']})
    for i,(child,vm) in enumerate(zip(obs['cold'],obs['vm'][2:],strict=True),1):
        evidence=child['evidence']
        saved=child['saved']
        failures=['missing','partial','altered','input']+(['different_scope'] if i==2 else [])
        need((child['code'],child['part'],child['step'],child['rechecked'])==(73,i,3,i+1)
             and child['reads']==len(failures) and child['failures']==failures,'owner exit')
        need(evidence['tag']==('exit' if i==1 else 'projection')
             and evidence['wire']==vm['wire'] and digest(evidence['anchor'])==vm['before']
             and digest(child['before'])!=vm['before'],'pending and fresh reply')
        if i==2:
            need(child['before']==obs['vm'][2]['after'],'previous scoped commit')
        need(saved['row']==row and set(saved)=={'row','request','receipt'}
             and sha(job.canonical(saved))==evidence['record'],'saved model output')
        need(receipt_for(saved['request'],plan,row,reference[n]['before'])==saved['receipt'],'V1 receipt')
        keys.update([digest(saved['receipt']),digest(saved['request'])])
    need(len(keys)==4,'scoped reads')
    return sha(job.canonical(row))


def frames(repo,label,batches,obs,n):
    prior=expected(repo,label)
    wanted={k:report(*v) for k,v in prior.items()}
    need(read(OUT/'PREFLIGHT.json')[label]==[dict(part=k[0],step=k[1],wire=v) for k,v in wanted.items()],
         'independent provider')
    covered=set()
    for r in obs['vm']:
        key=(r['part'],r['step'])
        need(key in wanted and key not in covered,'location')
        i,j=key
        packet=batches[2*(n-1)+2*(j-2)+i-1]
        need(r['wire']==wanted[key] and prior[key][1][-512:]==packet and r['wire']['request']==sha(packet[:320]),
             'real provider frames')
        covered.add(key)
    need(covered==set(wanted),'coverage')


def analyze(repo,label,meta,identity):
    size=CASES[label]
    n=online.core.STEPS[size]
    tree=read(OUT/f'{label}_TREE.json')
    prior=read(cold.OUT/f'{label}_TREE.json')
    need(tree['parent_cold']==prior['index_sha256']==PREVIOUS[label] and set(tree['files'])==set(prior['files'])
         and {k for k,v in tree['files'].items() if v!=prior['files'][k]}=={job.LIVE},'Rust driver change')
    issue=once((fresh.HERE/'issue.py').read_text(),'(scale,part,step)==(0,1,3)','(part,step)==(1,3)')
    need(meta['identity']==sha(job.canonical(identity)) and meta['driver']==identity['files']['service.py']
         and meta['issue']=={'issue.py':sha(issue.encode()),
                            'provider.py':sha((repo/'tools/hcsn/int01_handoff_20261229/provider.py').read_bytes())},
         'fresh service')
    with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
        obs,plan,result=parent.observed(repo,label)
    baseline,original,_=parent.observed(repo,label)
    need(obs['event_root']==baseline['event_root'] and plan==original
         and set(obs)==set(baseline)|{'vm','cold','online'},'model plan')
    for k in ['service','library_source','export','artifact','ordered_decisions']:
        need(obs['native'][k]==baseline['native'][k],k)
    ref=parent.reference(label,plan,obs)
    rows,updates=parent.decode(obs,ref,n)
    previous,old_updates=parent.decode(baseline,ref,n)
    need(updates==old_updates and rows[:2*n]==previous[:2*n],'physical trace')
    abi=list(parent.abi_rows(size,updates,steps=n))
    parent.audit_schedule(baseline['native'],abi)
    parent.validate_preflight(label,abi,parent.ablate(rows))
    payload=b''.join(job.canonical(r)+b'\n' for r in abi)
    batches=owner.batch(abi)
    frames(repo,label,batches,obs,n)
    binding=recovery(obs,ref,plan,n)
    # The earlier verifier's True selects the full 15-exit fault sequence, now applied at both sizes.
    denied,reopens=owner.retries(rows,obs['vm'],True)
    extra=((3,1),(3,2))
    native=owner.transcript(obs['native'],batches,n,True,reopens+5,extra)
    seq=owner.schedule(n,True,extra)
    actual=dict(obs['online'])
    vm=actual.pop('measured_vm_ns')
    scalar=actual.pop('measured_native_ns')
    baseline=read(online.OUT/'PREFLIGHT.json')[label]['report']
    need(type(vm)==type(scalar)==int and min(vm,scalar)>0 and len(set(v[:320] for v in batches))==len(batches),
         'first-use identity')
    need(actual==dict(baseline,new_batches=[i for i,t in enumerate(seq) if t>=128],
                      calls=len(seq)*8,transcript=native['transcript'])
         and actual['identity']==meta['identity'] and actual['driver']==meta['driver']
         and actual['vm_calls']==len(abi) and actual['decision_transcript']==sha(b''.join(batches)),
         'live interpreter')
    costs=parent.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes',
                                        'process_peak_bytes')],2*n,size)
    result.update(size=size,forwards=2*n,commits=14*n,readbacks=14*n,replays=14*n,
                  worker=costs,source_record=binding,abi=sha(payload),native=native,
                  measured_vm_ns=vm,measured_native_ns=scalar,vm_calls=len(abi),vm_steps=actual['steps'],
                  selected_successes=len(obs['vm']),main_rejected=denied,main_actual_exits=15,
                  main_altered=denied-15,owner_exits=2,recovered_from_files=2,negative_readbacks=9,
                  exiting_owner_rejections=2,exiting_owner_actual_exits=1,exiting_owner_altered=1,
                  provider_children_main=19,provider_children_exiting_owner=17)
    return result,payload


def verify(repo,old=None,later=None,assets=None,library=None,compiler=None):
    manifest=read(OUT/'JOBS.json')
    need(set(manifest)==set(CASES),'both sizes')
    identity=sources(repo)
    results={}
    payload=(parent.PARENT/'LONG_ABI.jsonl').read_bytes()
    for label,size in CASES.items():
        if any(x is not None for x in (old,later,assets,library,compiler)):
            need(old and later and assets and library and compiler,'roots')
            tree,fact,_=package(repo,old,later,assets,library,compiler,size)
            need(tree==read(OUT/f'{label}_TREE.json') and fact==manifest[label],'script')
        results[label],data=analyze(repo,label,manifest[label],identity)
        payload+=data
    need(payload==(parent.OUT/'ABI.jsonl').read_bytes(),'original joint ABI')
    fields=['forwards','commits','readbacks','replays','vm_calls','vm_steps','selected_successes','main_rejected',
            'main_actual_exits','main_altered','owner_exits','recovered_from_files','negative_readbacks',
            'exiting_owner_rejections','exiting_owner_actual_exits','exiting_owner_altered',
            'provider_children_main','provider_children_exiting_owner']
    total={k:sum(r[k] for r in results.values()) for k in fields}
    total['native_calls']=sum(r['native']['calls'] for r in results.values())
    return dict(runs=results,total=total,joint_abi_with_smaller=sha(payload),stored_vm_frames_supplied=False,
                production=False,power_loss=False,trained=False,worker_restart=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library','compiler'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library,a.compiler),indent=2))
