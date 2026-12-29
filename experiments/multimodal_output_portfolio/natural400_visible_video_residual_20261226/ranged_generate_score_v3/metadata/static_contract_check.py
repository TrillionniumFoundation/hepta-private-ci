"""Metadata/AST checks only. No candidate module is imported or called."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import time

BASE=Path('/workspace/scratch/29c21622cfa1')
ROOT=BASE/'repo_audit_range_generate_group_v3'
SRC=ROOT/'source'
OLD=BASE/'repo_audit_range_generate_recovered_v2'

def load(p):return json.loads(p.read_bytes())
def identity(b):return {'bytes':len(b),'sha256':sha256(b).hexdigest()}
def section(path,name):
    raw=path.read_text();tree=ast.parse(raw)
    node=next(n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name)
    return ast.get_source_segment(raw,node)

start=time.monotonic();rows=[]
def check(name,condition,details=None):
    row={'name':name,'passed':bool(condition),'details':details}
    rows.append(row)
    if not condition:raise AssertionError(name)

baseline=load(OLD/'SOURCE_MANIFEST.json')
check('original_v2_source_all53_unchanged',
    set(p.name for p in OLD.iterdir())=={r['path'] for r in baseline['members']}|{'SOURCE_MANIFEST.json'}
    and all(identity((OLD/r['path']).read_bytes())=={k:r[k] for k in ('bytes','sha256')} for r in baseline['members']))

compiled=[]
for path in sorted(SRC.glob('*.py')):
    raw=path.read_bytes();parsed=ast.parse(raw,filename=path.name)
    compile(parsed,path.name,'exec',dont_inherit=True)
    compiled.append({'path':path.name,**identity(raw)})
check('37_python_ast_compile_only',len(compiled)==37,compiled)

group=load(SRC/'GROUP_STORAGE_CONTRACT.json')
erp=load(SRC/'ENCODER_RECOVERY_CONTRACT.json')
pure=BASE/'runtime_hia_dense_group_v4/pure_profile_v2/frozen_source'
check('five_qualified_modules_exact',group['shared_modules']==erp['shared_storage_modules']
    and all(identity((SRC/n).read_bytes())==pin and (SRC/n).read_bytes()==(pure/n).read_bytes()
            for n,pin in group['shared_modules'].items()),group['shared_modules'])
check('pure10_actual_fixed_normal',group['actual_qualification']['normal_job_id']=='1a2b4a130bf-d253-35e89'
    and group['actual_qualification']['normal_status']=={'bytes':730,'sha256':'2fbb303f1468951091ab322ea0bad39d6fbe7e242e9e241784fb2c3619d2eb12'}
    and group['actual_qualification']['normal_logs']=={'bytes':2608,'sha256':'9e81ac775809c0bc968cbf301612daedb129ecd27da5eead0d1d9d390774ff55'})

delta=load(SRC/'NUMERIC_WIRING_DELTA.json')
check('twenty_original_members_and_v2_fresh_generate_exact',len(delta['unchanged_original_numeric_members'])==20
    and all((SRC/r['name']).read_bytes()==(OLD/r['name']).read_bytes()
            for r in delta['unchanged_original_numeric_members'])
    and (SRC/'fresh_generate.py').read_bytes()==(OLD/'fresh_generate.py').read_bytes())
check('v2_source_consumer_numeric_fields_unchanged',all((SRC/n).read_bytes()==(OLD/n).read_bytes() for n in (
    'range_stage_inputs.py','range_stage_common.py','range_recovered_encoder.py','range_recovered_returns.py',
    'range_recovered_words.py','ENCODER_RECOVERY_CONTRACT.json','ENCODER_FAILED_PRIOR_FIXED.json',
    'ENCODER_NUMERIC_WORDS.json','INPUT_BINDING_TEMPLATE.json','ORIGINAL_NUMERIC_CLOSURE.json',
    'TARGET_PRODUCERS.json','MODEL_API.original.json','RUNTIME_LOCK.original.json','UPSTREAM_ENVIRONMENT.json',
    'SELECTED_METADATA.original.json')))
check('unchanged_saved_graph_and_hard_payload_comparison_bodies',all(
    section(SRC/'range_generation_gate.py',n)==section(OLD/'range_generation_gate.py',n)
    for n in ('expected_generation_calls','export_payloads','GraphView')))

before=(OLD/'range_recovered_prior.py').read_text()
replacement='''and process.get("finalization_errors")==[]
         and receipt.get("finalization_errors")==[{"message":"Phase did not finish successfully",
             "stage":"phase_finalization","type":"RuntimeError"}]'''
after=before.replace('and process.get("finalization_errors")==[] and receipt.get("finalization_errors")==[]',replacement)
check('admission_fix_is_only_one_exact_replacement',after!=before and after==(SRC/'range_recovered_prior.py').read_text())
saved=BASE/'repo_audit_generation_v2_first_failure/originals/science/admitted'
old_failure=load(saved/'0032_failed_FAILURE.json')
old_process=load(saved/'0035_failed_PROCESS.json')
old_receipt=load(saved/'0036_failed_RECEIPT.json')
check('exact_saved_historical_abi',identity((saved/'0032_failed_FAILURE.json').read_bytes())=={
    'bytes':1976,'sha256':'6d5f4c705098efa20872fb1ebd04da46dd7e52b53c0d3e80ca7a05c967987954'}
    and identity((saved/'0036_failed_RECEIPT.json').read_bytes())=={
    'bytes':2941,'sha256':'10d41af8278e427f7e8ae81a223c6b5fe53ba18562724b40287f1d12b3d011f7'}
    and old_failure['type']=='RuntimeError'
    and old_failure['message']=='Before-next-operation resource boundary'
    and old_process['status']==old_receipt['status']=='FAILED'
    and old_process['finalization_errors']==[]
    and old_receipt['finalization_errors']==[{'message':'Phase did not finish successfully',
        'stage':'phase_finalization','type':'RuntimeError'}],
    'Evaluated saved JSON fields only; no candidate admission or scientific callback was executed.')

old_plan=load(OLD/'PLAN_FIXED.json');plan=load(SRC/'PLAN_FIXED.json')
limits=('work_seconds','cpu_seconds','child_wait_seconds','outer_cpu_seconds','normal_seconds',
    'normal_cpu_percent','normal_memory_bytes','child_memory_bytes','outer_memory_bytes','nice',
    'output_bytes','generation_return_bytes','scoring_return_bytes','prefix_bytes','archive_bytes','free_bytes')
check('all_sixteen_resource_limits_unchanged',all(plan[k]==old_plan[k] for k in limits),{k:plan[k] for k in limits})
check('new_owned_paths_and_key',plan['source_root']==plan['workspace']+'/source'
    and plan['output']==plan['workspace']+'/first_generate_score_v3'
    and plan['workspace'].endswith('-v3') and plan['normal_h_idempotency_key'].endswith('-v3')
    and all(plan[k]!=old_plan[k] for k in ('workspace','source_root','output','normal_h_idempotency_key')))
pub=load(SRC/'ROOT_PUBLICATION_TEMPLATE.json')
check('publication_and_input_shape_consistent',pub['schema']=='natural400.ranged-generate-score.authorization.v3'
    and pub['output']==plan['output'] and pub['normal_h_idempotency_key']==plan['normal_h_idempotency_key']
    and pub['execution_authorized'] is False and pub['source_only_template'] is True
    and load(SRC/'INPUT_BINDING_TEMPLATE.json')['schema']=='natural400.ranged-generate-score.inputs.v2')
check('source_plan_protocol_schemas_v3',plan['schema']=='natural400.ranged-generate-score.plan.v3'
    and load(SRC/'PROTOCOL.json')['schema']=='natural400.ranged-generate-score.protocol.v3'
    and load(SRC/'PROTOCOL.json')['resources']==plan
    and 'natural400.ranged-generate-score.source.v3' in (SRC/'range_stage_archive.py').read_text())

symbolic=[]
for routed in range(17):
    generation_calls=560+18*routed;scoring_calls=176
    generation_captures=2*generation_calls+35+16+48+1
    scoring_captures=2*scoring_calls+1+16+64+1+48+3+16+2
    symbolic.append({'r':routed,'calls':generation_calls+scoring_calls,
        'generation_captures':generation_captures,'scoring_captures':scoring_captures,
        'captures':generation_captures+scoring_captures,
        'events':4,'frames':generation_captures+scoring_captures+4,
        'old_frames':2463+54*routed,
        'count_only_groups_ignoring_byte_cuts':(generation_captures+31)//32+19})
check('unchanged_science_and_changed_storage_symbolic_counts',all(r['calls']==736+18*r['r']
    and r['captures']==1723+36*r['r'] and r['scoring_captures']==503
    and r['frames']==1727+36*r['r'] and r['old_frames']-r['frames']==r['calls'] for r in symbolic),symbolic)

target=(SRC/'range_target_release.py').read_text()
old_target=(OLD/'range_target_release.py').read_text()
expected=old_target.replace('natural400.ranged-generation-closed.v1','natural400.ranged-generation-closed.v3')
expected=expected.replace('             and proof.get("target_bodies_opened")==0 and self.actual_open_attempts==0',
    '             and proof.get("group_acknowledged_complete") is True\n'
    '             and proof.get("all_complete_typed_captures_read") is True\n'
    '             and proof.get("complete_typed_capture_count")==1220+36*proof["actual_routed_repairs"]\n'
    '             and proof.get("target_bodies_opened")==0 and self.actual_open_attempts==0')
expected=expected.replace('# This snapshot has no target body. The audit capability is opened only after it is retained.',
    '# This snapshot has no target body. Its append is not a durable receipt.')
expected=expected.replace('    private_gate.release(paths,proof,proof_raw)',
    '    meter.store.flush("before_private_target_release")\n    private_gate.release(paths,proof,proof_raw)')
check('target_module_only_strengthens_ack_boundary',target==expected)
runner=(SRC/'run_range_generate_score.py').read_text()
check('syntactic_generation_close_full_readback_before_target',runner.index('generation_close=stores["generation"].close()')
    <runner.index('generation_proof=close_readback(')<runner.index('targets=release_targets('))

report={'schema':'natural400.generation-v3.static-contract-review.v1','passed':all(r['passed'] for r in rows),
    'checks':rows,'check_count':len(rows),'ast_compiled':len(compiled),
    'elapsed_wall_seconds':time.monotonic()-start,
    'candidate_modules_imported':0,'candidate_functions_called':0,'new_qualification_cases_executed':0,
    'new_model_forward_pooling_codec_generation_scoring_target_reads':0,'network_calls':0,
    'scope':'Local byte comparisons, saved public-control JSON and syntax compilation only. Not runtime ABI integration or science success.'}
out=ROOT/'metadata/STATIC_CONTRACT_CHECKS.json'
out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'path':str(out),**identity(out.read_bytes()),'checks':len(rows),'ast':len(compiled),'passed':report['passed']}))
