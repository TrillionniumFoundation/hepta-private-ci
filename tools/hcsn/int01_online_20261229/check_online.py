"""Verify that every original decision reached execute_program at first use during physical inference."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from online_job import CASES,OUT,PIN,BRIDGE,core,job,need,sha,fixture,package
import verify_native as parent
from verify_native import read


def sources(repo):
    identity=read(OUT/'IDENTITY.json')
    raw=(repo/'research/hcsn_int01_hiaexec_20261229/REPLAY.json').read_bytes()
    need(sha(raw)==PIN,'interpreter root')
    previous=json.loads(raw)
    need(identity['core']==previous['core'] and identity['native']==core.LIBRARY
         and identity['adapter']==previous['adapter_core'] and identity['modules']==previous['modules'],
         'original interpreted program')
    need(sha(job.canonical(identity))=='812779e140bcf479fdf0df7de820dca380085b82be4954a98b0d3deee8d9bcda',
         'coupled source manifest')
    files=identity['files']
    need(len(files)==36 and len(identity['modules'])==29,'source census')
    for k,v in files.items():
        if k.startswith('hepta/'):
            need(v==identity['modules'][k[6:]],'interpreter dependency')
        else:
            path={'service.py':HERE/'coupled.py','scalar.py':core.HERE/'service.py'}.get(k,repo/k)
            need(sha(path.read_bytes())==v,k)
    need(files['tools/hcsn/int01_hiaexec_20261229/bridge.py']==BRIDGE
         and files['tools/hcsn/temporal_hia_20261229/temporal.hepta']==core.ASSEMBLY,'source gate')
    return identity


def protocol(label,identity,metadata,obs,abi,n):
    schedule=parent.expected_schedule(n)
    requests=[]
    responses=[]
    for i in range(0,len(abi),8):
        group=abi[i:i+8]
        requests.append(b''.join(bytes.fromhex(r['input_hex']) for r in group))
        responses.append(b''.join(bytes.fromhex(r['output_hex']) for r in group))
    need(len(requests)==len(set(requests))==4*(n-1),'input batch identity')
    joined=b''.join(x+y for x,y in zip(requests,responses,strict=True))
    ordered=b''.join(requests[t&127]+responses[t&127] for t in schedule)
    need(sha(ordered)==obs['native']['transcript'],'live native response')
    first=[i for i,t in enumerate(schedule) if t>=128]
    need([schedule[i]-128 for i in first]==list(range(len(requests))),'decision order')
    expected=dict(identity=sha(job.canonical(identity)),driver=identity['files']['service.py'],native=core.LIBRARY,
                  adapter=identity['adapter'],core=identity['core'],new_batches=first,
                  decision_transcript=sha(joined),transcript=sha(ordered),calls=8*len(schedule),
                  vm_calls=len(abi),steps=len(abi)*9877)
    need(metadata['identity']==expected['identity'] and metadata['driver']==expected['driver'],'driver binding')
    preview=read(OUT/'PREFLIGHT.json')[label]
    need(preview==dict(report=expected,requests=sha(b''.join(requests[t&127] for t in schedule)),
                       responses=sha(b''.join(responses[t&127] for t in schedule)),
                       rejected=['short','last_dt','first_tau'] if label=='HALF' else []),
         'independent coupled process')
    actual=dict(obs['online'])
    vm=actual.pop('measured_vm_ns')
    native=actual.pop('measured_native_ns')
    need(actual==expected and type(vm)==type(native)==int and min(vm,native)>0,'online report')
    return dict(vm_calls=len(abi),vm_steps=expected['steps'],decision_transcript=sha(joined),
                measured_vm_ns=vm,measured_native_ns=native)


def analyze(repo,label,meta,identity):
    size=CASES[label]
    n=core.STEPS[size]
    need(read(OUT/f'{label}_TREE.json')==read(parent.OUT/f'{label}_TREE.json'),'same Rust tree')
    base,original,_=parent.observed(repo,label)
    with patch.object(parent,'OUT',OUT):
        obs,plan,result=parent.observed(repo,label)
    need(plan==original and set(obs)==set(base)|{'online'},'same model plan')
    need(obs['native']==base['native'] and obs['event_root']==base['event_root'],'same physical decisions')
    reference=parent.reference(label,plan,obs)
    rows,updates=parent.decode(obs,reference,n)
    baseline,old=parent.decode(base,reference,n)
    need(updates==old and rows[:2*n]==baseline[:2*n],'numerical equivalence')
    abi=list(parent.abi_rows(size,updates,steps=n))
    schedule=parent.audit_schedule(obs['native'],abi)
    parent.validate_preflight(label,abi,parent.ablate(rows))
    online=protocol(label,identity,meta,obs,abi,n)
    costs=parent.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes',
                                        'process_peak_bytes')],2*n,size)
    result.update(size=size,forwards=2*n,commits=14*n,readbacks=14*n,replays=14*n,
                  worker=costs,native_calls=schedule['calls'],**online)
    payload=b''.join(job.canonical(r)+b'\n' for r in abi)
    return result,payload


def verify(repo,old=None,later=None,assets=None,library=None,compiler=None):
    identity=sources(repo)
    manifest=read(OUT/'JOBS.json')
    need(set(manifest)==set(CASES),'job set')
    if compiler:
        need(job.canonical(identity)==fixture(repo,compiler)['identity.json'],'source identity')
    results={}
    payload=b''
    for label,size in CASES.items():
        if any(x is not None for x in (old,later,assets,library)):
            need(old and later and compiler and assets and library,'roots')
            tree,fact,_=package(repo,old,later,assets,library,compiler,size)
            need(fact==manifest[label] and tree==read(OUT/f'{label}_TREE.json'),'script')
        results[label],data=analyze(repo,label,manifest[label],identity)
        payload+=data
    need(payload==(parent.OUT/'ABI.jsonl').read_bytes(),'same physical corpus')
    total={k:sum(r[k] for r in results.values()) for k in
        ('forwards','commits','readbacks','replays','vm_calls','vm_steps','native_calls')}
    return dict(runs=results,total=total,abi_sha256=sha(payload),same_service_process=True,
                archived_decisions_supplied=False,production=False,trained=False,power_loss=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library','compiler'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library,a.compiler),indent=2))
