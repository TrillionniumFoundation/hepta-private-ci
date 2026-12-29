"""Verify 16+16 V2 state updates and test a one-step and a cumulative loss of low bits."""
from pathlib import Path
import argparse
import base64
import json
import struct
import zlib

from verify_v2 import verify_structure,guard_abi,read,PARENT_HOST,checked
from long_v2 import assemble
from v2_job import OUT,job,need,sha
from trace_math import F,Q,ZERO,trunc,trace_check,abi_rows
from verify_wide import expected,costs,OUT as WIDE

LONG_INDEX='1361e61031e1dd6b9c0f0a849da7c5ed070633603118309ce4d4877de78b70b8'


def unpack(obs):
    b=zlib.decompress(base64.b64decode(obs['trace_b64z'],validate=True))
    need(len(b)==312*64 and len(obs['trace_config'])==4,'packed length')
    rows=[]
    last={}
    for slot in range(64):
        g,t=divmod(slot,32)
        j,k=divmod(t,2)
        offset=312*slot
        clock,tau,dt=struct.unpack_from('>QQQ',b,offset)
        drive=list(struct.unpack_from('>8q',b,offset+24))
        trace=[str(int.from_bytes(b[i:i+16],'big',signed=True)) for i in range(offset+88,offset+216,16)]
        projection=list(struct.unpack_from('>8q',b,offset+216))
        cp=b[offset+280:offset+312].hex()
        prior,before=last.get((g,k),(None,ZERO))
        rows.append(dict(generation=g+1,index=j+1,partition=k+1,tau_micros=tau,monotonic_micros=clock,
                         dt_micros=dt or None,drive_q24=drive,prior_q61=prior,trace_q61=trace,
                         projection_q24=projection,checkpoint=cp,checkpoint_before=before,
                         normalization=obs['normalization'],config=obs['trace_config'][2*g+k]))
        last[g,k]=trace,cp
    need(job.index_id(rows)==obs['trace_sha256'],'recover every Rust record')
    return rows


def ablate(rows):
    result=[]
    for partition in [1,2]:
        possible=single=single_q=chain=chain_peak=0
        old=[0]*8
        for r in rows:
            if r['partition']!=partition:
                continue
            if r['index']==1:
                old=[x*F for x in r['drive_q24']]
                continue
            tau,dt=r['tau_micros'],r['dt_micros']
            for lane in range(8):
                x=int(r['prior_q61'][lane])
                y=int(r['trace_q61'][lane])
                z=r['drive_q24'][lane]
                projected=r['projection_q24'][lane]
                def loss(value):
                    return trunc(tau*trunc(value,F)*F+dt*z*F,tau+dt)
                one=loss(x)
                old[lane]=loss(old[lane])
                possible+=int(x%F!=0)
                single+=int(one!=y)
                single_q+=int(trunc(one,F)!=projected)
                dif=abs(trunc(old[lane],F)-projected)
                chain+=int(dif!=0)
                chain_peak=max(chain_peak,dif)
        result.append(dict(partition=partition,steps_with_fractional_prior=possible,
                           single_step_state_difference=single,single_step_projection_difference=single_q,
                           cumulative_projection_difference=chain,maximum_cumulative_q24_units=chain_peak))
    return result


def recover(repo):
    log=(OUT/'LONG.log').read_text()
    need(log.count('RESULT ')==1,'one run')
    raw=json.loads(log.split('RESULT ')[1])
    tree=read(OUT/'LONG_TREE.json')
    meta=read(OUT/'LONG_JOB.json')
    prior=read(WIDE/'JOBS.json')['LONG_SMALL']
    need(all(meta[k]==prior[k] for k in ['size','plan','worker']),'same HCSN')
    base=json.loads(checked(repo/'research/hcsn_int01_host_main_20261229/HOST.json',PARENT_HOST))
    obs=verify_structure(raw,tree,base,'SMALL',meta,artifact=LONG_INDEX)
    need(obs['readbacks']==obs['replays']==224 and obs['starts']==1 and obs['finish']['ok']
         and obs['finish']['calls']==obs['finish']['commits']==32,'worker')
    ref=read(WIDE/'SWEEP_SMALL.json')
    need(job.index_id(expected('SMALL',ref))==obs['event_root'],'all 32 consumed numerical records')
    rows=unpack(obs)
    report,updates=trace_check(dict(obs,trace_frames=rows),ref['records'],steps=16)
    data=b''.join(job.canonical(item)+b'\n' for item in abi_rows('0.1B',updates,steps=16))
    timing=costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes')],
                 32,'0.1B')
    total=dict(index=LONG_INDEX,trace=report,abi=guard_abi(data,long=True),
               low_bit_ablation=ablate(rows),worker=timing,test_seconds=raw['diagnostics']['exact']['elapsed'],
               job_seconds=raw['elapsed_seconds'],committed=224,replays=224,readbacks=224,forwards=32,
               matches_all_reference_frames=True,production=False)
    return total,rows,data


def check(repo,old=None,later=None,assets=None):
    result,rows,data=recover(repo)
    need(data==(OUT/'LONG_ABI.jsonl').read_bytes() and rows==read(OUT/'LONG_TRACE.json'),'export')
    if any(x is not None for x in [old,later,assets]):
        need(old and later and assets,'source and model roots')
        tree,worker,plan,raw=assemble(repo,old,later,assets)
        item=read(OUT/'LONG_JOB.json')
        need(tree==read(OUT/'LONG_TREE.json') and sha(worker)==item['worker'] and sha(plan)==item['plan']
             and sha(raw)==item['script'] and len(raw)==item['bytes'],'long job')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for k in ('old','later','assets'):
        p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.old,a.later,a.assets),indent=2))
