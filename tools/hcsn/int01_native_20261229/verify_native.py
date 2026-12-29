"""Bind an ordered native transcript to each Rust decision and every journal recomputation."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import zlib

from native_job import OUT,HERE,KERNEL,ASSEMBLY,EXPORT,LIBRARY,STEPS,sha,need,job,package,install
from verify_v2 import read,checked,PARENT_HOST,TOTAL_NAMES,INDEX,HEAD,SOURCE,OUT as PARENT
from verify_long import WIDE,ablate
from trace_math import ZERO,F,Q,TAU,abi_rows
from verify_wide import CASES,event,costs,inputs,next_forecast

LABEL_INDEX={'SMALL':'a5763db0934c96020a3919bece73b3ff3c0c5ecd6cafcb72c9f6ce334edc12af',
             'HALF':'3473f4061b008dea9acafedef8933e59e2f40e2fa16726505ca9621973951296',
             'ONE':'3473f4061b008dea9acafedef8933e59e2f40e2fa16726505ca9621973951296'}


def unwrap(value,maximum):
    src=base64.b64decode(value,validate=True)
    dec=zlib.decompressobj()
    raw=dec.decompress(src,maximum+1)
    need(len(raw)<=maximum and dec.eof and not dec.unused_data and not dec.unconsumed_tail,'compressed message')
    return raw


def observed(repo,label):
    log=(OUT/f'{label}.log').read_bytes()
    need(log.count(b'RESULT ')==1 and not any(v in log for v in [b'/home/',b'/workspace/',b'/tmp/']),'raw log')
    raw=json.loads(log.split(b'RESULT ')[1])
    base=json.loads(checked(repo/'research/hcsn_int01_host_main_20261229/HOST.json',PARENT_HOST))
    manifest=read(OUT/'JOBS.json')[label]
    tree=read(OUT/f'{label}_TREE.json')
    parent=read(PARENT/'TREE.json')
    need(tree['parent_v2']==parent['index_sha256']==INDEX and tree['main']==HEAD and tree['before']==SOURCE,
         'source parent')
    wanted={**parent['files'],KERNEL:None}
    need(set(tree['files'])==set(wanted) and {k for k,v in tree['files'].items() if v!=wanted[k]}==
         {KERNEL,job.LIVE} and tree['files'][KERNEL]['main']==parent['upstream_blobs'][KERNEL],'isolated edits')
    need(tree['index_sha256']==raw['tree_index']==manifest['tree']==LABEL_INDEX[label]
         and raw['tree_count']==tree['tree_files']==186 and raw['patch']==tree['patch_sha256']
         and raw['main']==HEAD and raw['base_index']==SOURCE,'source pin')
    for k in ['command','source_manifest','lock','rust','status','production','activation','temporary_tree_removed',
              'workspace_tests','robust']:
        need(raw[k]==base[k],k)
    need(raw['passed']==1 and raw['filtered']==346 and raw['warnings']==raw['failed']==raw['ignored']==raw['measured']==0
         and raw['counts']=={'cell_journal':1} and not raw['skip_names'] and raw['new_and_related']==[job.CASE]
         and raw['all_names_sha256']==job.index_id([[job.CASE,'ok']]),'target')
    d=raw['diagnostics']
    need(d['listed']==347 and d['all_listed']==TOTAL_NAMES and d['exact_name']==job.CASE
         and d['temporary_home'] and not d['persistence_qualification'] and 'separate_suite' not in d
         and d['test_args']==['--test-threads=1','--color','never','--format','pretty','--exact',job.CASE],
         'scope')
    e=d['exact']
    need(e['returncode']==0 and e['started']==1 and e['nested_count']==0 and not e['stop']
         and e['tmpfs'] and e['temporary_cases_removed'] and e['slowest_observed']==job.CASE
         and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20 and d['build_medium']!='tmpfs','execution')
    obs=d['observed']
    size=CASES[label]
    n=2*STEPS[size]
    need(obs['size']==manifest['size']==size and obs['worker']==manifest['worker'] and obs['plan']==manifest['plan']
         and obs['starts']==1 and obs['readbacks']==obs['replays']==7*n and obs['finish']['ok']
         and obs['finish']['calls']==obs['finish']['commits']==n and obs['old_schema_refusals']==4
         and obs['trace_reopens']==2*n,'host')
    src=read(job.OUT/f'{label}_INPUT.json')
    src.update(worker=manifest['worker'],inputs=inputs()[:n],encoder=read(WIDE/'JOBS.json')['LONG_'+label]['encoder'])
    need(sha(job.canonical(src))==manifest['plan'],'input plan')
    return obs,src,dict(test_seconds=e['elapsed'],job_seconds=raw['elapsed_seconds'],tree=tree['index_sha256'])


def reference(label,plan,obs):
    size=CASES[label]
    n=STEPS[size]
    scan=read(WIDE/'SWEEP_SMALL.json') if n==16 else read(OUT/f'SCAN_{label}.json')
    need(scan['size']==size and scan['independent_layer_scan'] and not scan['owner']
         and scan['inputs_sha256']==sha(job.canonical(plan['inputs'])) and len(scan['records'])==2*n,'source scan')
    prediction=[0]*8
    prior=sha(b'hcsn.frame.f32.q24.v1'+bytes(64))
    target=[]
    for i,(r,x) in enumerate(zip(scan['records'],plan['inputs'],strict=True)):
        g,j=divmod(i,n)
        need(r['generation']==1+g and r['index']==1+j and [r['weights'],r['heads']]==plan['ids'][g]
             and r['prediction_q24']==prediction and r['before']==prior,'state and identity')
        need(all(re.fullmatch('[0-9a-f]{64}',r[k]) and r[k]!=ZERO for k in ['hidden','state','after']),'hash')
        scores=r['scores_q24']
        need(len(scores)==28 and all(type(v)==int and abs(v)<=8*Q for v in scores+prediction),'numeric event')
        prior=r['after']
        prediction=next_forecast(scores)
        target.append(sha(job.canonical(event(r,x))))
    need(job.index_id(target)==obs['event_root'],'every independent physical forward')
    return scan['records']


def quotient(numerator,denominator,value):
    rem=numerator-denominator*value
    return denominator>0 and abs(rem)<denominator and rem*numerator>=0


def decode(obs,reference,n):
    # Rebuild every record from the Rust compacted packet and independently constrain both divisions.
    buf=unwrap(obs['trace_b64z'],4*n*312)
    need(len(buf)==4*n*312 and len(obs['trace_config'])==4,'frame length')
    rows=[]
    updates=[]
    history={}
    for pos in range(4*n):
        generation,slot=divmod(pos,2*n)
        j,k=divmod(slot,2)
        o=312*pos
        stamp,tau,dt=struct.unpack_from('>QQQ',buf,o)
        drive=list(struct.unpack_from('>8q',buf,o+24))
        states=[int.from_bytes(buf[i:i+16],'big',signed=True) for i in range(o+88,o+216,16)]
        projection=list(struct.unpack_from('>8q',buf,o+216))
        cp=buf[o+280:o+312].hex()
        ref=reference[pos//2]
        norm=obs['normalization']
        cfg=obs['trace_config'][generation*2+k]
        digest=sha(b'hepta.cell.temporal-trace.config.v2'+bytes.fromhex(ref['heads'])+bytes.fromhex(norm)+
                   struct.pack('>QQQQ',generation+1,8,tau,37))
        need(stamp==1000*(1+j) and dt==(1000 if j else 0) and tau==TAU[k+1] and norm==sha(b'normalization')
             and cfg==digest and drive==ref['scores_q24'][:8] and cp!=ZERO,'trace binding')
        prev,before=history.get((generation,k),(None,ZERO))
        for lane,(d,s,p) in enumerate(zip(drive,states,projection,strict=True)):
            need(abs(s)<=1<<64 and quotient(s,F,p),'native projection')
            if j:
                x=int(prev[lane])
                need(quotient(x*tau+dt*d*F,tau+dt,s),'native state')
                updates.append((generation+1,k+1,lane,x,d,tau,dt,s,p))
            else:
                need(prev is None and s==F*d,'cold start')
        values=list(map(str,states))
        rows.append(dict(generation=generation+1,index=j+1,partition=k+1,tau_micros=tau,monotonic_micros=stamp,
                         dt_micros=dt or None,drive_q24=drive,prior_q61=prev,trace_q61=values,
                         projection_q24=projection,checkpoint=cp,checkpoint_before=before,
                         normalization=norm,config=cfg))
        history[generation,k]=values,cp
    need(job.index_id(rows)==obs['trace_sha256'] and len({r['checkpoint'] for r in rows})==4*n,'Rust trace')
    return rows,updates


def expected_schedule(n,*,history_scans=0):
    seq=bytearray()
    for g in (0,1):
        start=g*2*(n-1)
        for step in range(n-1):
            i=start+2*step
            # Each first decision is immediately followed by scalar replay of its commit.
            seq.extend([128+i,i,129+i,i+1])
            # Opening the owner after the seven commits scans all completed steps.
            seq.extend(range(start,i+2))
        # Optional witnessed-history scans, then the normal read-only open.
        for _ in range(history_scans+1):
            seq.extend(range(start,start+2*(n-1)))
    return bytes(seq)


def audit_schedule(rec,abi,*,history_scans=0):
    need(rec['artifact']==LIBRARY and rec['export']==EXPORT and rec['library_source']==ASSEMBLY
         and rec['service']==sha((HERE/'service.py').read_bytes()),'HIA identity')
    batches=[]
    for i in range(0,len(abi),8):
        group=abi[i:i+8]
        raw=b''.join(bytes.fromhex(r[k]) for k in ['input_hex','output_hex'] for r in group)
        need(len(raw)==512 and [r['lane'] for r in group]==list(range(8)),'batch')
        batches.append(raw)
    need(len(set(batches))==len(batches) and job.index_id([sha(b) for b in batches])==rec['ordered_decisions'],
         'ordered decisions')
    seq=unwrap(rec['schedule'],125000)
    need(rec['calls']==len(seq)*8,'scalar call count')
    h=sha256()
    seen=0
    replay=[0]*len(batches)
    for token in seq:
        idx=token&127
        if token>=128:
            need(idx==seen and idx<len(batches),'decision order')
            seen+=1
        else:
            need(idx<seen,'before decision')
            replay[idx]+=1
        h.update(batches[idx])
    need(seen==len(batches) and min(replay)>0 and rec['transcript']==h.hexdigest(),'complete native transcript')
    n=1+len(abi)//32
    need(seq==expected_schedule(n,history_scans=history_scans),'decision and replay order')
    need(8*len(seq)==16*(n-1)*(n+6+2*history_scans),'execution census')
    return dict(decision_calls=len(abi),commit_calls=len(abi),reopen_calls=16*n*(n-1),readonly_calls=len(abi),
                history_calls=len(abi)*history_scans,additional_calls=8*sum(replay),calls=8*len(seq),
                unique_input_frames=len({r['input_hex'] for r in abi}),recomputations_per_vector=replay,
                transcript=h.hexdigest())


def validate_preflight(label,abi,ablation):
    p=read(OUT/'PREFLIGHT.json')
    need(p['library']==LIBRARY and p['service']==sha((HERE/'service.py').read_bytes()) and
         not p['host_ran'] and p['negative_rejections']==[
            'partial','tau_zero','dt_zero','drive_high','state_high','wrong_identity'],'independent test')
    expected=p['independent_streams'][label]
    incoming=b''.join(bytes.fromhex(x['input_hex']) for x in abi)
    outgoing=b''.join(bytes.fromhex(x['output_hex']) for x in abi)
    combined=b''.join(incoming[320*i:320*(i+1)]+outgoing[192*i:192*(i+1)] for i in range(len(abi)//8))
    need(expected==dict(calls=len(abi),request=sha(incoming),response=sha(outgoing),ordered_transcript=sha(combined),
                        lost_low_bits_changes_state=sum(x['single_step_state_difference'] for x in ablation),
                        lost_low_bits_changes_projection=sum(x['single_step_projection_difference'] for x in ablation)),
         'independent HIA and CPU prefix check')


def analyze(repo,label):
    obs,plan,result=observed(repo,label)
    size=CASES[label]
    n=STEPS[size]
    ref=reference(label,plan,obs)
    rows,updates=decode(obs,ref,n)
    abi=list(abi_rows(size,updates,steps=n))
    schedule=audit_schedule(obs['native'],abi)
    payload=b''.join(job.canonical(x)+b'\n' for x in abi)
    if n==16:
        need(payload==(PARENT/'LONG_ABI.jsonl').read_bytes(),'same Rust-only baseline')
    ablation=ablate(rows)
    need(all(x['single_step_state_difference']>0 for x in ablation),'low bits consumed')
    validate_preflight(label,abi,ablation)
    latency=costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes')],
                  2*n,size)
    result.update(size=size,forwards=2*n,readbacks=14*n,replays=14*n,commits=14*n,trace_reopens=4*n,
                  initial_lanes=32,matched_local=2*n,abi_sha256=sha(payload),native=schedule,
                  low_bit_ablation=ablation,worker=latency)
    return result,payload


def verify(repo,old=None,later=None,assets=None,library=None):
    need(sha((repo/'tools/hcsn/temporal_hia_20261229/temporal.hepta').read_bytes())==ASSEMBLY,'assembly')
    prior=json.loads(checked(repo/'research/hcsn_temporal_hia_20261229/NATIVE.json',
                             '0b2fa391d538ea6699c0902a051a641e815f068b499de0bfe674e5e72f38bd2b'))['built']
    need(prior['artifact_sha256']==LIBRARY and prior['assembly']==ASSEMBLY and prior['export']==EXPORT
         and prior['max_bytes']==40 and prior['artifact_bytes']==21920,'published native build')
    manifest=read(OUT/'JOBS.json')
    need(set(manifest)==set(CASES),'all three')
    results={}
    data=b''
    for label,size in CASES.items():
        if any(x is not None for x in [old,later,assets,library]):
            need(old and later and (bool(assets)==bool(library)),'pair of roots')
            tree=read(OUT/f'{label}_TREE.json')
            if assets:
                got,peer,plan,src=package(repo,old,later,assets,size,library)
                meta=dict(script=sha(src),bytes=len(src),size=size,tree=tree['index_sha256'],
                          plan=sha(plan),worker=sha(peer))
                need(meta==manifest[label],'isolated executable')
            else:
                got=install(repo,old,later,STEPS[size])[2]
            need(got==tree,'source tree')
        result,raw=analyze(repo,label)
        results[label]=result
        data+=raw
    need(data==(OUT/'ABI.jsonl').read_bytes(),'corpus')
    total={k:sum(r[k] for r in results.values()) for k in ('forwards','readbacks','commits','replays','trace_reopens')}
    for k in ['decision_calls','additional_calls','calls']:
        total[k]=sum(r['native'][k] for r in results.values())
    return dict(runs=results,total=total,abi_sha256=sha(data),production=False,power_loss=False,trained=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.assets,a.library),indent=2))
