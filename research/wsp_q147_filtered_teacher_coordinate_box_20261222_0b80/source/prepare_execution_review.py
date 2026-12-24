"""Only metadata/source copying, hashing and AST parsing; no target imports."""
from pathlib import Path
import ast
import hashlib
import json

BASE=Path(__file__).resolve().parent
WORKSPACE=BASE.parent
REMOTE=Path('/home/qian-qi/wsp0b80-q147-filtered-teacher-box-lp-v2')
EVENT='wsp0b80-q147-filtered-teacher-coordinate-box-once-v1'
SYNTHETIC='wsp0b80-q147-filtered-teacher-box-synthetic-once-v2'
CODE=('bounded_io.py','cached_program.py','event_common.py','exact_budget.py','input_io.py',
    'joint_deploy.original.py','lp_proposal.py','numeric_profile.py','phase_entry.py',
    'predecessor_checks.py','prepare_matrix.py','qualification.py','qualify_teacher.py',
    'run_real_once.py','run_synthetic_once.py','solve_matrix.py','solver_profile.py',
    'support_witness.py','teacher_geometry.py','teacher_inputs.py','teacher_support.py',
    'prepare_execution_review.py','launch_synthetic_once.sh','launch_real_once.sh')
ASSURANCE=('SCIPY_STATIC_SOURCE_PINS.json','ORIGINAL_NUMERIC_PROFILE.json',
    'VENDORED_ORIGINAL_SOURCE_PINS.json','MATHEMATICS_AND_SCOPE_ZH.md','INPUTS_COST_AND_ACCEPTANCE_ZH.md')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def jb(value):return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode()
def read(path):
    raw=path.read_bytes();assert len(raw)<=1<<20;return raw
def put(path,raw):
    with path.open('xb') as stream:stream.write(raw)


