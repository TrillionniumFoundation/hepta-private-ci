"""Metadata-only input admission, AST equivalence checks and v5 source freeze."""
import sys
sys.dont_write_bytecode=True
from pathlib import Path
if next(Path(__file__).resolve().parent.rglob('*.pyc'),None) is not None:
    raise RuntimeError('Unbound task bytecode caches are prohibited')
import argparse
import ast
import gzip
import hashlib
import json
from pathlib import Path
import zipfile
from shared5 import *
from extract_rules5 import build

PANEL_SHA='0066ad620e94aff521319cbc0094d19edf20bb35522255b1c88ff3ee4fb7dd44'
RESULT_SHA='85124da93e9c8bfd39df765a8d5e6a2bc37c8f5afc273e5a060f5aa38b576b70'
RAW_PANEL_SHA='2aa75fc5305f33a7f99ddfa67d92d0ee107488ac8df5a46ee9b5955e1b5fc55f'
PREFIX_SHA='a8295272853f7eb65e5e97c36f4485f9e4d6a09279ccd8c0321a2da7bcbc2cfd'

def check_stage_primitives(original):
    left=ast.parse(Path(original).read_text())
    right=ast.parse((SOURCE/'stage_owner.py').read_text())
    names=('stop','terminate_leaf','run_stage')
    proofs={}
    for name in names:
        a=next(n for n in left.body if isinstance(n,ast.FunctionDef) and n.name==name)
        b=next(n for n in right.body if isinstance(n,ast.FunctionDef) and n.name==name)
        assert ast.dump(a,include_attributes=False)==ast.dump(b,include_attributes=False)
        proofs[name]=hashlib.sha256(ast.dump(a,include_attributes=False).encode()).hexdigest()
    proof=dict(schema='hepta.saved-audit-stage-derivation.v5',original_v2_owner_sha256=digest(original),
        three_management_function_asts_equal=True,function_ast_sha256=proofs,
        scientific_execution_count=0)
    durable_json(SOURCE/'STAGE_PRIMITIVE_DERIVATION.json',proof,exclusive=True)

