"""Reconstruct the source pins, numerical lineage, wide input and complete BE vectors."""
import argparse
import json
from pathlib import Path
import re
import struct

from v2_job import HERE,OUT,HEAD,SOURCE,package,selection,job,need,sha,checked
from supplement import extended
from impact import impact
from trace_math import Q,F,abi_rows,decode,trace_check
from verify_live import CASES,NAMES,ARTIFACT,PARENT_HOST,compare
from verify_precision import verify_link
from hostbundle import RUST_CASE

INDEX='0d3acb46c4174d29e9ccc20209b4dcb038e4b3bbe3f99394080d5788b4843831'
TOTAL_NAMES='7f8b174e875c2556ebf9a2818ddcbac8ddebcf47609e9b1b50413bb76aaf1a79'


def read(p):
    return json.loads(p.read_bytes())


def upstream_tests(later):
    root=later/'codex-rs/hepta-neuron/src'
    tests=[]
    for file,namespace in [('temporal_trace_v2_tests','temporal_trace_v2::tests'),
                           ('temporal_trace_v2_oracle_tests','temporal_trace_v2::tests::oracle'),
                           ('cell_temporal_v2_journal_tests','cell_journal::tests::temporal::v2'),
                           ('cell_temporal_v2_mixed_tests','cell_journal::tests::temporal::v2::mixed')]:
        source=(root/(file+'.rs')).read_text()
        for name in re.findall(r'^#\[test\]\s+fn ([a-zA-Z0-9_]+)\(',source,re.M):
            tests.append(namespace+'::'+name)
    need(len(set(tests))==len(tests)==13,'V2 unit tests')
    return sorted(tests)


def inventory(repo,old,later,assets):
    manifest=read(OUT/'JOBS.json')
    tree=read(OUT/'TREE.json')
    previous=read(job.OUT/'TREE.json')
    need(tree['main']==HEAD and tree['previous_live']==previous['index_sha256']==ARTIFACT
         and tree['before']==SOURCE and tree['index_sha256']==INDEX and tree['tree_files']==186,'source pins')
    need(set(tree['files'])==set(previous['files']) and
         {k for k in tree['files'] if tree['files'][k]!=previous['files'][k]}==
         {job.NEW,job.LIVE,'hepta-neuron/src/cell_next_snapshot.rs'},'three test changes')
    need(set(tree['upstream_blobs']).isdisjoint(tree['files']),'preserved upstream')
    need(set(manifest)==set(CASES),'all model scales')
    need((old is None)==(later is None) and (old or not assets),'both source trees required')
    if old:
        need(impact(repo,old,later)==read(OUT/'IMPACT.json'),'original integration audit')
        _,_,installed,_=selection(repo,old,later)
        need(installed==tree and read(OUT/'ADDED_TESTS.json')==upstream_tests(later),'source reconstruction')
    evidence=read(OUT/'IMPACT.json')
    need(evidence['phases']['previous_live']['index']==tree['unadapted']
         and evidence['phases']['adapted_live']['index']==INDEX
         and evidence['phases']['previous_six']['files']==184 and evidence['upstream_overlaps']==[],
         'isolation')
    for label,size in CASES.items():
        prior=read(job.OUT/f'{label}_INPUT.json')
        item=manifest[label]
        known=read(repo/'research/hcsn_int01_wide_20261229/JOBS.json')['WIDE_'+label]
        need([known[k] for k in ['plan','worker']]==[item[k] for k in ['plan','worker']],'same peer')
        prior['worker']=item['worker']
        need(sha(job.canonical(prior))==item['plan'] and item['tree']==INDEX,'inputs')
        need(item['worker']!=read(job.OUT/'JOBS.json')[label]['worker'],'wide identity')
        if assets:
            build=package if size=='0.1B' else extended
            current,peer,plan,script=build(repo,old,later,assets,size)
            need(sha(peer)==item['worker'] and sha(plan)==item['plan'] and sha(script)==item['script']
                 and len(script)==item['bytes'] and current==tree,'replay payload')
    return manifest,tree


def suite(d):
    x=d['separate_suite']
    need(x['passed']==345 and x['failed']==x['ignored']==x['measured']==0 and x['filtered']==2
         and x['excluded']==sorted([job.CASE,RUST_CASE]),'suite exclusion')
    need(x['v2_tests']==13 and x['added']==job.index_id(read(OUT/'ADDED_TESTS.json'))
         and x['previous_inventory']==NAMES and x['all_names']==TOTAL_NAMES,'name additions')
    need(x['passed_names']=='c6c394cbe43fb6e4ae2016e8548cf55de83323b10fb5ed6f080194ce707b3768','suite results')
    s=x['diagnostics']
    need(s['started']==345 and s['nested_count']==1 and not s['stop'] and s['returncode']==0
         and s['tmpfs'] and s['temporary_cases_removed'] and s['sampled_peak_bytes']<=256<<20,'suite scope')
    return dict(passed=345,added=13,filtered=2,seconds=s['elapsed'],passed_names=x['passed_names'])


