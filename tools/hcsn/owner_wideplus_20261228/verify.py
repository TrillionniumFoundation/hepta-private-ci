"""Check measurements against external archived projections and independently encoded sparse prefixes."""
import argparse
import json
import math
from pathlib import Path
import re
import struct

from pack import REPO, HERE, SIZES, formulate, suffix, owners
from oracle import raw_digest, identity, configuration, require, SCOPE, OBJECTIVE
from wide_result import FIELDS
from reconcile import read_output


REPORT=HERE.parents[2]/'research/hcsn_owner_wideplus_20261228'
NAMES={'0.1B':'BRIDGE','0.5B':'HALF','1B':'ONE'}
SMALL=set('''scope tree binary lock example additions weights seals identities inputs patch effects rejected
callbacks logits hidden lag journals unchanged_old journal_bytes unmodified_seed_rejections pending_bytes
trials committed intents seconds budgets published activated'''.split())
NO=[
    ['crash',8,'wrong generation or window'],
    ['crash',4,'wrong version binding'],
    ['crash',12,'physical version mismatch'],
    ['resume',8,'wrong generation or window'],
    ['resume',7,'old confirmed frame changed'],
    ['resume',10,'new segment or pending pin changed'],
    ['resume',11,'new segment or pending pin changed']
]


def physical_gates(budgets,weight,small):
    sequence=['before-build','before-weights']+(['generation-1','before-patch','generation-2','recovery']
                                               if small else ['first','recovery'])
    require(len(budgets)==len(sequence),'gate count')
    for n,(name,row) in enumerate(zip(sequence,budgets,strict=True)):
        require(set(row)==set('stage host group visible required'.split()) and row['stage']==name,'budget shape')
        required=(1<<30)+(2 if n<2 else 1)*weight
        require(type(row['visible']) is int and row['visible']>0 and row['required']==required
                and type(row['host']) is int and row['host']>=required,'host gate')
        require(row['group'] is None or type(row['group']) is int and row['group']>=required,'group gate')


def check(size,output,agent,neuron,models):
    src,ns,pins=formulate(size,models)
    ev=ns['evidence']
    weight=ns['WEIGHT_BYTES']
    r=output
    small=size=='0.1B'
    require(set(r)==(SMALL if small else set(FIELDS)|{'budgets'}),'schema')
    require(r['scope']==('0.1B Deno explicit successor' if small else 'offline '+size+' single writer'),'scope')
    require(r['tree']==ns['TREE'] and r['activated'] is r['published'] is False,'no authorization')
    code=ns['adapt'](owners(REPO,agent,ns),ns['guard'])
    require(r['example']=={k:raw_digest(v.encode()).hex() for k,v in code.items()},'research examples')
    physical_gates(r['budgets'],weight,small)
    requests=r['intents' if small else 'seals']
    require(len(set(requests))==len(requests)==16,'intent uniqueness')
    require(all(re.fullmatch('[a-f0-9]{64}',x) for x in [*requests,r['binary'],r['lock']]),'digest')
    require(r['inputs']==ev['inputs'] and r['callbacks']==16 and r['logits']==ev['logit_sha256']
            and r['lag']==ev['prediction_sha256'],'output')
    d,n=SIZES[size]
    frame=8*d*n+208
    require(r['pending_bytes']==frame+608,'intent length')
    require(len(r['committed'])==16 and len(set(v['frame'] for v in r['committed']))==16,'witness count')
    for i,row in enumerate(r['committed']):
        require(set(row)==set('frame anchor journal calls'.split()) and re.fullmatch('[a-f0-9]{64}',row['frame']),
                'frame identity')
        require(row['journal']==pins[i] and row['anchor']==ev['checkpoints'][i],f'prefix {i+1}')
        boundary=8 if small else 7
        require(row['calls']==(i+1 if i<boundary else i-boundary),'call count on recovery')
    if small:
        additions={k:raw_digest(ns['trial_source'](k,(neuron/k).read_bytes())).hex() for k in ns['ORIGINALS']}
        require(r['additions']==additions,'controlled research changes')
        require(r['weights']==[ev['weights'],ev['second']] and r['seals']==[15,15]
                and r['patch']==ev['patch'] and r['effects']==ev['effects'] and r['hidden']==ev['hidden'],
                'active identities')
        require(r['trials']==[['advance',8,8,8,0],['crash',9,1,0,-9],['resume',16,7,8,0]],'restart')
        require(r['journals']==[pins[7],pins[15]] and r['unchanged_old'] is True and
                r['journal_bytes']==[3592,3632],'linked histories')
        require(r['rejected']==NO and r['unmodified_seed_rejections']==2,'mismatch refusals')
        binary=bytes.fromhex(r['binary'])
        old=identity(bytes.fromhex(ev['weights']),bytes.fromhex(ev['head']),binary)
        base=raw_digest(b'hcsn-snapshot-v1',bytes.fromhex(ev['second']),
                        configuration(bytes.fromhex(ev['head2']),2),binary,SCOPE,OBJECTIVE,struct.pack('<Q',2))
        linked=raw_digest(b'hcsn-bridge-denoland/deno-254549617-v1',old,base,
                          r['committed'][7]['frame'].encode(),pins[7].encode())
        require(r['identities']==[old.hex(),linked.hex()] and old!=linked,'workflow, weight and owner link')
        measures=r['seconds']
        require(len(measures)==5,'timing')
    else:
        require(r['trials']==[['crash',8,8,7,-9],['resume',16,8,9,0]],'restart')
        require((r['one_memfd_bytes'],r['memfd_seals'],r['weights'],r['head'])==(weight,15,ev['weights'],ev['head']),
                'sealed weight')
        require((r['matched_checkpoints'],r['journal_bytes'],r['state_bytes'],r['journal'])==
                (16,7048,frame,pins[15]),'state')
        require(len(r['child_seconds'])==2,'timing')
        measures=[r['construction_seconds'],*r['child_seconds'],r['maxrss_kib_parent'],
                  r['maxrss_kib_children_including_build']]
    require(all(type(v) in (float,int) and math.isfinite(v) and v>0 for v in measures),'positive measures')
    return dict(size=size,parameters=weight//4,one_weight_bytes=weight,forward_count=16,
                stopped_after=9 if small else 8,recovery_callbacks=0,matched_logits=448,matched_lags=128,
                matched_prefixes=16,total_intent_bytes=16*(frame+608),all_state_bytes=16*frame,
                confirmations_bytes=512,independent_journals=r['journals'] if small else [pins[-1]],
                old_seed_rejections=2 if small else 0,guard_refusals=len(NO) if small else 0,
                suffix_sha256=raw_digest(suffix(src,size)).hex(),recurrent_rebuild_in_this_check=False,
                recurrent_proof=NAMES[size]+'_FULL.json',
                production_authority=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('size',choices=SIZES)
    p.add_argument('models',type=Path)
    p.add_argument('agent',type=Path)
    p.add_argument('neuron',type=Path)
    p.add_argument('--result',type=Path)
    a=p.parse_args()
    raw=read_output(a.result or REPORT/(NAMES[a.size]+'.json'))
    print(json.dumps(check(a.size,raw,a.agent,a.neuron,a.models),indent=2))
