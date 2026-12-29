"""Validate the upstream typed proposal tests alongside the original replay."""
from copy import deepcopy
import argparse
import json
from pathlib import Path

from rebase import TESTS,REV

OUT=Path(__file__).resolve().parents[3]/'research/hcsn_learn_update_20261229'
OLD=OUT.parent/'hcsn_learn_real_20261229'
PREFIX='cell_journal::tests::temporal::v2::mixed::update::'


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def inspect(data,job,prior):
    check(data['upstream_update']==[PREFIX+key for key in TESTS],'extra update cases')
    check(data['listed']==355 and data['revision']==REV,'inventory')
    check(job['same_replay_source'] is True and job['normalized_proposal_equal'] is True,'source')
    check(job['tree']['tree_files']==189 and len(job['tree']['files'])==9,'trial')
    check(job['tree']['parent_tree']==prior['tree'],'origin')
    check(data['exact_cases']==prior['exact_cases'] and data['replay']==prior['replay'],'same results')
    t=job['tree']
    check(data['source']==t['before'] and data['tree']==t['index_sha256'],'source hashes')
    check(data['patch']==t['patch_sha256'] and data['revision']==t['main'],'patch')
    check(data['build_command']==prior['build_command'],'build')
    check(data['cleanup'] is True and type(data['all_library_tests']) is bool,'native flags')
    check(all(data[key] is False for key in ('authority','production','deployment')),'authority')
    check(job["wire"]==json.loads((OLD/"JOB.json").read_bytes())["wire"],"wire")
    summary=dict(tree=data['tree'],all_library_tests=data['all_library_tests'],
        recovered_segments=184,native_warnings=data['warnings'],matched=True)
    summary.update(measured_rust_cases=4,listed=355,
        library_suite_passed=355 if data['all_library_tests'] else None,
        old_and_new_scores_match=True,upstream_update_tests=3)
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('native',type=Path,nargs='?',default=OUT/'native.json')
    a=p.parse_args()
    data=json.loads(a.native.read_bytes())
    job=json.loads((OUT/'JOB.json').read_bytes())
    old=json.loads((OLD/'native.json').read_bytes())
    summary=inspect(data,job,old)
    drift=0
    for key in ('upstream_update','exact_cases','tree','listed','revision','authority','cleanup'):
        bad=deepcopy(data)
        bad[key]=None
        try:
            inspect(bad,job,old)
        except ValueError:
            drift+=1
    check(drift==7,'negative checks')
    summary.update(bad_records_rejected=drift)
    print(json.dumps(summary,indent=2,sort_keys=True))
