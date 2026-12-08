"""Execute actual fresh-process continuation and bounded fail-closed cases."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from codec import sha,write
from faults import FAULTS,make_variant


def child(capsule,prepared,output,anchor_sha):
    command=[sys.executable,'-I','-B',str(Path(__file__).with_name('worker.py')),
        '--capsule',str(capsule),'--anchor',str(prepared/'ANCHOR.json'),'--anchor-sha',anchor_sha,
        '--events',str(prepared/'EVENTS.npz'),'--output',str(output)]
    began=time.perf_counter();result=subprocess.run(command,capture_output=True,text=True,timeout=120)
    record={'command':command,'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr,
        'process_seconds':time.perf_counter()-began}
    write(output.parent/(output.name+'_PROCESS.json'),record)
    if result.returncode or not (output/'RESULT.json').is_file():raise ArithmeticError('cold worker process failed')
    value=json.loads((output/'RESULT.json').read_text())
    if value['pid']==os.getpid():raise ArithmeticError('not a new OS process')
    return value,record


def run(prepared,output):
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter();source=json.loads((prepared/'PREPARED.json').read_text())
    if sha(prepared/'ANCHOR.json')!=source['anchor_sha256'] or sha(prepared/'REFERENCE.npz')!=source['reference_sha256']:
        raise ValueError('parent state or uninterrupted reference changed')
    good,process=child(prepared/'capsule',prepared,output/'cold',source['anchor_sha256'])
    if good['status']!='RESTORED' or good['pid']==source['parent_pid']:raise ArithmeticError('complete bundle did not cold-restore')
    if sha(output/'cold/CONTINUED.npz')!=good['output_sha256']:raise ArithmeticError('cold output file changed')
    expected=np.load(prepared/'REFERENCE.npz',allow_pickle=False);observed=np.load(output/'cold/CONTINUED.npz',allow_pickle=False)
    if set(expected.files)!=set(observed.files):raise ArithmeticError('continuation dropped a state component')
    comparisons=[]
    for name in sorted(expected.files):
        a,b=expected[name],observed[name];exact=a.shape==b.shape and a.dtype==b.dtype and a.tobytes()==b.tobytes()
        maximum=float(abs(a.astype(float)-b.astype(float)).max())
        comparisons.append({'key':name,'shape':list(a.shape),'dtype':a.dtype.str,'byte_equal':exact,'maximum_absolute_error':maximum})
        if not exact:raise ArithmeticError('cold continuation byte mismatch:'+name)
    variants=[];pids=[good['pid']]
    for name in FAULTS:
        mutation=make_variant(prepared/'capsule',output/(name+'_capsule'),name)
        value,execution=child(output/(name+'_capsule'),prepared,output/name,source['anchor_sha256']);pids.append(value['pid'])
        accepted=value['status']=='REJECTED' and value['reason']==mutation['expected_reason'] and value['state_steps']==value['kernel_calls']==0
        variants.append({**mutation,'worker':value,'process_seconds':execution['process_seconds'],'rejected_before_step':accepted})
        if not accepted:raise ArithmeticError('changed qualification escaped admission:'+name)
    if len(set(pids))!=len(pids):raise ArithmeticError('worker process identity reused')
    write(output/'RESULTS.json',{'valid_cold_worker':good,'valid_process_seconds':process['process_seconds'],
        'state_component_comparisons':comparisons,'all_byte_equal':all(c['byte_equal'] for c in comparisons),
        'faults':variants,'all_semantic_faults_rejected_before_step':all(v['rejected_before_step'] for v in variants),
        'distinct_new_worker_pids':pids,'parent_reference_pid':source['parent_pid'],'verification_parent_pid':os.getpid(),
        'new_fits':0,'new_populations':0,'old_six_seed_gate':None,'old_unknown_recomputed':False,
        'new_task_utility_claimed':False,'hcsn_adoption_status':'research/HOLD','seconds':time.perf_counter()-began})
    files=[p for p in prepared.rglob('*') if p.is_file()]+[p for p in output.rglob('*') if p.is_file()]
    write(output/'MANIFEST.json',{str(p.relative_to(output.parent)):sha(p) for p in sorted(files)})
    print(json.dumps({'all_byte_equal':True,'component_comparisons':len(comparisons),'cold_contexts':len(good['rows']),
        'cold_state_steps':good['state_steps'],'cold_kernel_calls':good['kernel_calls'],'semantic_faults_rejected':len(variants),
        'distinct_new_processes':len(pids),'hcsn_adoption_status':'research/HOLD','seconds':time.perf_counter()-began}),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('prepared','output'):parser.add_argument('--'+n,required=True,type=Path)
    a=parser.parse_args();run(a.prepared,a.output)
