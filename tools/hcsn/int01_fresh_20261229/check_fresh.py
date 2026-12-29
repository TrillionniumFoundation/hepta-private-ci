"""Independently join sampled live failures to real CPU outputs and actual typed owner recovery."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from fresh_job import OUT,PREVIOUS,SCALE,cold,job,need,online,package,sha
from preflight_fresh import expected,report
import check_cold
import check_online
from check_cold import owner,parent,read

INDEX={'SMALL':'503b7b462cd745a3605016eddd060fab707849312fe3b590ee6b41471724ead6'}


def live_captures(repo,obs,batches,n):
    prior=expected(repo)
    wanted={k:report(*v) for k,v in prior.items()}
    need(read(OUT/'PREFLIGHT.json')==[dict(part=k[0],step=k[1],wire=v) for k,v in wanted.items()],
         'detached provider run')
    seen=set()
    for row in obs['vm']:
        key=(row['part'],row['step'])
        need(key in prior and key not in seen,'unique new provider request')
        i,step=key
        packet=batches[2*(n-1)+2*(step-2)+i-1]
        need(row['wire']==wanted[key] and row['wire']['request']==sha(packet[:320])
             and prior[key][1][-512:]==packet,'live request, diagnostics and full response stream')
        seen.add(key)
    need(seen==set(prior),'full coverage')
    for child in obs['cold']:
        key=(child['part'],child['step'])
        need(key in seen and child['evidence']['wire']==wanted[key],'separate owner process replay')


def coupled(meta,obs,batches,schedule):
    actual=dict(obs['online'])
    vm=actual.pop('measured_vm_ns')
    scalar=actual.pop('measured_native_ns')
    need(type(vm)==type(scalar)==int and min(vm,scalar)>0,'CPU measurement')
    first=[i for i,t in enumerate(schedule) if t>=128]
    baseline=read(online.OUT/'PREFLIGHT.json')['SMALL']['report']
    need(len(set(b[:320] for b in batches))==len(batches)==60,'decision input count')
    need(actual==dict(baseline,new_batches=first,calls=8*len(schedule),transcript=obs['native']['transcript'])
         and actual['identity']==meta['identity'] and actual['driver']==meta['driver']
         and actual['vm_calls']==480 and actual['decision_transcript']==sha(b''.join(batches)),
         'same-process interpreter and native')
    return dict(measured_vm_ns=vm,measured_native_ns=scalar,vm_calls=actual['vm_calls'],vm_steps=actual['steps'])


def verify(repo,old=None,later=None,assets=None,library=None,compiler=None):
    label='SMALL'
    meta=read(OUT/'JOBS.json')[label]
    tree=read(OUT/'SMALL_TREE.json')
    previous=read(cold.OUT/'SMALL_TREE.json')
    need(tree['parent_cold']==previous['index_sha256']==PREVIOUS[label]
         and set(tree['files'])==set(previous['files'])
         and {k for k,v in tree['files'].items() if v!=previous['files'][k]}=={job.LIVE},'only Rust test driver')
    if any(x is not None for x in (old,later,assets,library,compiler)):
        need(old and later and assets and library and compiler,'all roots')
        got,fact,_=package(repo,old,later,assets,library,compiler)
        need(got==tree and fact==meta,'script and source')
    identity=check_online.sources(repo)
    need(meta['identity']==sha(job.canonical(identity)) and meta['driver']==identity['files']['service.py']
         and meta['issue']=={'provider.py':sha((repo/'tools/hcsn/int01_handoff_20261229/provider.py').read_bytes()),
                              'issue.py':sha((HERE/'issue.py').read_bytes())},'runtime sources')
    with patch.object(parent,'OUT',OUT),patch.object(parent,'LABEL_INDEX',INDEX):
        obs,plan,result=parent.observed(repo,label)
    prior,prior_plan,_=parent.observed(repo,label)
    need(plan==prior_plan and obs['event_root']==prior['event_root']
         and set(obs)==set(prior)|{'online','vm','cold'},'forward identity')
    for k in ['service','library_source','export','artifact','ordered_decisions']:
        need(obs['native'][k]==prior['native'][k],k)
    n=online.core.STEPS[SCALE]
    reference=parent.reference(label,plan,obs)
    rows,updates=parent.decode(obs,reference,n)
    original,old_updates=parent.decode(prior,reference,n)
    need(updates==old_updates and rows[:2*n]==original[:2*n],'independent physical scan')
    abi=list(parent.abi_rows(SCALE,updates,steps=n))
    parent.audit_schedule(prior['native'],abi)
    parent.validate_preflight(label,abi,parent.ablate(rows))
    payload=b''.join(job.canonical(r)+b'\n' for r in abi)
    need(payload==(parent.PARENT/'LONG_ABI.jsonl').read_bytes(),'original 0.1B bytes')
    batches=owner.batch(abi)
    live_captures(repo,obs,batches,n)
    attempts,reopened=owner.retries(rows,obs['vm'],True)
    extra=check_cold.Exits.validate(obs,plan,reference,n,result)
    scans=reopened+sum(2*(step-2)+part-1 for step,part in extra)
    native=owner.transcript(obs['native'],batches,n,True,scans,extra)
    same=coupled(meta,obs,batches,owner.schedule(n,True,extra))
    costs=parent.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes',
                                        'process_peak_bytes')],2*n,SCALE)
    result.update(size=SCALE,forwards=2*n,commits=14*n,replays=14*n,readbacks=14*n,worker=costs,
                  abi_sha256=sha(payload),native=native,coupled=same,selected_successes=len(obs['vm']),
                  main_rejected=attempts,main_actual_exits=15,main_altered=attempts-15,
                  exiting_owner_rejections=2,exiting_owner_actual_exits=1,exiting_owner_altered=1,
                  provider_children_main=19,provider_children_exiting_owner=17,
                  live_vm=True,stored_vm_frames_supplied=False,production=False,power_loss=False,
                  trained=False,worker_restart=False)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library','compiler'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library,a.compiler),indent=2))
