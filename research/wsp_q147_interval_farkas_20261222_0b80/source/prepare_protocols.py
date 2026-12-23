"""Create metadata/source review files only; never import numerical targets."""
from pathlib import Path
import ast
import difflib
import hashlib
import json
import os

BASE=Path(__file__).resolve().parent
PREV=BASE.parent/'q147_filtered_teacher_box_lp_v1'
THREAD=PREV/'threads1_continuation_v1'
OLD_SOURCE=THREAD/'source_review_v1'
REMOTE=Path('/home/qian-qi/wsp0b80-q147-interval-farkas-v1')


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def jb(value):return (json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
def load(path):return json.loads(path.read_bytes())


def create(name,raw):
    path=BASE/name
    with path.open('xb') as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==raw
    return dict(path=str(REMOTE/name),**pin(raw))


def local_ref(path,remote):return dict(path=str(remote),**pin(path.read_bytes()))


def main():
    copied={}
    for name in ('bounded_io.py','event_common.py','solver_profile.py','predecessor_checks.py',
                 'SCIPY_STATIC_SOURCE_PINS.json'):
        copied[name]=create(name,(OLD_SOURCE/name).read_bytes())
    copied['INTERVAL_FARKAS_WITNESS_ZH.md']=create('INTERVAL_FARKAS_WITNESS_ZH.md',
        (BASE.parent/'q147_interval_farkas_theory_v1/INTERVAL_FARKAS_WITNESS_ZH.md').read_bytes())
    threads='OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 BLIS_NUM_THREADS=1'
    for phase,seconds in [('synthetic',25),('actual',50)]:
        text=('#!/bin/sh\nset -eu\nexec env '+threads+' timeout --signal=KILL '+str(seconds)+
              ' /usr/bin/python3 -I -B '+str(REMOTE/'run_once.py')+' '+phase+' "$1"\n')
        create('launch_'+phase+'_once.sh',text.encode())
    original_path=PREV/'final_real_review_v1/REAL_PROTOCOL_FROZEN.json'
    current_path=THREAD/'final_real_review_v1/REAL_PROTOCOL_FROZEN.json'
    original,current=load(original_path),load(current_path)
    old_root,new_root=Path(original['remote_root']),Path(current['remote_root'])
    prepare=PREV/'real_execution_v1/downloaded_output/prepare'
    parent=THREAD/'real_execution_v1/downloaded_output/parent'
    original_h=THREAD/'real_execution_v1'
    controls={
        'matrix_seal':local_ref(prepare/'MATRIX_SEAL.json',old_root/'real_once/prepare/MATRIX_SEAL.json'),
        'original_protocol':local_ref(original_path,old_root/'REAL_PROTOCOL_FROZEN.json'),
        'prepare_result':local_ref(prepare/'RESULT.json',old_root/'real_once/prepare/RESULT.json'),
        'prepare_end':local_ref(prepare/'END.json',old_root/'real_once/prepare/END.json'),
        'current_protocol':local_ref(current_path,new_root/'REAL_PROTOCOL_FROZEN.json'),
        'current_parent_result':local_ref(parent/'RESULT.json',new_root/'real_once/parent/RESULT.json'),
        'current_reused_record':local_ref(parent/'REUSED_PREPARATION.json',new_root/'real_once/parent/REUSED_PREPARATION.json'),
        'generator_geometry':local_ref(OLD_SOURCE/'teacher_geometry.py',old_root/'teacher_geometry.py'),
        'generator_prepare':local_ref(OLD_SOURCE/'prepare_matrix.py',old_root/'prepare_matrix.py')}
    for role,filename in [('start','ORIGINAL_SCIENCE_H_START.json'),('status','ORIGINAL_SCIENCE_H_STATUS_01.json'),
                          ('logs','ORIGINAL_SCIENCE_H_LOGS_01.json')]:
        controls['current_H_'+role]=create('H_CURRENT_'+role.upper()+'.json',(original_h/filename).read_bytes())
    seal=load(prepare/'MATRIX_SEAL.json')
    arrays={name:seal['rows_artifacts'][name] for name in
            ('CSR_DATA.f64le','CSR_COLUMNS.i32le','CSR_ROWPTR.i32le','BOUNDS.f64le')}
    assert sum(row['bytes'] for row in arrays.values())==2482684 and len(controls)==12
    index=dict(schema='hepta.q147-interval-farkas-saved-inputs.v1',source_worlds=177,
        rows=4569,columns=147,nonzeros=202321,controls=controls,arrays=arrays,
        metadata_only_preparation=True,numerical_payloads_opened_during_preparation=0)
    index_ref=create('ACTUAL_INPUT_INDEX.json',jb(index))
    excluded={'ACTUAL_INPUT_INDEX.json','H_CURRENT_START.json','H_CURRENT_STATUS.json','H_CURRENT_LOGS.json',
              'SOURCE_PREPARATION_INDEX.json','QUALIFICATION_SOURCE_PREPARATION.json'}
    sources={}
    for path in sorted(BASE.iterdir()):
        if path.is_file() and path.suffix in ('.py','.sh','.md','.json') and path.name not in excluded:
            raw=path.read_bytes();sources[path.name]=pin(raw)
            if path.suffix=='.py':ast.parse(raw,filename=path.name)
    assert len(sources)<=40
    common=dict(schema='hepta.q147-interval-farkas-protocol.v1',status='DRAFT_NOT_EXECUTED',
        remote_root=str(REMOTE),source_files=sources,
        static_solver_source_pins=sources['SCIPY_STATIC_SOURCE_PINS.json'],
        AS_bytes=832<<20,output_total_bytes=8<<20,terminal_reserve_bytes=1<<20,
        single_cpu=True,nice=15,numerical_environment_six_threads_one=True,native_threads_option=1,
        exact_operations=8000000,exact_value_bits=16384,exact_intermediate_bits=32770,int_max_str_digits=6000,
        reader_file_cap=4<<20,reader_total_cap=8<<20,reader_calls_cap=32,
        profile_each_read_cap=512<<20,profile_captures=2,profile_cost_in_event_budget=True,
        prior_actual_primal_attempts_started=2,original_primal_replay=False,
        new_weight_candidate=False,new_world=False,new_head=False,new_BFS=False,new_DP=False,
        actual_resource_basis='recent formal Colab/Kaggle authentication refusals retained by root; existing qualified ROG CPU source profile',
        no_prior_UNKNOWN_identity_reused=True,automatic_retry=False,
        required_assumptions=['positive original row scaling','only exact zero omitted',
            'nonzero original coefficient and bound forbidden from rounding to zero','correct standard Fraction to binary64 rounding'],
        proof_scope='fixed original 2^-40 strengthened affine directional coordinate box only')
    synthetic=dict(common,phase='synthetic',event='wsp0b80-q147-interval-farkas-synthetic-once-v1',
        CPU_soft_seconds=15,CPU_hard_seconds=16,alarm_seconds=20,outer_timeout_seconds=25,H_timeout_seconds=35,
        H_memory_max_bytes=1<<30,H_cpu_quota_percent=100,launcher='launch_synthetic_once.sh',
        fixture=dict(configurations=6561,vertex_evaluations=26244,F64_words=12,rejections=12,
            sole_synthetic_dual_LP=1,known_normalized_optimum='-1/4',actual_payload_reads=0))
    actual=dict(common,phase='actual',status='PENDING_SYNTHETIC_QUALIFICATION_AND_FINAL_REVIEW',
        event='wsp0b80-q147-sealed-csr-interval-farkas-once-v1',CPU_soft_seconds=40,CPU_hard_seconds=41,
        alarm_seconds=45,outer_timeout_seconds=50,H_timeout_seconds=60,H_memory_max_bytes=1<<30,
        H_cpu_quota_percent=100,launcher='launch_actual_once.sh',input_index=index_ref,
        synthetic_qualification=None,
        required_qualification_keys=['job_id','request_digest','start','status','logs','result','profile','protocol','end'],
        original_matrix=dict(rows=4569,columns=147,nonzeros=202321,files=4,bytes=2482684),
        dual_variables=4716,dual_inequalities=147,dual_equalities=1,new_dual_LP_calls=1,new_primal_LP_calls=0,
        exact_verification_cpu_max=12,exact_verification_wall_max=15,
        accept_only='nonnegative unmodified saved multiplier and exact interval delta>0',
        missing_or_nonpositive_witness='not verified; neither feasible nor infeasible claim')
    sref=create('SYNTHETIC_PROTOCOL_DRAFT.json',jb(synthetic))
    aref=create('ACTUAL_PROTOCOL_DRAFT.json',jb(actual))
    diff=''.join(''.join(difflib.unified_diff((BASE/'pre_final_binding_v1'/name).read_text().splitlines(True),
        (BASE/name).read_text().splitlines(True),fromfile='previous/'+name,tofile='current/'+name))
        for name in ('saved_inputs.py','run_once.py'))
    dref=create('FINAL_BINDING_SOURCE_DIFF.diff',diff.encode())
    review=dict(complete=True,preparation_scope='metadata copy/hash/AST only; no target import or numeric arrays',
        source_files=sources,source_count=len(sources),source_bytes=sum(row['bytes'] for row in sources.values()),
        synthetic_protocol=sref,actual_protocol=aref,actual_input_index=index_ref,
        source_binding_diff=dref,copied_unchanged_dependencies=copied,
        synthetic_executed=False,actual_executed=False,numeric_payloads_opened=0)
    create('FULL_REVIEW_INDEX.json',jb(review))
    print(json.dumps(dict(source_count=len(sources),synthetic=sref,actual=aref,index=index_ref),sort_keys=True))


if __name__=='__main__':main()
