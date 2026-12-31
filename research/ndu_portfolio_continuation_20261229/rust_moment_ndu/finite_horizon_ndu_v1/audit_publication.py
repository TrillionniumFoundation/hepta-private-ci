"""Read original finite-DAG results and build an explicit publication snapshot."""
from decimal import Decimal, localcontext
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import re
import shutil

BASE=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
CANDIDATE=BASE/'rust_finite_horizon_ndu_candidate_v1'
REPO=CANDIDATE/'repo'; GATES=CANDIDATE/'gates_v1'
REL=Path('research/ndu_portfolio_continuation_20261229/rust_moment_ndu/finite_horizon_ndu_v1')
OUT=BASE/'rust_finite_horizon_ndu_publication_v1'
FREEZE='4cae52500c74400c72fc023c50389639d987b6018707b3796453ea879465f2da'
LIB='codex-rs/hepta-bellman-operator/src/lib.rs'
OLD_LIB='a2e72a1a34d0d398963fe1aad396a6d6374cb949c86a523d450839b14c59d3be'


def identity(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1048576),b''):h.update(block)
    return dict(bytes=path.stat().st_size,sha256=h.hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x') as f:json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')


def inspect_case(directory, sealed, comparison):
    run=read(directory/'RUN.json')
    assert run=={k:v for k,v in sealed.items() if k!='name'}
    for name,expected in run['files'].items():assert identity(directory/name)==expected
    assert run['returncode']==0 and run['timed_out'] is False
    raw=(directory/'INPUT.tsv').read_bytes(); rows=[line.split('\t') for line in raw.decode().splitlines()]
    output=[line.split('\t') for line in (directory/'STDOUT.tsv').read_text().splitlines()]
    assert output[1]==rows[1] and output[2]==['INPUT',hashlib.sha256(raw).hexdigest()]
    assert output[3]==rows[2] and output[4]==['COUNTS',*rows[3][1:4]]
    assert output[6]==['AUTHORITY','DENY_ALL']
    root=output[5]; assert root[0]=='ROOT' and root[1]==rows[3][4]
    states={int(x[1]):[float(v) for v in x[4:8]] for x in output if x[0]=='STATE'}
    choices={int(x[1]):None if x[3]=='-' else int(x[3]) for x in output if x[0]=='STATE'}
    actions={(int(x[1]),int(x[2])):[float(v) for v in x[3:5]] for x in output if x[0]=='ACTION'}
    edges={(int(x[1]),int(x[2])):(int(x[3]),int(x[4])) for x in rows if x[0]=='ACTION'}
    assert set(actions)==set(edges) and len(states)==int(rows[3][2])
    references=read(directory/'REFERENCES.json')
    linear=references['arithmetic']=='Fraction exact'
    with localcontext() as ctx:
        ctx.prec=100; number=Fraction if linear else Decimal
        convert=Fraction.from_float if linear else Decimal.from_float
        allowance=Fraction(0) if linear else Decimal('1e-75')
        optimum=list(map(number,references['optimal'])); selected=list(map(number,references['selected_value']))
        policies=[list(map(number,r)) for r in references['policy_values']]
        roots={(number(r['value']),r['fee']):number(r['root']) for r in references['roots']}
        assert len(policies)==references['policy_count']==comparison['policy_count']
        assert optimum==[max(p[s] for p in policies) for s in range(len(states))]
        def contains(interval,value):
            assert all(math.isfinite(x) for x in interval)
            assert convert(interval[0])-allowance<=value<=convert(interval[1])+allowance
        for s,values in states.items():
            contains(values[:2],optimum[s]);contains(values[2:],selected[s])
        for key,interval in actions.items():
            fee,target=edges[key];contains(interval,roots[(optimum[target],fee)])
        for s,choice in choices.items():
            if choice is not None:
                fee,target=edges[s,choice];assert selected[s]==roots[(selected[target],fee)]
            else:
                terminal=next(x for x in rows if x[0]=='TERMINAL' and int(x[1])==s)
                assert selected[s]==optimum[s]==number(terminal[2])/number(rows[3][5])
        assert states[int(root[1])]==[float(x) for x in root[2:6]]
        gap=optimum[int(root[1])]-selected[int(root[1])]
        assert gap==number(comparison['true_root_gap']) and -allowance<=gap<=convert(float(root[6]))+allowance
        assert float(root[6])==comparison['root_gap_upper'] and int(root[7])==comparison['work']<=10000000
    return dict(name=directory.name,exact=linear,policy_count=len(policies),true_gap=str(gap),
                positive_gap=gap>0,root_gap_upper=float(root[6]),work=int(root[7]),
                reference_identity=identity(directory/'REFERENCES.json'))


