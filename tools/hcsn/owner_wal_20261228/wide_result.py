"""Recompute each expected wide journal prefix from the original archived projected outputs."""
import argparse
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import sys

from archive import archive, read
from oracle import raw_digest,require
from package import HERE, PREVIOUS
from reconcile import read_output, REPORT
from run import owners
from wide_package import wide_source

FIELDS='''scope binary tree lock example weights one_memfd_bytes memfd_seals head inputs callbacks
logits lag pending_bytes state_bytes journal_bytes trials matched_checkpoints journal committed
seals construction_seconds child_seconds maxrss_kib_parent maxrss_kib_children_including_build
published activated'''.split()


def context(repo, previous):
    ns={}
    exec(compile(wide_source(repo, previous),'<wide host>', 'exec'),ns)
    return ns


def inspect_wide(report,repo,previous,agent,models):
    require(set(report)==set(FIELDS) and report['scope']=='offline 0.1B single writer','report schema')
    ns=context(repo,previous)
    src=ns['adapt'](owners(repo,agent,ns),ns['guard'])
    require(report['example']=={k:raw_digest(raw.encode()).hex() for k,raw in src.items()},'sources')
    require(report['tree']==ns['TREE'] and report['activated'] is False and report['published'] is False,'scope')
    require(report['trials']==[['crash',8,8,7,-9],['resume',16,8,9,0]],'restart')
    seals=report['seals']
    require(len(seals)==len(set(seals))==16 and all(re.fullmatch('[0-9a-f]{64}',z) for z in
            [*seals,report['binary'],report['lock']]),'seals')
    require(len(report['child_seconds'])==2 and all(type(v) in (int,float) and math.isfinite(v) and v>0
            for v in [report['construction_seconds'],*report['child_seconds'],report['maxrss_kib_parent'],
                      report['maxrss_kib_children_including_build']]),'measurements')
    require((report['one_memfd_bytes'],report['memfd_seals'])==(403296368,15),'sealed weight')
    require((report['callbacks'],report['matched_checkpoints'])==(16,16),'coverage')
    journal_pins=[]
    evidence=archive(repo,models,journal_pins)
    require(evidence==read_output(REPORT/'ARCHIVE.json'),'full width fixture')
    for field in ('head','weights','inputs'):
        require(report[field]==evidence[field],field)
    old=json.loads(read(repo/'research/hcsn_owner_tick_20261228/small.jsonl',
        '81ece5ef0c6125304b22883cfbe33d2e013a2cbce4d9b724ca0e9544612b220b').splitlines()[0])
    require(old['logit_sha256']==report['logits'] and old['prediction_sha256']==report['lag'],'all outputs')
    require(report['journal']==evidence['calculated_journal']==journal_pins[-1],'complete journal')
    require(len(report['committed'])==16 and report['journal_bytes']==7048,'journal length')
    require(report['pending_bytes']==197424 and report['state_bytes']==196816,'write sizes')
    frames=[]
    for i,row in enumerate(report['committed']):
        require(set(row)=={'calls','frame','journal','anchor'},'row')
        require(row['journal']==journal_pins[i] and row['anchor']==evidence['checkpoints'][i],'prefix')
        require(row['calls']==(i+1 if i<7 else i-7),'forward count')
        require(re.fullmatch('[a-f0-9]{64}',row['frame']),'frame digest')
        frames.append(row['frame'])
    require(len(set(frames))==16,'frame coverage')
    return dict(size='0.1B',elements=report['one_memfd_bytes']//4,forward_count=16,kill_after=8,
                callback_count_at_recovered_tick=report['committed'][7]['calls'],
                checkpoints_matching_archive=16,independent_journal_prefixes=16,matched_logits=448,
                matched_lag_values=128,total_intent_bytes=report['pending_bytes']*16,
                all_frame_bytes=report['state_bytes']*16,confirmation_bytes=512,
                parent_memfd_writes=1,main_weight_reads_by_children=2,
                independent_rebuild_of_physical_recurrent_frames=False,
                independently_verified_journal=report['journal'],authority=False)


def launch(repo,previous,codex,models,supplement):
    sys.path.insert(0,str(repo.resolve()))
    from tools.hcsn.device_readout_20261228.package import pins as create_profile
    from tools.hcsn.rust_consume_20261228.exercise import basis,prepare,panel_input,quant,SIZES,dig
    helper=repo/'tools/hcsn/rust_consume_20261228/crates.py'
    read(helper,'412bca6134cfa80faa3b9208b589b3ff8d2615c0e31ca043f7ced563bd420c46')
    spec=importlib.util.spec_from_file_location('pinned_crates',helper)
    native=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(native)
    ns=context(repo,previous)
    pins=json.loads((repo/'research/hcsn_rust_consume_20261228/tree.json').read_bytes())
    ns.update(roots=[codex],pins=pins,provided={},files=owners(repo,codex/'hepta-agentd/src',ns),
              materialize=native.materialize,cargo=native.cargo)
    record=create_profile(models,supplement/'drive',repo/'research/hcsn_brier_guard_20261228/reserve/panel.json','0.1B')
    ns['run_physical'](record,dict(basis=basis,prepare=prepare,panel_input=panel_input,quant=quant,SIZES=SIZES,dig=dig))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('agent',type=Path,help='hepta-agentd/src, or codex-rs if --execute is set')
    p.add_argument('models',type=Path)
    p.add_argument('--repo',type=Path,default=HERE.parents[2])
    p.add_argument('--previous',type=Path,default=PREVIOUS)
    p.add_argument('--result',type=Path,default=REPORT/'WIDE.json')
    p.add_argument('--execute',type=Path,help='Supplement root containing drive, explicitly run Rust')
    args=p.parse_args()
    if args.execute:
        launch(args.repo,args.previous,args.agent,args.models,args.execute)
    else:
        print(json.dumps(inspect_wide(read_output(args.result),args.repo,args.previous,args.agent,args.models),indent=2))
