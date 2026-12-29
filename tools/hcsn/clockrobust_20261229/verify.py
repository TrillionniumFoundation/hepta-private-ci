"""Check counts, dictionary path SHA-256, physical parent, and paired primary comparisons."""
import argparse
import json
from pathlib import Path

from ..multihop_20261229.facts import check,PINS,D,L,PAGES
from .common import LAYOUTS,MODES
from .plateau import EXTRA


def read(path):
    return json.loads(path.read_bytes())


def verify(root,evidence,world):
    receipt=read(evidence/f'S_0.1B_{world}.json')
    scan=read(root/f'scanned-{world}.json')
    ext=read(root/f'plateau-{world}.json')
    parent=receipt['metrics']['parent']
    path=receipt['digest']
    total=receipt['score']['cases']
    for report in (scan,ext):
        check(report['parent']==parent and report['queries']==total and
              report['dictionary_sha256']==path and
              report['hia']['source_sha256']==receipt['source_sha256'],'identity')
    main=scan['layouts']
    check(set(main)==set(LAYOUTS) and scan['physical_restoration'],'primary layouts')
    dense_checked=sample_checked=sample_differences=0
    for name,nref in LAYOUTS.items():
        install=main[name]['install']
        check(install['reference_rows']==nref*L and
              install['additional_output_fields']==nref*L*32 and
              install['capacity']==PAGES*(D-nref),'layout')
        cases=main[name]['cases']
        check(set(cases)==set(MODES),'missing test')
        for mode,test in cases.items():
            count=test['outcome']['exact']
            paired=test['versus_plain']
            plain=main['plain']['cases'][mode]['outcome']['exact']
            check(sum(test['outcome'].values())==total and
                  count-plain==paired['recovered']-paired['regressed'],'paired totals')
            check((count==total)==(test['path_sha256']==path),'path signature')
            check(test['sample']['n']==48 and test['sample']['tensors']==208,'sample extent')
            sample_checked+=48
            sample_differences+=test['sample']['different_paths']
            if mode=='plus10' and name!='eight':
                dense=read(root/f'dense-{world}-{name}.json')
                check(dense['queries']==total and dense['parent']==parent and
                      dense['installed']==install and dense['full_tensors']==208 and
                      test['full']['dense_sha256']==dense['output_sha256'],'dense identity')
                check((dense['outcome']['exact']==total)==(dense['output_sha256']==path),
                      'dense signatures')
                dense_checked+=total
    check(set(ext['time_checks'])==set(MODES+EXTRA),'lag coverage')
    lag_unity=sum(u['steps_equal_one']==D*L for u in ext['time_checks'].values())
    for name in ('plain','shared'):
        row=ext['layouts'][name]
        dense=row['dense']
        check(dense['queries']==total and dense['full_tensors']==208 and
              dense['output_sha256']==dense['path_sha256'] and
              (dense['outcome']['exact']==total)==(dense['output_sha256']==path),'extended full')
        dense_checked+=total
        measured=row['measured']
        check(set(measured)=={'zero','aligned','wide','outside'},'extension coverage')
        for mode,test in measured.items():
            check(sum(test['outcome'].values())==total and
                  (test['outcome']['exact']==total)==(test['path_sha256']==path),'extended path')
        check(measured['wide']['versus_dense']['dense_sha256']==dense['output_sha256'],
              'extended dense comparison')
    # Independent post-trial checks on the same heterogeneous checkpoint.
    ext_model=ext['layouts']['shared']['wide_sha256']
    control=next(u for u in read(root/'edit.json') if u['world']==world)
    english=next(u for u in read(root/'english.json') if u['world']==world)
    clocks=read(root/'envelope.json')
    check(control['initial']==control['restored']==english['sha256']==ext_model and
          control['changed']!=ext_model and control['stale_rejected'] and
          control['state_heads_hidden_restored'] and control['fields_written']==256,'inverse')
    check(english['admitted_exact'] and english['distinct_exact'],'frozen English programs')
    check(clocks['count']==4194305 and clocks['steps_different_from_one']==0,'clock interval')
    return dict(world=world,primary_sparse_paths=len(LAYOUTS)*len(MODES)*total,
                plateau_sparse_paths=8*total,full_dense_paths=dense_checked,
                primary_dense_samples=sample_checked,primary_sample_disagreements=sample_differences,
                plateau_lag_one_conditions=lag_unity,paired_totals=True,registry_matches=True,
                edit_restored=True,english_matched=True,clock_interval_verified=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('evidence',type=Path)
    args=parser.parse_args()
    print(json.dumps([verify(args.root,args.evidence,k) for k in PINS],sort_keys=True,indent=2))