def prepare(original_source_root,panel_root,v2_root,failed_zip):
    original_source_root=Path(original_source_root).resolve()
    panel_root=Path(panel_root).resolve();v2_root=Path(v2_root).resolve();failed_zip=Path(failed_zip).resolve()
    output=ROOT/'actual_once';artifact=ROOT/'SAVED_NUMERIC_AUDIT_V5_EVIDENCE.zip'
    freeze_path=ROOT/'AUDIT_FREEZE.json'
    if output.exists() or artifact.exists() or freeze_path.exists():raise FileExistsError('V5 preparation identity already reserved')
    original_here=original_source_root/'tools/hcsn/posterior_nonnegative_validation_20261231_bd7197'
    if next(original_source_root.rglob('*.pyc'),None) is not None:raise ValueError('Unbound original-source bytecode cache')
    assert digest(original_here/'SOURCE_FREEZE.json')==ORIGINAL_FREEZE
    original_freeze=read_json(original_here/'SOURCE_FREEZE.json')
    assert len(original_freeze['source_sha256'])==30
    for relative,want in original_freeze['source_sha256'].items():
        assert digest(original_source_root/relative)==want
    assert digest(panel_root/'SOURCE_FREEZE.json')==ORIGINAL_FREEZE
    assert digest(panel_root/'EPISODES.jsonl.gz')==PANEL_SHA
    assert (panel_root/'EPISODES.jsonl.gz').stat().st_size==1366475
    assert digest(panel_root/'RESULTS.json')==RESULT_SHA
    raw=gzip.decompress((panel_root/'EPISODES.jsonl.gz').read_bytes())
    assert len(raw)==6836165 and hashlib.sha256(raw).hexdigest()==RAW_PANEL_SHA
    lines=raw.splitlines(keepends=True)
    assert len(lines)==1536 and all(line.endswith(b'\n') for line in lines)
    prefix=b''.join(lines[:1472])
    assert len(prefix)==6549448 and hashlib.sha256(prefix).hexdigest()==PREFIX_SHA
    scenarios=['static_iid','markov_iid','forced_iid','static_long_shift','markov_high_hazard','double_switch']
    for i,line in enumerate(lines):
        row=json.loads(line);g=i//256;j=i%256;pair=j//2;mirror=1 if j%2==0 else -1
        seed=2026123100+100000*g+pair
        assert (row['scenario'],row['scenario_index'],row['pair'],row['seed'],row['mirror'],row['row_id'])==(
            scenarios[g],g,pair,seed,mirror,2*seed+int(mirror==-1))
    result=read_json(panel_root/'RESULTS.json')
    assert result['record_kind']=='LOGICAL_UNIQUE_PANEL_PROJECTION_NOT_PHYSICAL_EXECUTION_RECEIPT'
    assert result['completed_episodes']==1536 and result['status']=='completed'
    assert result['source_freeze_sha256']==ORIGINAL_FREEZE
    assert result['source_sha256']==original_freeze['source_sha256']
    assert digest(failed_zip)=='1e0289ae3fcc37076d7d4f05619d53d0809fc1af777e9279f7aada00f9b806ba'
    with zipfile.ZipFile(failed_zip) as z:
        old=json.loads(z.read('results/EXECUTION_IDENTITY.json'))
    assert old['status']=='failed' and old['main_timed_out'] and not old['counts_finalized']
    old2=read_json(v2_root/'actual/ACTUAL_EXECUTION.json')
    assert old2['status']=='failed' and not old2['counts_finalized']
    for name,expected in [('MAIN',0),('COLD',0),('CHECKER',-15)]:
        x=read_json(v2_root/'actual'/(name+'_STAGE_RESULT.json'))
        assert x['returncode']==expected and x['leaf_reaped']
    prior=read_json(ROOT/'PRIOR_OBSERVATIONS.json')
    assert prior['representation']=='NEW_INDEX_WITH_RESERIALIZED_RETAINED_TOOL_RETURN_OBJECTS'
    terminal=prior['retained_v4_terminal_tool_return']
    assert terminal['exit_code']==0
    v4=json.loads(terminal['output'])
    assert v4['returncode']==0 and v4['status']=='completed'
    assert v4['artifact_sha256']=='15d8981d000e3ca712d62606695b91a71c00016218106f329e518ca060e045fe'
    assert prior['v4_inner_numeric_certificate_bytes_recovered'] is False
    assert prior['original_360_second_contract_status']=='CLOSED_FAILED'
    assert digest(SOURCE/'dyadic_readout.py')=='a1bbb53311da250d1554293d4d3f6fea7bba21460a0d0923441551b994559720'
    build(original_here/'verify.py',SOURCE/'original_verify_rules.py')
    check_stage_primitives(v2_root/'source/owner.py')
    for p in SOURCE.glob('*.py'):compile(p.read_text(),str(p),'exec')
    resources=resource_admission()
    env=environment()
    assert env['numpy']=='2.3.5' and env['byteorder']=='little' and env['machine'] in ('x86_64','AMD64') and env['assertions_enabled']
    by_resolved_path={}
    def add_binding(path,role):
        item=descriptor(path)
        key=item['path']
        previous=by_resolved_path.get(key)
        if previous is None:
            item['roles']=[role];by_resolved_path[key]=item
        else:
            if (previous['bytes'],previous['sha256'])!=(item['bytes'],item['sha256']):
                raise ValueError('Alias changed during metadata admission: '+key)
            previous['roles']=sorted(set(previous['roles'])|{role})
    for relative in sorted(original_freeze['source_sha256']):
        add_binding(original_source_root/relative,'original_frozen_source')
    add_binding(original_here/'SOURCE_FREEZE.json','original_source_freeze')
    for relative in ('tools/__init__.py','tools/hcsn/__init__.py'):
        q=original_source_root/relative
        if q.exists():add_binding(q,'actual_original_package_parent')
    for q in sorted(v2_root.rglob('*')):
        if q.is_symlink():raise ValueError('Symlink in restored v2 evidence: '+str(q))
        if q.is_file():add_binding(q,'restored_v2_physical_or_panel_evidence')
    for relative in PANEL_CONSUMED_FILES:
        add_binding(panel_root/relative,'explicit_actual_panel_consumer')
    add_binding(failed_zip,'original_failed_archive')
    for q in sorted(SOURCE.iterdir()):
        if q.is_symlink():raise ValueError('Symlink in v5 source')
        if q.is_file():add_binding(q,'new_v5_source')
    add_binding(ROOT/'PRIOR_OBSERVATIONS.json','historical_observation_index')
    add_binding(ROOT/'RESOURCE_DISCOVERY.public.json','preferred_cloud_discovery')
    bindings=[by_resolved_path[key] for key in sorted(by_resolved_path)]
    required=consumer_paths(original_source_root,panel_root,SOURCE)
    if set(required)-set(by_resolved_path):raise ValueError('Unbound actual consumer before freeze')
    read_roots=sorted({str(q.resolve()) for q in (ROOT,original_source_root,panel_root,v2_root,failed_zip.parent)})
    value=dict(schema='hepta.saved-data-audit-freeze.bd7197.v5',execution_id=EXECUTION_ID,
        utc=utc(),provider='LOCAL',resource_preference='HeptaRuntime Colab/Kaggle first; observed connector unavailable',
        original_source_root=str(original_source_root),panel_root=str(panel_root),v2_root=str(v2_root),
        adapter_root=str(SOURCE),output_root=str(output),artifact_path=str(artifact),
        environment=env,resource_admission=resources,
        budget=dict(new_science_seconds=120.,leaf_absolute_deadline_seconds=117.,cleanup_reserve_seconds=3.,
            outer_success_seconds=180.,failed_outer_kill_grace_seconds=2.,cpu_soft_seconds=110,cpu_hard_seconds=115,
            single_cpu=True,aggregate_address_space_upper_bytes=536870912,
            timeout_helper_address_space_bytes=67108864,owner_address_space_bytes=67108864,
            leaf_address_space_bytes=402653184,leaf_subprocesses_forbidden=True),
        expected_new_actual=dict(reference_histories=1536,reference_events=122880,reference_hypothesis_updates=1474560,
            deterministic_generator_replays=1536,deterministic_bootstrap_replays=6,readout_enclosures=24576,
            durable_pairs=768,durable_families=6,core_calls=0,model_forwards=0,cold_replays=0,new_samples=0,
            explicit_rng_activity=full_panel_explicit_rng_activity()),
        unique_panel=dict(rows=1536,compressed_sha256=PANEL_SHA,raw_sha256=RAW_PANEL_SHA,
            original_prefix_rows=1472,original_prefix_sha256=PREFIX_SHA),
        original_360_second_contract_status='CLOSED_FAILED',inherited_numeric_certificates=0,
        prior_v4_inner_numeric_evidence_not_reconstructed=True,bound_files=bindings,
        required_consumer_paths=required,task_read_roots=read_roots,
        input_binding_policy='Explicit actual consumers plus restored lineage; canonical paths deduplicated with merged roles',
        preparation=dict(model_imports=0,model_forwards=0,reference_calls=0,numpy_imports=0,
            generator_replays=0,bootstrap_replays=0,observations_generated=0),
        source_frozen_before_first_v5_scientific_dispatch=True)
    require_bound_consumer_paths(value)
    durable_json(freeze_path,value,exclusive=True)
    print(json.dumps(dict(status='FROZEN_NOT_EXECUTED',freeze_path=str(freeze_path),freeze_sha256=digest(freeze_path),
        bound_file_count=len(bindings),scientific_dispatches=0)),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('original-source-root','panel-root','v2-root','failed-zip'):p.add_argument('--'+key,required=True)
    a=p.parse_args();prepare(a.original_source_root,a.panel_root,a.v2_root,a.failed_zip)
