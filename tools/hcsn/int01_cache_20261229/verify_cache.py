"""Check the actual paired Rust run and attribute logical work separately from physical HIA calls."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from cache_job import parent,core,OUT,BASE,KERNEL,LIBRARY,job,worker,package,install,sha,need
import verify_history as history
import verify_native as native
from verify_native import read

INDEX='30ab03b535ec82d7355dc5bbbc6e1d0e2c9062538cd86f014c35d4d0bc1a5c71'


def inputs(repo,old,later,typed,assets,library):
    tree=read(OUT/'TREE.json')
    item=read(OUT/'JOB.json')
    parent_tree=read(parent.OUT/'TREE.json')
    parent_item=read(parent.OUT/'JOB.json')
    need(tree['parent_history']==parent_tree['index_sha256']==BASE and tree['before']==parent.NEW_BASE
         and tree['main']==parent.HEAD and tree['tree_files']==187 and item['tree']==tree['index_sha256']==INDEX,
         'fixed tests')
    need(set(tree['files'])==set(parent_tree['files']) and
         {k for k,v in tree['files'].items() if v!=parent_tree['files'][k]}=={KERNEL,job.LIVE}
         and tree['upstream']==parent_tree['upstream'] and not set(tree['upstream']).intersection(tree['files']),
         'two trial files')
    need(item['service']==sha(worker()) and all(item[k]==parent_item[k] for k in ['size','worker','plan']),
         'model and peer')
    if any(x is not None for x in [old,later,typed,assets,library]):
        need(old and later and typed and bool(assets)==bool(library),'source and asset pairs')
        if assets:
            got,model,plan,script=package(repo,old,later,typed,assets,library)
            need(item==dict(size='0.1B',tree=INDEX,worker=sha(model),plan=sha(plan),script=sha(script),
                            bytes=len(script),service=sha(worker())),'private job')
        else:
            got=install(repo,old,later,typed)[2]
        need(got==tree,'source index')
    return tree


def read_result(path):
    b=path.read_bytes()
    need(b.count(b'RESULT ')==1 and all(k not in b for k in [b'/tmp/',b'/home/',b'/workspace/']),'single log')
    return json.loads(b.split(b'RESULT ')[1])


def actual(repo,tree):
    t=read_result(OUT/'PAIRED.log')
    ref=read_result(parent.OUT/'HISTORY.log')
    for k in ['main','tree_count','base_index','command','source_manifest','lock','rust','status','production',
              'activation','temporary_tree_removed','workspace_tests','robust','counts','skip_names',
              'new_and_related','all_names_sha256','passed','failed','filtered','measured','ignored','warnings']:
        need(t[k]==ref[k],k)
    need(t['passed']==1 and t['failed']==t['warnings']==0 and t['filtered']==348 and not t['activation']
         and not t['production'] and t['tree_index']==INDEX and t['patch']==tree['patch_sha256'],'single test')
    d=t['diagnostics']
    for k in ['listed','all_listed','exact_name','test_args','temporary_home','persistence_qualification']:
        need(d[k]==ref['diagnostics'][k],k)
    e=d['exact']
    need(d['listed']==349 and d['exact_name']==job.CASE and e['returncode']==0 and e['started']==1
         and e['nested_count']==0 and not e['stop'] and e['tmpfs'] and e['temporary_cases_removed']
         and e['slowest_observed']==job.CASE and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20
         and d['build_medium']!='tmpfs','test scope')
    prior,plan,_=history.fresh(repo,read(parent.OUT/'TREE.json'),read(parent.OUT/'JOB.json'))
    obs=d['observed']
    for k in ['size','worker','plan','event_root','readbacks','replays','starts','trace_reopens',
              'old_schema_refusals','trace_config','normalization']:
        need(obs[k]==prior[k],k)
    need(obs['finish']['ok'] and obs['finish']['calls']==obs['finish']['commits']==32,'real events')
    for k in ('transcript','ordered_decisions','artifact','export','library_source','calls'):
        need(obs['native'][k]==prior['native'][k],k)
    need(native.unwrap(obs['native']['schedule'],125000)==native.unwrap(prior['native']['schedule'],125000),
         'same order')
    return obs,plan,dict(test_seconds=e['elapsed'],job_seconds=t['elapsed_seconds'],listed_sha256=d['all_listed'])


def endpoints(paired):
    details=read(OUT/'REPLAY.json')
    need(details['library']==LIBRARY and details['service']==sha(worker()) and not details['host']
         and details['transcript']==read(parent.OUT/'CHECK.json')['native']['transcript'],'offline protocol')
    output={}
    for index,key in enumerate(('control','active')):
        end=paired[key]
        stats=end['service']
        reference=details['standalone'][index]
        n=index*30
        expected_entries=0 if index==0 else 780
        need(stats['batches']==840 and stats['hits']==expected_entries and stats['capacity']==stats['max_entries']==n
             and stats['arena_bytes']==512*n and stats['epochs']==[dict(generation=1,offset=0),dict(generation=2,offset=420)]
             and stats['phase_counts']==[60,780] and stats['scalar_calls']==8*(840-expected_entries),'logical workload')
        need(all(stats[k]==v for k,v in reference.items() if k!='shallow_bytes'),'independent host replay')
        need(end['served_first']==420 and stats['arena_bytes']<stats['shallow_bytes']<stats['arena_bytes']+1024
             and 0<stats['peak_process_bytes']<=128<<20,'memory and order')
        service=stats['phase_ns']
        wall=end['round_trip_ns']
        need(len(service)==len(wall)==2 and all(type(a)==type(b)==int and 0<a<=b for a,b in zip(service,wall)),
             'phase timing')
        output[key]=dict(scalar_calls=stats['scalar_calls'],replay_hits=stats['hits'],
                         first_scalar_calls=480,replay_scalar_calls=stats['scalar_calls']-480,
                         arena_bytes=stats['arena_bytes'],shallow_bytes=stats['shallow_bytes'],
                         process_hwm=stats['peak_process_bytes'],elapsed_service_ns=service,
                         elapsed_round_trip_ns=wall,service_total_ns=sum(service),round_trip_total_ns=sum(wall))
    a,b=output['control'],output['active']
    output.update(shallow_difference_bytes=b['shallow_bytes']-a['shallow_bytes'],
                  saved_lane_calls=a['scalar_calls']-b['scalar_calls'],
                  service_ratio=round(a['service_total_ns']/b['service_total_ns'],4),
                  round_trip_ratio=round(a['round_trip_total_ns']/b['round_trip_total_ns'],4),
                  combined_assessment_calls=a['scalar_calls']+b['scalar_calls'])
    return output


def verify(repo,old=None,later=None,typed=None,assets=None,library=None):
    tree=inputs(repo,old,later,typed,assets,library)
    obs,plan,result=actual(repo,tree)
    ref=native.reference('SMALL',plan,obs)
    rows,updates=native.decode(obs,ref,16)
    abi=list(native.abi_rows('0.1B',updates,steps=16))
    raw=b''.join(job.canonical(x)+b'\n' for x in abi)
    need(raw==(native.PARENT/'LONG_ABI.jsonl').read_bytes(),'same physical trajectory')
    # Supply the actual transported worker bytes to the previous order checker.
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/'service.py').write_bytes(worker())
        with patch.object(native,'HERE',folder):
            schedule=native.audit_schedule(obs['native'],abi,history_scans=3)
    need(schedule==read(parent.OUT/'CHECK.json')['native'],'all logical evaluations')
    data=history.history_check(obs,rows)
    native.validate_preflight('SMALL',abi,native.ablate(rows))
    timing=native.costs(*[obs[k] for k in ('forward_micros','latency_micros','observed_memory_bytes','process_peak_bytes')],
                        32,'0.1B')
    result.update(main=parent.HEAD,tree=INDEX,forwards=32,committed=224,replays=224,readbacks=224,worker=timing,
                  history=data,abi_sha256=sha(raw),logical_lane_requests=schedule['calls'],
                  paired=endpoints(obs['native']['paired']),production=False,workspace_suite=False)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','history','assets','library'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.old,a.later,a.history,a.assets,a.library),indent=2))