def main():
    destination=BASE/'full_review_v4';destination.mkdir()
    source_files={}
    for name in CODE+ASSURANCE:
        raw=read(BASE/name)
        if name.endswith('.py'):ast.parse(raw,filename=name)
        put(destination/name,raw);source_files[name]=pin(raw)
    selected=read(BASE/'SELECTED_INPUTS_DRAFT.json');index=json.loads(selected)
    put(destination/'SELECTED_INPUTS_DRAFT.json',selected)
    controls={}
    mapping={
        'FILTER_H_STATUS.json':'old196_joint_gate_filter_proposal_v1/execution/ORIGINAL_SCIENCE_STATUS_01.json',
        'FILTER_H_LOGS.json':'old196_joint_gate_filter_proposal_v1/execution/ORIGINAL_SCIENCE_LOG_READ_01.json',
        'REWARD_H_STATUS.json':'head147_reward_only_export_preparation_v1/execution_v2/reward177ExportStatus.json',
        'REWARD_H_LOGS.json':'head147_reward_only_export_preparation_v1/execution_v2/reward177ExportRead.json',
        'PARENT_PRODUCER_H_TERMINAL.json':'actual_ray_producer_v2/execution/ORIGINAL_SCIENCE_TERMINAL_RAW.json',
        'PARENT_PRODUCER_RESULT.json':'actual_ray_producer_v2/downloaded_output/RESULT.json'}
    for name,path in mapping.items():
        raw=read(WORKSPACE/path);put(destination/name,raw)
        controls[name]=dict(path=str(REMOTE/name),**pin(raw))
    assert {k:controls['PARENT_PRODUCER_RESULT.json'][k] for k in ('bytes','sha256')}==index['original_producer_result']
    predecessor=dict(executions=dict(
        filter=dict(job_id='1a29d46afea-d253-976e',status=controls['FILTER_H_STATUS.json'],logs=controls['FILTER_H_LOGS.json']),
        reward_export=dict(job_id='1a29c7e04a3-d253-863b',status=controls['REWARD_H_STATUS.json'],logs=controls['REWARD_H_LOGS.json']),
        parent_producer=dict(job_id='1a29d349b3b-d253-95bd',combined=controls['PARENT_PRODUCER_H_TERMINAL.json'])),
        producer_result=controls['PARENT_PRODUCER_RESULT.json'])
    manifest=json.loads(read(WORKSPACE/'old196_joint_gate_filter_proposal_v1/downloaded_output/OUTPUT_MANIFEST.json'))
    seal=next(row for row in manifest if row['name']=='GLOBAL_FILTER_SEAL.json')
    extra=dict(filter_global_seal=dict(path=str(Path(index['metadata_inputs']['filter_OUTPUT_MANIFEST.json']['path']).parent/seal['name']),
        **{k:seal[k] for k in ('bytes','sha256')}))
    wrappers=json.loads(read(BASE/'ORIGINAL_NUMERICAL_PATHS_READ.json'))
    observed=json.loads(json.loads(wrappers['content'][0]['text'])['files'][0]['text'])
    numerical_paths=sorted(set(row['path'] for row in observed))
    assert len(numerical_paths)==7 and '/usr/bin/python3.14' in numerical_paths
    shared=dict(source_files=source_files,remote_root=str(REMOTE),
        prior_failed_qualification=dict(job_id='1a29d9997f3-d253-9fd2',state='failed',exit_code=1,
            protocol_sha256='6db7b953cb2601cbbfe2181efa7de8d2b35e43e9ce063075416ef0fed7ae474b',
            result_sha256='ac227f05f3937dc7cb2b4f262762cfa03f45e708c4c4043433726b3890b3f85f',
            reason='source text passed to original byte-hashing constructor',
            original_request_not_replayed=True,original_outputs_retained=True,
            earlier_synthetic_arithmetic_progress_not_separately_saved=True),
        static_solver_source_pins=source_files['SCIPY_STATIC_SOURCE_PINS.json'],
        original_numeric_profile=source_files['ORIGINAL_NUMERIC_PROFILE.json'],
        qualification_is_separate_from_actual_worlds=True,automatic_retry=False,
        historical_real147_unknown_not_replayed=True,metadata_probe_unknown_not_replayed=True,
        int_max_str_digits=6000,rounding='binary64 RN-even; exact Fraction independent gates',
        evidence_scope='existing exposed development177 only; no independent or new64/1024')
    synthetic=dict(shared,event=SYNTHETIC,status='DRAFT_REVIEW',schema='hepta.q147-teacher-box-synthetic-protocol.v1',
        entry='launch_synthetic_once.sh',arguments=['FROZEN_PROTOCOL_SHA256'],
        CPU_soft_hard=[15,16],AS_bytes=832<<20,wall_alarm=20,outer_timeout_KILL=25,H_timeout=35,
        H_memory_MiB=1024,one_CPU=True,nice_at_least=15,output_bytes=8<<20,terminal_reserve=1<<20,
        numerical_profile_IO_per_capture=512<<20,numerical_profile_captures=2,
        numerical_profile_IO_counted_outside_research_reader_but_inside_phase_resources=True,
        fixture_counts=dict(points=81,teacher_labels=1065,comparison_equalities=3300,
            RN_endpoint_cases=4,support_nodes=4,history_paths=2,rejections=12,synthetic_head_calls=1,synthetic_LP_calls=1),
        independent_tiny_LP_primal_dual='9/16',original_payload_paths_admitted=0,actual_worlds=0,
        must_save_full_solver_profile_before_and_after=True)
    actual=dict(shared,event=EVENT,status='PENDING_SYNTHETIC_QUALIFICATION_AND_FINAL_REVIEW',
        schema='hepta.q147-teacher-box-real-protocol.v1',entry='launch_real_once.sh',arguments=['FROZEN_PROTOCOL_SHA256'],
        selected_inputs=pin(selected),predecessor_controls=predecessor,extra_metadata=extra,
        original_numeric_paths=numerical_paths,synthetic_qualification=None,qualified_solver_profile=None,
        fixed_teacher='filtered_direct_q147',worlds=177,full_states=76984,
        roles_per_case=['teacher','own','hidden48','parent_q6','parent_actions'],
        payload_files_per_exact_stage=889,payload_bytes_per_exact_stage=28486330,
        teacher_positive_support_upper_bound=21417,comparison_rows_upper_bound=107085,
        CSR_nonzeros_upper_bound=10494330,maximum_states_per_world=1035,
        strict_earlier_sufficient_margin='1/1099511627776',later_margin='0',
        objective='maximize sum(d_j^2*u_j)/sum(d_j^2), fixed one LP',variables=147,protected_words=49,
        only_one_candidate_no_fallback_or_second_solve=True,
        phases=['prepare','solve','qualify'],all_children_precreated_and_wait_stdin=True,
        CPU_soft_hard=dict(parent=[6,7],prepare=[85,86],solve=[60,61],qualify=[85,86]),
        combined_CPU_hard=240,parent_AS_bytes=64<<20,waiting_child_AS_bytes=64<<20,
        active_child_AS_bytes=832<<20,combined_AS_soft_max=1024<<20,
        phase_wall_alarm=dict(prepare=100,solve=90,qualify=110),internal_total_wall_accept=350,
        outer_timeout_KILL=360,H_timeout=390,H_memory_MiB=1024,one_CPU=True,nice_at_least=15,
        phase_output_MiB=dict(prepare=176,solve=16,qualify=32,parent=8),
        six_child_log_files_each_MiB=4,total_output_bytes=256<<20,per_file_bytes=128<<20,
        exact_value_bits=16384,exact_pre_operation_bits=32770,
        exact_arithmetic_caps=dict(prepare=60000000,qualify=40000000),
        gzip_per_member=16<<20,gzip_cumulative_per_exact_stage=256<<20,
        decompression_excess_probe_bytes=1,charge_decompression_before_rejection=True,
        solver_profile_IO_per_capture=512<<20,solver_profile_captures=2,
        profile_IO_separately_reported_but_within_same_stage_CPU_memory_wall=True,
        acceptance=dict(exact_complete_source_and_axes=True,exact_serialized_box_and_49_protected=True,
            exact_all_teacher_support_first_index_and_fixed_margins=True,
            original_producer_profile_without_scipy=True,actual_teacher_support_actions_all_match=True,
            original_protected_Q0_4_5_words_all_match=True,full_parent_H_terminal_and_logs_required=True),
        no_new_DP_PMF_or_Actor=True,only_teacher_support_head_calls_if_exact_gate_passed=True,
        inherited_filter_results_only_after_complete_actual_match=True,
        per_world_CVaR_improvement_not_guaranteed=True,production_admitted=False,
        solver_status_is_not_infeasibility_proof=True,
        exact_single_row_obstruction_only_excludes_fixed_strengthened_box=True)
    put(destination/'SYNTHETIC_PROTOCOL_DRAFT.json',jb(synthetic))
    put(destination/'REAL_PROTOCOL_DRAFT.json',jb(actual))
    provenance=['SCIPY_VERSION_SOURCE_READ.json','SCIPY_HIGHS_SOURCE_READ.json',
        'SCIPY_LINPROG_FILE_IDENTITY.json','HIGHS_BINARY_FILE_IDENTITIES.json',
        'HIGHS_BINARY_NAME_SEARCH_START.json','HIGHS_BINARY_NAME_SEARCH_RESULTS_01.json',
        'SOLVER_IDENTITY_H_REQUEST.json','SOLVER_IDENTITY_H_START.json','SOLVER_IDENTITY_H_STATUS_01.json',
        'SOLVER_IDENTITY_H_LOG_01.json','SOLVER_IDENTITY_OUTPUT_FILE_INFO_01.json',
        'ORIGINAL_NUMERICAL_PATHS_READ.json']
    for name in provenance:put(destination/name,read(BASE/name))
    review=dict(status='SOURCE_AND_METADATA_ONLY_NOT_EXECUTED',source_files=source_files,
        synthetic_protocol=pin(jb(synthetic)),actual_protocol=pin(jb(actual)),selected_inputs=pin(selected),
        metadata_control_copies=controls,normal_SciPy_reads_not_unknown_script_outputs=True,
        unknown_metadata_job='1a29d6e4d6f-d253-9b5b',scientific_target_imports=0,
        actual_payload_reads=0,BFS=0,LP=0,head_calls=0,
        raw_files={f.name:pin(f.read_bytes()) for f in sorted(destination.iterdir())})
    put(destination/'REVIEW_INDEX.json',jb(review))
    print(jb(dict(directory=str(destination),files=len(review['raw_files'])+1,
        synthetic_protocol=review['synthetic_protocol'],actual_protocol=review['actual_protocol'],
        source_count=len(source_files),scientific_execution=0)).decode(),end='')


if __name__=='__main__':main()
