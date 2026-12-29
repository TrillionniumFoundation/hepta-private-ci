"""Compare the exact same Rust consumer and its outputs after applying the selected upstream revision."""
from pathlib import Path
import tempfile
import argparse
import json
from main_job import MAIN,AFTER,BEFORE,OUT,SUCCESSOR,build,sha,blob_id,need,index_id
from hostbundle import OUT as OLD, RUST_CASE
from verify_host import assess
from job import apply_delta


def install(main,prior):
    base,_,tree,combined=build(main,prior)
    need(tree==json.loads((OUT/'TREE.json').read_bytes()),'regenerated source')
    for patches in [[combined],[(prior/'SUCCESSOR.patch').read_bytes(),(OLD/'EXTRA.patch').read_bytes()]]:
        with tempfile.TemporaryDirectory() as tmp:
            where=Path(tmp)
            for k,v in tree['files'].items():
                if v['main'] is not None:
                    raw=(main/'codex-rs'/k).read_bytes()
                    need(blob_id(raw)==v['main']==base[k],k)
                    f=where/k
                    f.parent.mkdir(parents=True,exist_ok=True)
                    f.write_bytes(raw)
            for delta in patches:
                apply_delta(where,delta)
            need({str(f.relative_to(where)) for f in where.rglob('*.rs')}==set(tree['files']),'files')
            for k,v in tree['files'].items():
                raw=(where/k).read_bytes()
                need(blob_id(raw)==v['tree'] and sha(raw)==v['sha256'],k)


def compare(current,old,tree,qual):
    for k in ['base_index','main','robust','lock','source_manifest','rust','command',
              'production','activation','workspace_tests','temporary_tree_removed','status']:
        need(current[k]==qual[k],k)
    need(qual['tree_index']==AFTER and qual['patch']==SUCCESSOR and qual['passed']==332
         and not qual['failed'] and not qual['filtered'] and qual['tree_count']==179,'qualified parent')
    need(current['main']==MAIN and current['base_index']==BEFORE and current['status']=='ok','revision')
    need(current['tree_count']==tree['tree_files']==180 and current['tree_index']==tree['index_sha256']
         and current['patch']==tree['patch_sha256'],'tested bytes')
    for k in ['all_names_sha256','new_and_related','passed','ignored','failed','filtered','skip_names',
              'counts','production','activation','workspace_tests','temporary_tree_removed','measured']:
        need(current[k]==old[k],k)
    d=current['diagnostics']
    for k in ['actual_forwards_in_consumer','observed','exact_name','test_args','all_listed','listed',
              'temporary_home','persistence_qualification']:
        need(d[k]==old['diagnostics'][k],k)
    event=d['exact']
    need(event['started']==1 and event['tmpfs'] and not event['returncode'] and not event['stop']
         and not event['nested_count'] and event['temporary_cases_removed'] and event['slowest_observed']==RUST_CASE,
         'execution')
    return dict(revision=MAIN,unmodified_base=BEFORE,qualified_parent=AFTER,physical_tree=current['tree_index'],
                selected_test=RUST_CASE,passed=1,filtered=332,identical_observed_records=True,
                identical_observed_hash=index_id(d['observed']),actual_forwards_in_consumer=0,
                production=False,host_activation=False)


def verify(repo,main=None):
    prior=repo/'research/hcsn_main_delta9_20261229'
    if main:
        install(main,prior)
    need(assess(repo)==json.loads((OLD/'CHECK.json').read_bytes()),'previous observations')
    tree=json.loads((OUT/'TREE.json').read_bytes())
    old=json.loads((OLD/'HOST.json').read_bytes())
    qual=json.loads((prior/'QUALIFIED.json').read_bytes())
    row=json.loads((OUT/'HOST.json').read_bytes())
    raw=(OUT/'stdout.log').read_text()
    need(raw.count('RESULT ')==1 and row==json.loads(raw.split('RESULT ')[1]),'stdout')
    result=compare(row,old,tree,qual)
    for key,wrong in [('base_index',''),('main',''),('tree_index',AFTER),('passed',333),('activation',True),
                      ('diagnostics',{**row['diagnostics'],'observed':{}}),
                      ('diagnostics',{**row['diagnostics'],'actual_forwards_in_consumer':1})]:
        try:
            compare({**row,key:wrong},old,tree,qual)
        except ValueError:
            continue
        raise RuntimeError(key)
    return dict(**result,rejected_controls=7)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('--main',type=Path)
    a=p.parse_args()
    print(json.dumps(verify(a.repo,a.main),indent=2))
