"""Verify the restart result from pinned tensors, input records, pre-crash observation and sources."""
import argparse
import json
import math
from pathlib import Path
import re
import struct

from emit import REPO,HERE,program,portable
from evidence import deno,features
from pack import owners
from whole import check_all,trajectory
from oracle import raw_digest,identity,configuration,SCOPE,OBJECTIVE,require
from reconcile import read_output
from lab import canonical

REPORT=HERE.parents[2]/'research/hcsn_owner_power_20261228'
RAW_FIELDS=set('''scope binary lock tree example additions process_exit lock_probes before runner_limits
                builds wall weights inputs patch activated published committed intents identities trials
                pending budgets logits lag hidden observations'''.split())


def budgets(rows,expected,copies):
    require(len(rows)==len(expected),'budget samples')
    for row,phase in zip(rows,expected,strict=True):
        require(set(row)=={'stage','host','group','visible','required'} and row['stage']==phase
                and type(row['visible']) is int and row['visible']>0,'sample')
        minimum=copies*403296368+(1<<30)
        require(row['required']==minimum and type(row['host']) is int and row['host']>=minimum,'host buffer')
        require(row['group'] is None or type(row['group']) is int and row['group']>=minimum,'cgroup buffer')


def validate(r,models,agent,neuron):
    require(set(r)==RAW_FIELDS and r['scope']=='offline Deno 0.1B fresh supervisor','report schema')
    require(r['activated'] is r['published'] is False and r['process_exit']==-9,'signal or authority')
    expect=[['supervisor-and-owner',75],['owner-alone',75],['closed',0],['after-resume',0]]
    require(r['lock_probes']==expect and r['trials']==[['resume',16,7,8,0]],'process boundary')
    begin=r['before']
    require(set(begin)=={'budgets','first','crash_callbacks','journals','pending'}
            and begin['first']==[['advance',8,8,8,0]] and begin['crash_callbacks']==1,'first process')
    budgets(r['runner_limits'],['before-build','reconstruct-supervisor','reconstruct-resume'],2)
    for x in (r,begin):
        budgets(x['budgets'],['controller','before-patch','owner'],1)
    require(len(r['wall'])==len(r['builds'])==2 and all(
        type(v) in (int,float) and math.isfinite(v) and v>0 for v in r['wall']+r['builds']),'durations')
    require(all(a>b for a,b in zip(r['wall'],r['builds'],strict=True)),'wall timing')
    ns={}
    exec(program(models),ns)
    src=ns['adapt'](owners(REPO,agent,ns),ns['guard'])
    require(r['tree']==ns['TREE'] and r['example']=={k:raw_digest(s.encode()).hex() for k,s in src.items()}
            and r['additions']=={k:raw_digest(ns['trial_source'](k,(neuron/k).read_bytes())).hex()
                                  for k in ns['ORIGINALS']},'sources')
    ev,prefixes=deno(REPO,models)
    require(r['inputs']==ev['inputs'] and r['hidden']==ev['hidden'] and r['logits']==ev['logit_sha256']
            and r['lag']==ev['prediction_sha256'] and r['weights']==[ev['weights'],ev['second']]
            and r['patch']==ev['patch'],'original measurements')
    require(len(r['committed'])==16 and len(set(r['intents']))==len(r['intents'])==16 and
            begin['journals']==prefixes[7:9],'coverage')
    for i,item in enumerate(r['committed']):
        require(set(item)=={'calls','anchor','journal','frame'} and item['anchor']==ev['checkpoints'][i]
                and item['journal']==prefixes[i] and item['calls']==(i+1 if i<8 else i-8),'commit')
    for value in [r['lock'],r['binary'],r['observations'],*r['intents'],*(c['frame'] for c in r['committed'])]:
        require(re.fullmatch('[0-9a-f]{64}',value),'digest')
    binary=bytes.fromhex(r['binary'])
    old=identity(bytes.fromhex(ev['weights']),bytes.fromhex(ev['head']),binary)
    nxt=raw_digest(b'hcsn-snapshot-v1',bytes.fromhex(ev['second']),configuration(bytes.fromhex(ev['head2']),2),
                   binary,SCOPE,OBJECTIVE,struct.pack('<Q',2))
    linked=raw_digest(b'hcsn-bridge-denoland/deno-254549617-v1',old,nxt,
                      r['committed'][7]['frame'].encode(),prefixes[7].encode())
    require(r['identities']==[old.hex(),linked.hex()],'generation binding')
    external=dict(domain='denoland/deno:254549617',window=[1,2,8,9],code=r['binary'],weights=r['weights'],
                  inputs=r['inputs'],identities=r['identities'],old=r['committed'][:8],prepared=r['intents'][:9],
                  history=r['observations'])
    require(raw_digest(canonical(external)).hex()==begin['pending']==r['pending'],'same pre-commit authority')
    return ev


def independent(r,models,agent,neuron,supplement):
    ev=validate(r,models,agent,neuron)
    details=[]
    deno(REPO,models,details)
    h,states=trajectory('0.1B',models,supplement,list(features(ev['y'])))
    rows=[]
    for n,(_,_,scores,step) in enumerate(details[:9],1):
        lag=details[n-2][3]['forecast'] if n>1 else [0]*8
        rows.append([n,r['identities'][int(n>8)],step['token'].hex(),h[n-1].tolist(),scores,lag])
    require(raw_digest(canonical(rows)).hex()==r['observations'],'frozen observations')
    proof=check_all('BRIDGE',models,supplement,r)
    require(proof['passed'] and proof['state_sha256']==raw_digest(states.tobytes()).hex(),'controller evidence')
    return dict(source=raw_digest(portable(models)).hex(),checkpoint_count=16,observation_packets_rebuilt=9,
                frozen_envelope=r['pending'],model_constructions=2,model_forward_calls=16,
                resumed_callback_count=r['committed'][8]['calls'],supervisors=2,previous_owner_lock_conflicts=2,
                lock_free_after_orphan=True,signal_exit=r['process_exit'],state_reconstruction=proof,
                physical_machine_power_loss=False,independent_failure_domain=False,authority=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('models','agent','neuron','supplement'):
        p.add_argument(name,type=Path)
    p.add_argument('--result',type=Path,default=REPORT/'POWER.json')
    a=p.parse_args()
    print(json.dumps(independent(read_output(a.result),a.models,a.agent,a.neuron,a.supplement),indent=2))
