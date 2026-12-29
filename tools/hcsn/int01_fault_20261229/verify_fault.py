"""Read the host results, including the exact comparison site that first rejected the bad state."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fault_job import cache,core,parent,OUT,BASE,KERNEL,GUARD,ORIGINAL_GUARD,LIBRARY,job,worker,package,install,sha,need
import verify_cache as previous
import verify_history as history
import verify_native as native
from verify_native import read,ZERO
from transport import packets

INDEX='cbf3bda4cbd1e67584bdd94548c06f75a853b1a6fc2f7edabc55981f43681ed5'


def inputs(repo,old,later,typed,assets,library):
    tree=read(OUT/'TREE.json')
    item=read(OUT/'JOB.json')
    old_tree=read(cache.OUT/'TREE.json')
    old_item=read(cache.OUT/'JOB.json')
    need(tree['parent_cache']==old_tree['index_sha256']==BASE and tree['before']==parent.NEW_BASE and
         tree['main']==parent.HEAD and item['tree']==tree['index_sha256']==INDEX and tree['tree_files']==187,
         'source pins')
    need(set(old_tree['files'])|{GUARD}==set(tree['files']) and
         {k for k,v in tree['files'].items() if v!=old_tree['files'].get(k)}=={KERNEL,job.LIVE,GUARD} and
         tree['files'][GUARD]['main']==ORIGINAL_GUARD and
         tree['upstream']==old_tree['upstream'] and not set(tree['upstream']).intersection(tree['files']),
         'diagnostic branch and observer')
    need(item['service']==sha(worker()) and all(item[k]==old_item[k] for k in ['size','worker','plan']),
         'original physical worker')
    if any(x is not None for x in [old,later,typed,assets,library]):
        need(old and later and typed and bool(assets)==bool(library),'source and asset roots')
        if assets:
            got,model,plan,script=package(repo,old,later,typed,assets,library)
            need(item==dict(size='0.1B',tree=INDEX,worker=sha(model),plan=sha(plan),script=sha(script),
                            bytes=len(script),service=sha(worker())),'test payload')
        else:
            got=install(repo,old,later,typed)[2]
        need(got==tree,'source assembly')
    return tree


def actual(repo,tree):
    t=previous.read_result(OUT/'FAULT.log')
    ref=previous.read_result(cache.OUT/'PAIRED.log')
    for k in ['main','tree_count','base_index','command','source_manifest','lock','rust','status','production',
              'activation','temporary_tree_removed','workspace_tests','robust','counts','skip_names',
              'new_and_related','all_names_sha256','passed','failed','filtered','measured','ignored','warnings']:
        need(t[k]==ref[k],k)
    need(t['passed']==1 and t['warnings']==0 and t['filtered']==348 and t['tree_index']==INDEX
         and t['patch']==tree['patch_sha256'],'test qualification')
    d=t['diagnostics']
    for k in ['listed','all_listed','exact_name','test_args','temporary_home','persistence_qualification']:
        need(d[k]==ref['diagnostics'][k],k)
    e=d['exact']
    need(d['listed']==349 and d['exact_name']==job.CASE and e['returncode']==0 and e['started']==1
         and e['nested_count']==0 and not e['stop'] and e['tmpfs'] and e['temporary_cases_removed']
         and e['slowest_observed']==job.CASE and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20
         and d['build_medium']!='tmpfs','test scope')
    obs=d['observed']
    baseline,plan,_=previous.actual(repo,read(cache.OUT/'TREE.json'))
    for k in ['size','worker','plan','event_root','readbacks','replays','starts','trace_reopens',
              'old_schema_refusals','trace_config','normalization']:
        need(obs[k]==baseline[k],k)
    need(obs['finish']['ok'] and obs['finish']['calls']==obs['finish']['commits']==32,'physical steps')
    need(native.unwrap(obs['native']['schedule'],125000)==native.unwrap(baseline['native']['schedule'],125000)
         and obs['native']['transcript']==baseline['native']['transcript'],'same primary calls')
    return obs,plan,dict(test_seconds=e['elapsed'],job_seconds=t['elapsed_seconds'],listed_sha256=d['all_listed'])


def decode(obs):
    raw=native.unwrap(obs['fault_b64z'],16384)
    cases=json.loads(raw)
    need(raw==job.canonical(cases) and sha(raw)==obs['fault_sha256'],'canonical child records')
    return cases


def inspect_panels(obs,rows,panels):
    wire=read(OUT/'WIRE.json')
    need(len(panels)==2 and len(wire['generations'])==2 and wire['artifact']==LIBRARY
         and wire['service']==sha(worker()) and wire['normal_mode_rejects_fault'] and not wire['host'],'scope')
    for g,panel in enumerate(panels):
        q=packets(g)[2]
        need(q==wire['generations'][g],'independent original values')
        group=rows[g*32:(g+1)*32]
        need(panel['generation']==g+1 and panel['request_sequence']==4 and len(panel['runs'])==3,'query identity')
        need(group[2]['trace_q61'][0]==q['old'] and group[2]['projection_q24'][0]==q['projection'],'fault site')
        for i,(mode,detectors) in enumerate([('guard',[1,0,8,0]),('journal',[0,1,9,1]),('clean',[0,0,112,0])]):
            report=panel['runs'][i]
            trial=report['trial']
            need(trial['mode']==mode and trial['detectors']==detectors,'first rejecting layer')
            need(report['disk']==obs['history'][g]['disk'] and trial['calls']==240,'disk and warmup')
            if mode=='clean':
                need(trial['receipt']==q['clean_receipt'] and trial['hits']==30 and report['status']=='recovered'
                     and report['first']==group[0]['checkpoint'],'cold recovery')
                final=report['latest']
                need(len(final)==7 and all(len(bytes.fromhex(x))==32 and x!=ZERO for x in final)
                     and final[1:3]==[row['checkpoint'] for row in group[-2:]],'all current scopes')
            else:
                need(trial['receipt']==q['bad_receipt'] and trial['hits']==1 and
                     report['status']=='JournalCorrupt->CommitUncertain' and report['first']==''
                     and not report['latest'],'rejected same bit and fenced')
            pair=trial['digest_pair']
            if mode=='journal':
                need(len(pair)==2 and pair[0]==group[2]['checkpoint'] and pair[0]!=pair[1]!=ZERO
                     and len(bytes.fromhex(pair[1]))==32,'failing commit digest')
            else:
                need(pair==[],'no spurious digest mismatch')
    return dict(child_processes=6,single_worker_processes=6,guard_rejections=2,journal_rejections=2,
                fenced=4,clean_reopens=2,latest_heads_verified=14,early_queries_recovered=2,
                child_native_scalar_calls=6*240,mutated_cache_hits=4,clean_cache_hits=60,
                projected_changes=0,model_calls_in_children=0,checksum_unchanged=True)


def verify(repo,old=None,later=None,typed=None,assets=None,library=None):
    tree=inputs(repo,old,later,typed,assets,library)
    obs,plan,result=actual(repo,tree)
    ref=native.reference('SMALL',plan,obs)
    rows,updates=native.decode(obs,ref,16)
    abi=list(native.abi_rows('0.1B',updates,steps=16))
    raw=b''.join(job.canonical(x)+b'\n' for x in abi)
    need(raw==(native.PARENT/'LONG_ABI.jsonl').read_bytes(),'same physical signals')
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'service.py').write_bytes(worker())
        with patch.object(native,'HERE',folder):
            schedule=native.audit_schedule(obs['native'],abi,history_scans=3)
    need(schedule==read(parent.OUT/'CHECK.json')['native'],'all original evaluations')
    history_summary=history.history_check(obs,rows)
    panels=decode(obs)
    need(panels==read(OUT/'CHILDREN.json'),'children materialization')
    counts=inspect_panels(obs,rows,panels)
    timing=native.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes')],
                        32,'0.1B')
    pair=previous.endpoints(obs['native']['paired'])
    result.update(main=parent.HEAD,tree=INDEX,forwards=32,committed=224,replays=224,readbacks=224,worker=timing,
                  history=history_summary,abi_sha256=sha(raw),parent_native_calls=pair['combined_assessment_calls'],
                  children=counts,production=False,workspace_suite=False)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','history','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.history,a.assets,a.library),indent=2))
