"""Verify exact source identity and qualified regression names without a Rust compiler."""
import argparse
from collections import Counter
from pathlib import Path
import re
import json
import tempfile
from diagnostics import PARENT,CHILD
from port import COLD_MARKER, BASE, OTHER, HEAD, ROBUST, ROOT, HERE, RECORD, export, read, need
from job import blob_id,checked_index,index_id,apply_delta,sha


def pinned_source(main,other):
    for name in ['hepta-neuron/Cargo.toml','hepta-infer-core/Cargo.toml','hepta-types/Cargo.toml',
                 'hepta-types/src/cell_role.rs',ROOT+'cell_update.rs',ROOT+'cell_test_support.rs']:
        need(read(main/name,BASE[name])==read(other/name,BASE[name]),name)
    for name,pin in OTHER.items():
        read(other/name,pin)


def inspect_tree(manifest,patch,learn,cold=False):
    need(manifest['main']==HEAD and manifest['robust']==ROBUST and manifest['patch_sha256']==sha(patch),'manifest')
    need(len(BASE)==manifest['base_files']==165,'baseline')
    expected=dict(BASE)
    exact=[]
    for k,row in manifest['files'].items():
        need(re.fullmatch(ROOT+'[a-z_]+\\.rs',k) and row['main']==BASE.get(k) and row['robust']==OTHER.get(k),k)
        need(re.fullmatch('[0-9a-f]{40}',row['tree']) and re.fullmatch('[0-9a-f]{64}',row['sha256']),k)
        if row['tree']==row['robust']:
            exact.append(k)
        expected[k]=row['tree']
    need(len(expected)==manifest['tree_files']==177+int(learn)+int(cold),'unexpected source files')
    need(index_id(expected)==manifest['index_sha256'],'wrong tree')
    changes=re.findall(r'^diff --git a/codex-rs/(.*?) b/codex-rs/(.*?)$',patch.decode(),re.M)
    need(changes==[(k,k) for k in sorted(manifest['files'])],'diff paths')
    names=re.findall(r'^\+#\[test\]\n\+fn (\w+)\(',patch.decode(),re.M)
    need(len(names)==len(set(names))==26+2*int(learn)+int(cold),'added test count')
    if learn:
        need(manifest['files'][ROOT+'cell_next_snapshot.rs']['sha256']==sha((HERE/'cell_next_snapshot.rs').read_bytes()+(COLD_MARKER.encode() if cold else b'')),
             'successor tests')
    if cold:
        need(manifest['files'][ROOT+'cell_cold.rs']['sha256']==sha((HERE/'cell_cold.rs').read_bytes()),
             'cold process tests')
    return expected,names,exact


def verified_run(row):
    prefix=['cargo','test','-p','codex-hepta-neuron','--lib','--offline','-j','1']
    need(row['command']==prefix+['--no-run'],'compile command')
    d=row['diagnostics']
    need(d['test_args']==['--test-threads=1','--color','never','--format','pretty'],'runtime command')
    need(d['build_medium'] not in ('tmpfs','ramfs','devtmpfs') and d['temporary_home']
         and not d['persistence_test'],'storage or qualification scope')
    need((d['file_limit_mib'],d['sampled_budget_mib'],d['reserve_mib'])==(128,256,512),'resource plan')
    need(d['listed']==row['passed']+row['ignored'] and d['listed']>0,'list count')
    need(d['suite']['started']==d['listed'] and d['exact']['started']==1,'rerun count')
    need(d['exact_name']==d['suite']['slowest_observed']==d['exact']['slowest_observed']
         and d['exact_name'] not in row['skip_names'] and d['exact_name'].split('::')[0] in row['counts'],'replay')
    need((d['nested_parent'],d['nested_child'])==(PARENT,CHILD)
         and d['suite']['nested_count']==1 and d['exact']['nested_count']==int(d['exact_name']==PARENT),
         'nested job')
    for mode in ['suite','exact']:
        event=d[mode]
        need(event['returncode']==0 and not event['stop'] and event['temporary_cases_removed'],'run outcome')
        need(0<=event['sampled_peak_bytes']<=d['sampled_budget_mib']*1024*1024,'resource bound')
        need(0<=event['observed_seconds']<=event['elapsed'],'time bound')


