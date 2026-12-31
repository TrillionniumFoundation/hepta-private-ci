#!/usr/bin/env python3
"""Complete frozen Candidate objects, original ABI cases and actual current callers."""
import argparse,hashlib,json,sys
from pathlib import Path
from control_candidate_digest_cases import cases,LENGTH_VALUES,pack_case
from control_candidate_digest_protocol import record,split_records
from control_candidate_digest_boundaries import auxiliary_cases
from control_candidate_digest_repo import HERE,command,run,track

def execute(spec,work,report):
    original=report['candidate_corpus'];corpus=spec['contract']['corpus']
    for key in ('case_count','collection_occurrences','maximum_candidate_count','maximum_nested_count',
                'maximum_id_bytes','maximum_canonical_bytes','maximum_native_input_bytes',
                'maximum_native_workspace_bytes','messages_exceeding_1MiB','native_inputs_exceeding_1MiB',
                'native_workspaces_exceeding_1MiB','candidate_input_bytes','candidate_input_sha256'):
        assert original[key]==corpus[key],key
    rows=cases();digests=split_records(spec['expected'].read_bytes())
    assert len(rows)==len(digests)==3261 and all(len(value)==32 for value in digests)
    report.update(whole_object_cases=len(rows),typed_cases=len(rows),raw_frame_cases=len(rows),
                  scalar_length_projections=len(LENGTH_VALUES),native_scalar_projection_calls=0,
                  length_projection_is_not_huge_object_execution=True,
                  original_rust_oracle_executed=True,
                  complete_original_result_bytes=spec['expected'].stat().st_size,
                  complete_original_result_sha256=hashlib.sha256(spec['expected'].read_bytes()).hexdigest(),
                  corpus=corpus)
    auxiliary=work/'original-auxiliary-input.bin'
    objects=auxiliary_cases()
    assert len(objects)==833
    auxiliary.write_bytes(b''.join(record(pack_case(value)) for value in objects))
    track(report,auxiliary);outputs={}
    for name,profile in report['original_profiles'].items():
        output=command([profile['binary']['path'],'candidate'],work,
                       'original-auxiliary-'+name,report,spec['env'],60,stdin=auxiliary)
        track(report,output);values=split_records(output.read_bytes())
        assert len(values)==833 and all(len(value)==32 for value in values)
        outputs[name]=output
    assert outputs['checked'].read_bytes()==outputs['optimized'].read_bytes()
    report.update(auxiliary_original_boundary_objects=833,
                  auxiliary_original_profiles_equal=True,
                  auxiliary_objects_not_added_to_frozen_corpus=True)
    original_output=work/'native-original-streams';boundary_output=work/'native-boundaries'
    command([sys.executable,'-B',HERE/'control_candidate_digest_native_probe.py',
             '--native-dir',spec['native'],'--original-work',work/'originals',
             '--output',original_output],work,'original-native-streams',report,spec['env'],60)
    command([sys.executable,'-B',HERE/'control_candidate_digest_boundaries.py',
             '--native-dir',spec['native'],'--auxiliary-input',auxiliary,
             '--expected-checked',outputs['checked'],'--expected-optimized',outputs['optimized'],
             '--output',boundary_output],work,'original-native-boundaries',report,spec['env'],60)
    native_reports=[];groups={};attempted=verified=0
    for directory,wanted in ((original_output,6522),(boundary_output,6112)):
        path=directory/'report.json';value=json.loads(path.read_bytes())
        assert value['passed'] is True
        assert value['verified_native_calls']==value['native_attempts']==wanted
        attempted+=value['native_attempts'];verified+=value['verified_native_calls']
        native_reports.append(track(report,path))
        for name,count in value['groups'].items():groups[name]=groups.get(name,0)+count
        for row in value['evidence'].values():
            actual=track(report,Path(row['path']))
            assert actual['bytes']==row['bytes'] and actual['sha256']==row['sha256']
    original_native=json.loads((original_output/'report.json').read_bytes())
    assert len(original_native['symbols'])==2
    assert all(row['whole_original_cases']==len(rows) for row in original_native['symbols'])
    assert attempted==verified==12634
    boundary_report=json.loads((boundary_output/'report.json').read_bytes())
    assert len(boundary_report['declared_extent_rejections'])==12
    assert boundary_report['declared_extent_cases_are_not_large_object_execution'] is True
    report.update(native_reports=native_reports,native_exports=original_native['symbols'],
                  native_calls=groups,native_call_total=attempted,
                  verified_native_calls=verified,raw_abi_passed=True,
                  declared_extent_negative_calls=12,
                  declared_extent_cases_are_not_large_object_execution=True)
    report['original_scope']=(
        '3261 complete original candidate sets, all six fields, stable outer ties, all nested orders and duplicates, '
        'full signed i64 axes, 8192 candidates and 65536 nested payloads. Complete digests come only from both '
        'frozen original Rust profiles. The entire original 6100-call functional/boundary/concurrency preflight '
        'is retained in a separate 60-second stage; twelve additional declared-extent rejection calls use '
        'only small real buffers and are not huge-object execution. Its 833 complete auxiliary objects obtain expected '
        'digests only from both original Rust profiles. Source and required workspace above 1MiB are executed '
        'on the dedicated actual-slice profile. Fifteen original scalar count projections are Rust-only and '
        'are not huge-object execution. Current default/native checked/optimized callers and actual-output '
        'corruption remain separate required gates. The existing generic 1MiB profile is unchanged.')
    assert spec['expected'].read_bytes()==b''.join(record(value) for value in digests)
    return rows,digests

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--library-dir',type=Path,required=True)
    parser.add_argument('--build-profile',choices=('current-locked',),required=True)
    parser.add_argument('--rustc',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--require-sha2-custody',action='store_true')
    run(parser.parse_args(),execute)
if __name__=='__main__':main()
