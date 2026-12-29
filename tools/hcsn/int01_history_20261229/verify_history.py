"""Independently bind typed history, HIA batches and packed physical outputs on the new main tree."""
import argparse
import json
from pathlib import Path
import re
from history_job import HEAD,NEW_BASE,HISTORY,PREVIOUS,OUT,core,package,install,job,need,sha
import verify_native as native
from verify_native import read,ZERO

INDEX='71ab20b893e6bc5bd96cff1623d1fda6d963ab6db2ce69581f87c5a5042bf01b'


def sources(repo,old,later,history,assets,library):
    item=read(OUT/'JOB.json')
    tree=read(OUT/'TREE.json')
    parent=read(core.OUT/'SMALL_TREE.json')
    need(tree['parent_tree']==parent['index_sha256']==PREVIOUS and tree['parent_main']==parent['main']
         and tree['before']==NEW_BASE and tree['main']==HEAD and tree['tree_files']==187
         and item['tree']==tree['index_sha256']==INDEX and item['size']=='0.1B','history selection')
    before=parent['files']
    now=tree['files']
    need(set(now)==set(before)-{HISTORY} and {k for k,v in now.items() if v!=before[k]}=={job.LIVE}
         and not set(now).intersection(tree['upstream']) and len(tree['upstream'])==3
         and tree['excluded_history']==before[HISTORY]['tree']!=tree['upstream'][HISTORY],'upstream intact')
    if any(k is not None for k in (old,later,history,assets,library)):
        need(old and later and history and bool(assets)==bool(library),'arguments')
        if assets:
            got,peer,plan,payload=package(repo,old,later,history,assets,library)
            need(item==dict(size='0.1B',tree=INDEX,worker=sha(peer),plan=sha(plan),
                            script=sha(payload),bytes=len(payload)),'private package digest')
        else:
            got=install(repo,old,later,history)[2]
        need(got==tree,'installed tree')
    return item,tree


def fresh(repo,tree,item):
    b=(OUT/'HISTORY.log').read_bytes()
    need(b.count(b'RESULT ')==1 and all(k not in b for k in [b'/home/',b'/tmp/',b'/workspace/']),'one run')
    t=json.loads(b.split(b'RESULT ')[1])
    old=json.loads((core.OUT/'SMALL.log').read_bytes().split(b'RESULT ')[1])
    need(t['main']==HEAD and t['tree_index']==INDEX and t['tree_count']==187 and
         t['patch']==tree['patch_sha256'] and t['base_index']==NEW_BASE,'new tree')
    for k in ['command','source_manifest','lock','rust','status','production','activation','temporary_tree_removed',
              'workspace_tests','robust','counts','skip_names','new_and_related','all_names_sha256']:
        need(t[k]==old[k],k)
    need(t['passed']==1 and t['failed']==t['warnings']==t['ignored']==t['measured']==0 and t['filtered']==348,
         'single exact test')
    d=t['diagnostics']
    need(d['listed']==349 and d['exact_name']==job.CASE and d['test_args']==old['diagnostics']['test_args']
         and re.fullmatch('[0-9a-f]{64}',d['all_listed']) and d['all_listed']!=native.TOTAL_NAMES
         and d['temporary_home'] and not d['persistence_qualification'] and d['build_medium']!='tmpfs','scope')
    e=d['exact']
    need(e['returncode']==0 and e['started']==1 and e['nested_count']==0 and not e['stop']
         and e['tmpfs'] and e['temporary_cases_removed'] and e['slowest_observed']==job.CASE
         and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20,'scope')
    previous,plan,_=native.observed(repo,'SMALL')
    obs=d['observed']
    for k in ['size','worker','plan','event_root','readbacks','replays','starts','trace_reopens',
              'old_schema_refusals','trace_config','normalization']:
        need(obs[k]==previous[k],k)
    need(obs['plan']==item['plan'] and obs['worker']==item['worker'] and obs['finish']['ok']
         and obs['finish']['calls']==obs['finish']['commits']==32,'real events')
    return obs,plan,dict(test_seconds=e['elapsed'],job_seconds=t['elapsed_seconds'],listed_sha256=d['all_listed'])


def history_check(obs,rows):
    history=obs['history']
    need(len(history)==2 and len(rows)==64,'two generations')
    seq=native.unwrap(obs['native']['schedule'],125000)
    need(len(seq)==840,'total vector count')
    for i,probe in enumerate(history):
        need(probe['generation']==i+1 and probe['temporal']==32 and probe['groups']==[56,56],'per-generation census')
        need(probe['negative']==['latest_head','wrong_chain','duplicate','too_many'],'rejection set')
        need(probe['negative_vectors']==30 and probe['positive_vectors']==[30,30],'three full sets of trace work')
        l,r=probe['native_range']
        need([l,r]==[300+420*i,390+420*i] and seq[l:r]==bytes(range(30*i,30*(i+1)))*3,'history HIA sequence')
        need(all(re.fullmatch('[0-9a-f]{64}',probe[k]) and probe[k]!=ZERO
                 for k in ['head_digest','disk','all_digest','reversed_trace']),'history identities')
        reverse=bytearray()
        for record in reversed(rows[32*i:32*(i+1)]):
            reverse.extend(bytes.fromhex(record['checkpoint']))
            for x in record['trace_q61']:
                reverse.extend(int(x).to_bytes(16,'big',signed=True))
        need(len(reverse)==32*(32+128) and sha(reverse)==probe['reversed_trace'],'all historical states')
    need(history[-1]['disk']==obs['finish']['anchor'] and history[0]['head_sequence']==history[1]['head_sequence']
         and history[-1]['head_sequence']>=112,'final witness')
    need(all(history[0][key]!=history[1][key] for key in ['head_digest','disk','all_digest','reversed_trace']),
         'different generations')
    return dict(checked_historical=224,sparse=160,temporal=64,ordered_q61_terms=512,successful_batches=4,
                negative_queries=8,verified_history_vector_batches=180,head_sequences=[x['head_sequence'] for x in history])


def verify(repo,old=None,later=None,history=None,assets=None,library=None):
    item,tree=sources(repo,old,later,history,assets,library)
    obs,plan,result=fresh(repo,tree,item)
    ref=native.reference('SMALL',plan,obs)
    rows,updates=native.decode(obs,ref,16)
    abi=list(native.abi_rows('0.1B',updates,steps=16))
    raw=b''.join(job.canonical(x)+b'\n' for x in abi)
    need(raw==(native.PARENT/'LONG_ABI.jsonl').read_bytes(),'same numerical trajectories')
    schedule=native.audit_schedule(obs['native'],abi,history_scans=3)
    data=history_check(obs,rows)
    native.validate_preflight('SMALL',abi,native.ablate(rows))
    timing=native.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes')],
                        32,'0.1B')
    result.update(main=HEAD,tree=INDEX,forwards=32,committed=224,replays=224,readbacks=224,worker=timing,
                  history=data,abi_sha256=sha(raw),native=schedule,production=False,workspace_suite=False)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','history','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.history,a.assets,a.library),indent=2))