def verify_execution(row,manifest,names):
    need(row['main']==HEAD and row['robust']==ROBUST and row['base_index']==index_id(BASE),'wrong base')
    need(row['tree_count']==manifest['tree_files'] and row['tree_index']==manifest['index_sha256']
         and row['patch']==manifest['patch_sha256'],'tree')
    verified_run(row)
    need(row['status']=='ok' and not row['failed'] and not row['filtered']
         and row['passed']==sum(row['counts'].values()) and row['ignored']==len(row['skip_names']),'test run')
    need(not any(row[k] for k in ['production','activation','workspace_tests']) and row['temporary_tree_removed'],'scope')
    need(all(re.fullmatch('[0-9a-f]{64}',row[k]) for k in ['lock','source_manifest','all_names_sha256']),'report')
    actual=[s.split('::')[-1] for s in row['new_and_related']]
    need(all(actual.count(x)==1 for x in names),'new test missing')
    return dict(tests=row['passed'],failures=row['failed'],ignored=row['ignored'],new=len(names),
                new_modules=dict(sorted(Counter('::'.join(s.split('::')[:-1])
                                              for s in row['new_and_related'] if s.split('::')[-1] in names).items())))


def materialized(main,other,learn,manifest,delta,cold=False):
    pinned_source(main,other)
    source,computed,meta=export(main,other,learn,cold)
    need(delta==computed and json.loads(meta)==manifest,'regenerated')
    with tempfile.TemporaryDirectory() as tmp:
        where=Path(tmp)
        for name,rec in manifest['files'].items():
            if rec['main'] is not None:
                path=where/name
                path.parent.mkdir(exist_ok=True,parents=True)
                path.write_bytes(read(main/name,BASE[name]).encode())
        apply_delta(where,delta)
        for name,data in source.items():
            need((where/name).read_bytes()==data.encode(),name)


def evaluate(main=None,other=None):
    interval=json.loads((RECORD/'MAIN_INTERVAL.json').read_bytes())
    need(interval['main']==HEAD and interval['baseline']=='b46b15eb8009597e4dda0f06fd6603537869bed5'
         and interval['status']=='ahead' and interval['ahead']==12 and interval['behind']==0
         and len(interval['files'])==107,'interval')
    need(not any(re.match('codex-rs/hepta-(types|neuron|infer-core)/',p) for p in interval['files']),'main changed')
    previous=None
    runs={}
    for label,learn,cold in [('INT',False,False),('LEARN',True,False),('COLD',True,True)]:
        folder=RECORD/label
        tree=json.loads((folder/'TREE.json').read_bytes())
        patch=(folder/'COMMON.patch').read_bytes()
        index,names,exact=inspect_tree(tree,patch,learn,cold)
        if main and other:
            materialized(main,other,learn,tree,patch,cold)
        result=json.loads((RECORD/(label+'.json')).read_bytes())
        report=(folder/'stdout.log').read_text()
        need(report.count('RESULT ')==1 and json.loads(report.split('RESULT ')[1])==result,'stdout')
        need('TESTS '+str(result['diagnostics']['listed'])+' build_seconds ' in report,'listing')
        record=verify_execution(result,tree,names)
        runs[label]=dict(**record,files=len(index),base_retained=sum(index[k]==v for k,v in BASE.items()),
                         exact_robust=len(exact),changed=len(tree['files']),digest=index_id(index))
        if previous:
            old,first=previous
            changes=[k for k,v in index.items() if v!=old.get(k)]
            need(sorted(changes)==[ROOT+('cell_cold.rs' if cold else 'cell_mixed_journal_tests.rs'),ROOT+'cell_next_snapshot.rs'],'unexpected change')
            need(result['passed']==first['passed']+(1 if cold else 2) and result['lock']==first['lock']
                 and result['source_manifest']==first['source_manifest'],'qualification profiles')
        previous=index,result
    return dict(base=index_id(BASE),verified=runs,ordinary_owner_activated=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--main',type=Path)
    p.add_argument('--robust',type=Path)
    a=p.parse_args()
    need(bool(a.main)==bool(a.robust),'supply both roots or neither')
    print(json.dumps(evaluate(a.main,a.robust),indent=2))