def verify_structure(t,tree,base,label,item,*,artifact=INDEX):
    for key in ['command','source_manifest','lock','rust','status','production','activation',
                'temporary_tree_removed','workspace_tests','robust']:
        need(t[key]==base[key],key)
    need(t['main']==HEAD and t['base_index']==SOURCE and t['tree_index']==tree['index_sha256']==artifact
         and t['tree_count']==186 and t['patch']==tree['patch_sha256'],'installed revision')
    need(t['passed']==1 and t['filtered']==346 and t['failed']==t['ignored']==t['measured']==0
         and t['warnings']==0 and t['counts']=={'cell_journal':1} and not t['skip_names']
         and t['new_and_related']==[job.CASE] and t['all_names_sha256']==job.index_id([[job.CASE,'ok']]),
         'targeted test')
    d=t['diagnostics']
    need(d['listed']==347 and d['all_listed']==TOTAL_NAMES and d['exact_name']==job.CASE
         and d['temporary_home'] and not d['persistence_qualification'] and
         d['test_args']==['--test-threads=1','--color','never','--format','pretty','--exact',job.CASE],
         'scope')
    need(('separate_suite' in d)==(label=='HALF'),'separate non-physical stage')
    e=d['exact']
    need(e['returncode']==0 and e['started']==1 and e['nested_count']==0 and not e['stop']
         and e['tmpfs'] and e['temporary_cases_removed'] and e['slowest_observed']==job.CASE
         and e['elapsed']>0 and e['sampled_peak_bytes']<=256<<20,'exact monitor')
    obs=d['observed']
    need(obs['worker']==item['worker'] and obs['plan']==item['plan'] and obs['size']==CASES[label],'input job')
    return obs


def verify_job(t,tree,base,label,item):
    obs=verify_structure(t,tree,base,label,item)
    need(('trace_frames' in obs)==(label=='SMALL'),'transport')
    reference=read(job.OUT/f'WIDE_{label}.json')['wide']
    verify_link(reference,obs['records'])
    trace,terms=trace_check(obs,reference)
    return trace,terms


def guard_abi(payload,*,long=False):
    rows=[json.loads(row) for row in payload.splitlines()]
    inputs=bytearray()
    results=bytearray()
    need(len(rows)==(480 if long else 96),'all updates')
    stride=240 if long else 16
    for i,row in enumerate(rows):
        size='0.1B' if long else list(CASES.values())[i//32]
        g,offset=divmod(i%(2*stride),stride)
        step,r=divmod(offset,16)
        need((row['size'],row['generation'],row['index'],row['partition'],row['lane'])==
             (size,1+g,2+step,1+r//8,r%8),'ABI order')
        src=bytes.fromhex(row['input_hex'])
        target=bytes.fromhex(row['output_hex'])
        need(len(src)==40 and len(target)==24,'ABI lengths')
        prev=int.from_bytes(src[:16],'big',signed=True)
        drive,tau,dt=struct.unpack('>qQQ',src[16:])
        need(abs(prev)<=8*Q*F and abs(drive)<=8*Q and 0<tau<=86400000000 and 0<dt<1<<64,'ABI domain')
        x=int.from_bytes(target[:16],'big',signed=True)
        p=struct.unpack('>q',target[16:])[0]
        # Direct signed interval residual, independent of the producer's quotient.
        numerator=prev*tau+drive*F*dt
        residue=numerator-x*(tau+dt)
        need(abs(residue)<tau+dt and residue*numerator>=0,'Q61 direct remainder')
        need(abs(x-p*F)<F and x*(x-p*F)>=0,'Q24 direct remainder')
        inputs.extend(src)
        results.extend(target)
    return dict(input_sha256=sha(inputs),output_sha256=sha(results),jsonl_sha256=sha(payload),events=len(rows))


def check(repo,old=None,later=None,assets=None):
    manifest,tree=inventory(repo,old,later,assets)
    base=json.loads(checked(repo/'research/hcsn_int01_host_main_20261229/HOST.json',PARENT_HOST))
    out={}
    combined=b''
    for label,size in CASES.items():
        raw=(OUT/f'{label}.log').read_text()
        need(raw.count('RESULT ')==1,'one result')
        t=json.loads(raw.split('RESULT ')[1])
        summary,terms=verify_job(t,tree,base,label,manifest[label])
        d=t['diagnostics']
        obs=d['observed']
        original=read(repo/f'research/hcsn_physical_frames_20261229/{size}.json')
        stage=compare(obs,original)
        expanded=b''.join(job.canonical(row)+b'\n' for row in abi_rows(size,terms))
        need(expanded==(OUT/f'{label}_ABI.jsonl').read_bytes(),'ABI actuals')
        combined+=expanded
        summary.update(size=size,forwards=stage['real_forwards'],committed=stage['committed_reads'],
                       readbacks=stage['shared_readbacks'],replays=stage['replays'],
                       physical_forward_micros=stage['worker_forward_micros'],
                       service_micros=stage['worker_service_micros'],worker_peak_bytes=stage['worker_max_hwm_bytes'],
                       test_seconds=d['exact']['elapsed'],job_seconds=t['elapsed_seconds'])
        if label=='HALF':
            extra=suite(d)
        out[label]=summary
    need(combined==(OUT/'ABI.jsonl').read_bytes(),'concatenated BE export')
    return dict(index=INDEX,runs=out,separate_suite=extra,abi=guard_abi(combined),
                production=False,machine_reboot=False,clock_is_test_fixture=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    for name in ('old','later','assets'):
        p.add_argument('--'+name,type=Path)
    a=p.parse_args()
    print(json.dumps(check(a.repo,a.old,a.later,a.assets),indent=2))