def main():
    assert not OUT.exists()
    freeze_path=REPO/REL/'SOURCE_FREEZE_V1.json';assert identity(freeze_path)['sha256']==FREEZE
    freeze=read(freeze_path);expected={}
    for key in ('stage_files','inherited_scientific_sources','build_dependencies'):expected.update(freeze[key])
    assert len(expected)==127
    assert all(identity(REPO/name)=={k:r[k] for k in ('bytes','sha256')} for name,r in expected.items())
    gate=read(GATES/'FINAL_GATE_RECEIPT.json');qdir=GATES/'qualification_v1';q=read(qdir/'QUALIFICATION.json')
    assert gate['all_passed'] is True and q['passed'] is True and not gate['tests_repeated_after_fix']
    assert [s['name'] for s in gate['stages']]==['just-test','just-fix','build-probe','scientific-qualification']
    for stage in gate['stages']:
        receipt_path=GATES/(stage['name']+'.receipt.json');assert identity(receipt_path)==stage['receipt']
        r=read(receipt_path)
        assert r['exit_code']==0 and not r['timed_out'] and not r['source_changed']
        assert r['sources_before']==r['sources_after']=={n:{k:v[k] for k in ('bytes','sha256')} for n,v in expected.items()}
        assert r['owned_group_cleanup']['live_descendants_after']==[] and r['owned_group_cleanup']['performed_before_artifact_reads']
        for stream in ('stdout','stderr'):assert identity(GATES/(stage['name']+'.'+stream+'.log'))==r[stream]
    assert '105 tests run: 105 passed, 0 skipped' in (GATES/'just-test.stderr.log').read_text()
    limits=read(GATES/'SCIENTIFIC_RESOURCE_LIMITS.json')
    assert len(limits['cpu_affinity'])==1 and limits['address_space_limit_bytes']==[536870912,536870912]
    assert read(GATES/'TARGET_ADMISSION.json')['shared_target_reused'] is False
    retained=read(GATES/'BINARY_RETENTION_RECEIPT.json')
    assert identity(Path(retained['private_retained_path']))==q['binary']=={k:retained[k] for k in ('bytes','sha256')}
    seal=read(qdir/'NATIVE_SEAL.json');assert seal['references_opened'] is False and seal['binary']==q['binary']
    assert len(seal['valid'])==q['valid_cases']==20 and len(seal['malformed'])==q['malformed_cases']==12
    for name,row in seal['sources'].items():assert identity(REPO/REL/name)==row
    rows=[inspect_case(qdir/s['name'],s,c) for s,c in zip(seal['valid'],q['comparisons'])]
    assert [s['name'] for s in seal['valid']]==[c['name'] for c in q['comparisons']]
    numeric_files=set(qdir/name for name in ('QUALIFICATION.json','NATIVE_SEAL.json','RESOURCE_LIMITS.json','COMPARISONS.partial.jsonl'))
    for s in seal['valid']:
        numeric_files.update(qdir/s['name']/n for n in ('INPUT.tsv','STDOUT.tsv','STDERR.log','RUN.json','REFERENCES.json'))
    for i,s in enumerate(seal['malformed']):
        directory=qdir/f'reject_{i:02}';assert read(directory/'RUN.json')==s
        assert s['returncode']==1 and not s['timed_out'] and s['files']['STDOUT.tsv']['bytes']==0
        for name,record in s['files'].items():assert identity(directory/name)==record
        numeric_files.update(directory/n for n in ('INPUT.tsv','STDOUT.tsv','STDERR.log','RUN.json'))
    assert numeric_files=={p for p in qdir.rglob('*') if p.is_file()} and len(numeric_files)==152
    assert q['comparisons']==[json.loads(line) for line in (qdir/'COMPARISONS.partial.jsonl').read_text().splitlines()]
    for i in range(0,16,2):
        assert read(qdir/seal['valid'][i]['name']/'REFERENCES.json')['optimal']==read(qdir/seal['valid'][i+1]['name']/'REFERENCES.json')['optimal']
    assert sum(r['policy_count'] for r in rows if r['exact'])==q['exact_policy_evaluations']==264
    assert sum(r['policy_count'] for r in rows if not r['exact'])==q['decimal_policy_evaluations']==256
    nonzero=[r for r in rows if r['positive_gap']]
    assert [r['name'] for r in nonzero]==['near_tie_1','near_tie_3']
    summary=dict(schema='hepta.finite-ndu-artifact-review.v1',passed=True,package_tests=105,
        original_qualification=identity(qdir/'QUALIFICATION.json'),original_gate=identity(GATES/'FINAL_GATE_RECEIPT.json'),
        source_freeze=identity(freeze_path),unchanged_inputs=127,valid_cases=20,malformed_cases=12,
        exact_policy_evaluations=264,decimal_policy_evaluations=256,positive_selected_policy_gaps=nonzero,
        maximum_reported_width=max(c['maximum_width'] for c in q['comparisons']),
        maximum_root_gap_upper=max(c['root_gap_upper'] for c in q['comparisons']),
        maximum_work=max(r['work'] for r in rows),science_seconds=q['elapsed_seconds'],
        cases=rows,comparison_scope='Read-only recheck against saved independent reference values; no native invocation or new root solve.',
        authority='DENY_ALL',natural_model_calls=0,training_steps=0,native_reruns=0)
    OUT.mkdir();entries=[]
    def copy(path,relative,group,lines=0,precondition='absent'):
        assert not path.is_symlink() and relative not in [r['relative_path'] for r in entries]
        destination=OUT/relative;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(path,destination);assert identity(path)==identity(destination)
        entries.append(dict(original_path=str(path),relative_path=relative,group=group,
            nonmechanical_lines=lines,publication_precondition=precondition,**identity(destination)))
    line_map={'finite_moment_ndu.rs':142,'finite_moment_ndu_input.rs':139,'finite_moment_ndu_tests.rs':80,
              'finite_moment_ndu_probe.rs':40,'lib.rs':5,'finite_reference.py':88,'qualify_finite.py':198,
              'THEORY_ZH.md':41,'PRE_RUN_PROTOCOL.md':25,'TSV_CONTRACT_V1.md':99}
    for name in freeze['stage_files']:
        filename=Path(name).name
        group='native' if name.startswith('codex-rs/') else 'qualification' if filename.endswith('.py') else 'theory' if filename.endswith('.md') else 'metadata'
        copy(REPO/name,name,group,line_map.get(filename,0),OLD_LIB if name==LIB else 'absent')
    copy(freeze_path,str(REL/'SOURCE_FREEZE_V1.json'),'metadata')
    for name in ('PREPARE_FORMAT_RECEIPT.json','INTEGRATION.diff','FORMAT.diff'):
        copy(CANDIDATE/name,str(REL/'preparation'/name),'metadata')
    for path in sorted(p for p in GATES.iterdir() if p.is_file()):
        copy(path,str(REL/'actual'/path.name),'actual')
    for path in sorted(numeric_files):
        copy(path,str(REL/'actual/qualification_v1'/path.relative_to(qdir)),'actual')
    summary_path=OUT/REL/'ACTUAL_REVIEW.json';write(summary_path,summary)
    entries.append(dict(original_path='generated from frozen actual artifacts',relative_path=str(REL/'ACTUAL_REVIEW.json'),
        group='interpretation',nonmechanical_lines=0,publication_precondition='absent',**identity(summary_path)))
    copy(Path(__file__),str(REL/'audit_publication.py'),'interpretation',len(Path(__file__).read_text().splitlines()))
    copy(Path(__file__).with_name('README_ZH.md'),str(REL/'README_ZH.md'),'interpretation',len(Path(__file__).with_name('README_ZH.md').read_text().splitlines()))
    groups=[dict(name=name,file_count=sum(r['group']==name for r in entries),
                 nonmechanical_lines=sum(r['nonmechanical_lines'] for r in entries if r['group']==name))
            for name in ('native','qualification','theory','metadata','actual','interpretation')]
    assert all(g['nonmechanical_lines']<500 for g in groups)
    manifest=dict(schema='hepta.finite-ndu-publication-manifest.v1',snapshot_root=str(OUT),source_freeze_sha256=FREEZE,
        groups=groups,files=entries,prerequisite_policy_shared_blobs={LIB:OLD_LIB},includes_binary=False,
        includes_private_inputs=False,science_inputs_changed=False,result='20 valid, 12 rejected; positive near-tie selected-policy gaps retained',
        retained_originals=[dict(path=retained['private_retained_path'],**q['binary'],reason='Native executable identity only; not copied to Git.')],
        scope='Finite deterministic single-successor DAG; all native numeric records included, no learned-model or actual completion claim.')
    mpath=OUT/REL/'PUBLICATION_MANIFEST_V1.json';write(mpath,manifest)
    assert all(identity(OUT/r['relative_path'])=={k:r[k] for k in ('bytes','sha256')} for r in entries)
    assert all(identity(REPO/name)=={k:r[k] for k in ('bytes','sha256')} for name,r in expected.items())
    print(json.dumps(dict(snapshot_root=str(OUT),manifest_path=str(mpath),manifest=identity(mpath),files=len(entries),
        bytes=sum(r['bytes'] for r in entries),groups=groups,review=identity(summary_path),readme=identity(OUT/REL/'README_ZH.md'))),flush=True)


if __name__=='__main__':
    main()
