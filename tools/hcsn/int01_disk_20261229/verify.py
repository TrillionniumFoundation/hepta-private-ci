"""Require the identical COLD source selection, original lockfile and one successful disk-only test."""
from pathlib import Path
import json
import re
from hashlib import sha256
from disk_run import CASE,FS
from bundle import REPORT,need,HERE

RESULT=HERE.parents[2]/'research/hcsn_int01_disk_20261229'


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check(row,cold):
    for field in ['base_index','main','robust','tree_count','tree_index','patch','source_manifest',
                  'command','lock','production','activation','workspace_tests','temporary_tree_removed','rust']:
        need(row[field]==cold[field],field)
    need(row['status']=='ok' and row['passed']==1 and row['failed']==row['ignored']==row['measured']==0
         and row['filtered']==331 and row['skip_names']==[] and row['counts']=={'cell_journal':1},'counts')
    need(CASE in cold['new_and_related'] and row['new_and_related']==[CASE]
         and row['all_names_sha256']==digest([[CASE,'ok']]),'qualified name')
    d=row['diagnostics']
    need(d['listed']==cold['passed']==332 and d['test_medium']==d['build_medium'] in FS,'medium')
    need(d['fixture_workers']==9 and d['temporary_home'] and not d['power_cut']
         and not d['persistence_qualification'],'scope')
    need(d['test_args']==cold['diagnostics']['test_args']+['--exact',CASE] and d['exact_name']==CASE,'exact')
    need(re.fullmatch('[0-9a-f]{64}',d['all_listed']),'list')
    event=d['exact']
    need(event['started']==1 and not event['nested_count'] and not event['tmpfs']
         and not event['returncode'] and event['temporary_cases_removed'] and not event['stop'],'result')
    need(event['slowest_observed']==CASE and 0<=event['sampled_peak_bytes']<=256*1024*1024,'run')
    return dict(case=CASE,tree=row['tree_index'],medium=d['test_medium'],workers=9,
                passed=1,filtered=331,actual_power_cut=False,ordinary_owner_activated=False)


def verify():
    row=json.loads((RESULT/'DISK.json').read_bytes())
    log=(RESULT/'stdout.log').read_text()
    need(log.count('RESULT ')==1 and row==json.loads(log.split('RESULT ')[1]),'raw output')
    cold=json.loads((REPORT/'COLD.json').read_bytes())
    answer=check(row,cold)
    for field,bad in [('tree_index',''),('passed',0),('filtered',0),('skip_names',[CASE])]:
        try:
            check({**row,field:bad},cold)
        except ValueError:
            continue
        raise RuntimeError(field)
    for field,bad in [('test_medium','tmpfs'),('fixture_workers',0),('power_cut',True),
                      ('exact',{**row['diagnostics']['exact'],'tmpfs':True})]:
        try:
            check({**row,'diagnostics':{**row['diagnostics'],field:bad}},cold)
        except ValueError:
            continue
        raise RuntimeError(field)
    return dict(**answer,rejected_controls=8)


if __name__=='__main__':
    print(json.dumps(verify(),indent=2))
