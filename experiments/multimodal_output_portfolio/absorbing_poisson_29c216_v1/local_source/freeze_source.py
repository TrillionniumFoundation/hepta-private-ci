"""AUTHOR METADATA ONLY: byte identities, AST/compile, deterministic packaging.

Never imports the candidate, its inherited math, or old model modules.
"""
from pathlib import Path
import ast
import base64
import gzip
import hashlib
import io
import json
import sys
import warnings
import zipfile

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()


def write(name,raw):
    p=ROOT/name
    with p.open('xb') as f:f.write(raw)
    if p.read_bytes()!=raw:raise IOError(name)
    return {'path':str(p),**pin(raw)}


def main():
    source_files=sorted(p for p in (ROOT/'source').rglob('*') if p.is_file())
    reference_files=sorted(p for p in (ROOT/'reference').rglob('*') if p.is_file())
    deps=[]
    original_math=WORKSPACE/'ndu_saturated_clock_risk_bounds_v1/source'
    original_resources=WORKSPACE/'runtime_hia_direct_text_pipeline_v1/source/vendor_parent/core'
    for name,origin in [('source/risk_bounds.py',original_math/'risk_bounds.py'),
                        ('source/vendor/allocator.py',original_math/'vendor/allocator.py'),
                        ('source/vendor/kl_portfolio_once.py',original_math/'vendor/kl_portfolio_once.py'),
                        ('source/vendor/modal_path_budget.py',original_resources/'modal_path_budget.py'),
                        ('source/vendor/modal_recording.py',original_resources/'modal_recording.py')]:
        raw=(ROOT/name).read_bytes()
        if raw!=origin.read_bytes():raise ValueError('Inherited source changed: '+name)
        deps.append({'name':name,'original_path':str(origin),**pin(raw),'byte_identical':True})
    write('metadata/DEPENDENCIES.json',encoded({'unchanged_active_sources':deps,
        'old_model_sources_imported':False,'analysis_imported_math_and_integer_helpers_only':True,
        'old_KL_optimizer_or_old_runner_called':False}))
    raw=(ROOT/'inputs/B2_RESULT.original.json').read_bytes()
    if pin(raw)!={'bytes':1311551,'sha256':'1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'}:
        raise ValueError('Fixed complete B2 input bytes')
    parsed=json.loads(raw)
    shared=parsed['study']['shared']
    write('metadata/INPUT_BINDING.json',encoded({'schema':'ndu.modal4.absorbing-jump.input-binding.v1',
        'original_result':{'name':'inputs/B2_RESULT.original.json',**pin(raw)},
        'original_result_locator':str(WORKSPACE/'ndu_b2_saved_word_domain_v1/actual_v1/INPUT_RESULT.original.json'),
        'producer_source_manifest_sha256':parsed['source_manifest_sha256'],
        'producer_executor_manifest_sha256':parsed['executor_manifest_sha256'],
        'producer_commit':parsed['published_commit'],'fixed_old_phase':'shared',
        'episodes':['P18_08','P31_06'],'row_identities':[r['row_identity']for r in shared['rows']],
        'packet_identities':[r['packet_identity']for r in shared['rows']],
        'old_shared_phase_reference':parsed['study']['phase_references']['shared'],
        'original_root_hard_score_or_native_reexecuted':False,
        'no_new_target_file_or_N7_input':True,
        'raw_native_words_and_public_reencoded_coefficients_are_distinct':True,
        'upstream_actual_and_typed_admission_is_not_reperformed_by_this_adapter':True,
        'author_parsed_only_identity_shape_metadata_not_candidate_arithmetic':True}))
    tree=ast.parse((ROOT/'source/jump_experiment.py').read_bytes())
    node=next(n for n in tree.body if isinstance(n,ast.Assign) and any(
        isinstance(t,ast.Name) and t.id=='CALL_UPPER'for t in n.targets))
    roles=ast.literal_eval(node.value)
    if sum(roles.values())!=594:raise ValueError('Static boundary arithmetic')
    write('metadata/FIXED_MATRIX.json',encoded({'schema':'ndu.modal4.absorbing-jump.fixed-matrix.v1',
        'cases':[{'case':'DEV0','episode':'P18_08','row_index':0},
                 {'case':'DEV1','episode':'P31_06','row_index':1}],
        'endpoint_keys':'static15 and paid(m,-1),paid(m,+1), m=0..3',
        'new_generator_native_codec_target_calls':0,'ordinary_success_checks':16,
        'named_boundary_upper':roles,'total_named_boundary_upper':594,
        'exact_moment_intermediates':8,'energy_node_intermediates_upper':66,
        'boundary_counts_are_not_every_Python_or_Fraction_instruction':True,
        'actual_counts_are_unknown_until_root_run':True,'expected_exceptions_on_success':0,
        'grid_nodes_per_row':{'zero_energy':1,'positive_energy':33},
        'fixed_d':['1','1','1','1'],'fixed_rate_upper':['1','1','1','1'],
        'zero_remaining_axis_positive_work':'disable corresponding rate coordinate',
        'common_box':['-1/4','1'],'child_comparison_gate':'2*A*5/4 <= 1',
        'anchor':'saved Stop15 gross','new_utility_coefficients':'fixed public binary64 rho,kappa,A of the same saved root',
        'full_horizon_ODE':False,'automatic_adoption':False,'automatic_retry':False}))
    names=[p.relative_to(ROOT).as_posix()for p in source_files+reference_files]
    names+=['inputs/B2_RESULT.original.json','inputs/PREVIOUS_WORD_AUDIT_BINDING.original.json',
            'THEORY_ZH.md','PROTOCOL_ZH.md','API_MAP_ZH.md','metadata/INPUT_BINDING.json',
            'metadata/DEPENDENCIES.json','metadata/FIXED_MATRIX.json']
    names=sorted(names)
    if len(names)>48 or len(names)!=len(set(names)):raise ValueError('Source closure cap')
    py=[];warn=[]
    for name in names:
        if name.endswith('.py'):
            data=(ROOT/name).read_bytes()
            with warnings.catch_warnings(record=True) as got:
                warnings.simplefilter('always')
                tree=ast.parse(data,filename=name)
                compile(tree,name,'exec',dont_inherit=True)
            warn.extend({'name':name,'category':str(w.category.__name__),'message':str(w.message)}for w in got)
            py.append(name)
    if warn:raise ValueError(('Author static warning',warn))
    members=[{'name':n,**pin((ROOT/n).read_bytes())}for n in names]
    mf=encoded({'schema':'ndu.modal4.absorbing-jump.source-manifest.v1','members':members,
        'source_only':True,'old_inputs_are_immutable_saved_originals':True})
    mfpin=write('SOURCE_MANIFEST.json',mf)
    all_names=names+['SOURCE_MANIFEST.json']
    packet=encoded({'schema':'ndu.modal4.absorbing-jump.source-packet.v1',
        'source_manifest_sha256':mfpin['sha256'],
        'files':[{'name':n,**pin((ROOT/n).read_bytes()),
                  'base64':base64.b64encode((ROOT/n).read_bytes()).decode()}for n in sorted(all_names)]})
    packet_pin=write('SOURCE_PACKET.json',packet)
    gz=gzip.compress(packet,compresslevel=6,mtime=0)
    gzip_pin=write('SOURCE_PACKET.json.gz',gz)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6)as z:
        for n in sorted(all_names):
            info=zipfile.ZipInfo(n,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100600<<16;z.writestr(info,(ROOT/n).read_bytes())
    zipraw=buf.getvalue();zip_pin=write('SOURCE.original.zip',zipraw)
    with zipfile.ZipFile(io.BytesIO(zipraw))as z:
        if z.namelist()!=sorted(all_names):raise ValueError('Source ZIP namespace')
        for n in z.namelist():
            if z.read(n)!=(ROOT/n).read_bytes():raise ValueError('Source ZIP whole bytes/CRC/EOF')
    prep=(ROOT/'PREPARE_SOURCE.template.py').read_text()
    for a,b in [('__PACKET_SHA__',packet_pin['sha256']),('__MANIFEST_SHA__',mfpin['sha256']),
                ('__EXPECTED_FILES__',str(len(all_names))),('__EXPECTED_AST__',str(len(py)))]:
        prep=prep.replace(a,b)
    compile(ast.parse(prep),'metadata/PREPARE_SOURCE.py','exec',dont_inherit=True)
    preppin=write('metadata/PREPARE_SOURCE.py',prep.encode())
    runtime='/home/qian-qi/work/ndu-absorbing-jump-local-dev-29c21622-20261227-v1'
    stdin=base64.b64encode(gz).decode()
    if len(stdin.encode())>1<<20:raise ValueError('Bounded source preparation stdin')
    request={'host':'rog','cwd':'/home/qian-qi','executable':'/usr/bin/python3.14',
        'args':['-I','-B','-u','-c',prep],'stdin':stdin,'timeout_seconds':120,
        'cpu_quota_percent':100,'memory_max_bytes':512<<20,'nice':15,
        'idempotency_key':'ndu-absorbing-jump-source-29c21622-20261227-v1'}
    request_pin=write('metadata/NORMAL_SOURCE_PREPARATION_REQUEST.json',encoded(request))
    science={'host':'rog','cwd':runtime,'executable':'/usr/bin/python3.14',
        'args':['-I','-B','-u',runtime+'/source_package/source/run_once.py','--output',runtime+'/first_local_v1',
                '--expected-manifest-sha',mfpin['sha256']],
        'timeout_seconds':180,'cpu_quota_percent':100,'memory_max_bytes':512<<20,'nice':15,
        'idempotency_key':'ndu-absorbing-jump-local-first-29c21622-20261227-v1'}
    science_pin=write('metadata/NORMAL_ACTUAL_REQUEST.template.json',encoded(science))
    static=write('STATIC_REPORT.json',encoded({'passed_AST_identity_only':True,'Python':sys.version,
        'source_manifest':mfpin,'Python_AST_compile_only':py,'count':len(py),'installer_AST_count':1,
        'warnings':warn,'source_files_including_manifest':len(all_names),'source_payload_bytes':sum(x['bytes']for x in members),
        'unchanged_active_dependency_count':5,'unchanged_active_dependencies':deps,
        'complete_source_ZIP_SHA_CRC_EOF':True,'candidate_imports':0,'candidate_or_math_function_calls':0,
        'H_Git_native_model_codec_new_target_or_Rust_calls':0,'actual_new_runtime_pass':None}))
    handoff={'schema':'ndu.modal4.absorbing-jump.source-handoff.v1','status':'FROZEN_SOURCE_ONLY_PENDING_ROOT',
        'root':str(ROOT),'source_manifest':mfpin,'source_packet':packet_pin,'gzip':gzip_pin,'source_ZIP':zip_pin,
        'source_count_including_manifest':len(all_names),'AST_only':len(py),'static_report':static,
        'preparer':preppin,'source_only_request':request_pin,'actual_request_template':science_pin,
        'runtime_root':runtime,'new_named_boundary_upper':594,'cases':2,'ordinary_success_checks':16,
        'preserved_old_B2_input':pin(raw),'same_exposed_development_rows':['P18_08','P31_06'],
        'new_math_model_native_codec_new_target_calls_by_author':0,
        'explicit_new_model':'independent competing Poisson clocks; absorb after first event; local u=Stop-gross anchor',
        'v_is_noncentral_second_moment':True,'old_once_cash_identity_required':True,
        'original_nonlinear_C0_equivalence_claim':False,'actual_Brownian_sigma_Hessian_claim':False,
        'ODE_solved_or_full_horizon_optimality':False,'upstream_full_typed_originals_not_reread':True,
        'coefficient_source_scope':'public JSON reencoded F64, distinguished from exact native input_words',
        'complete_future_success_gate':'actual normal + full typed journal + source-after + complete ZIP + final receipt',
        'reference_only_Ito_draft_preserved_at':str(WORKSPACE/'runtime_hia_saturated_rate_adapter_v1'),
        'author_source_copy_failure_preserved':'metadata/AUTHOR_ASSEMBLY_FAILURE_01.json',
        'root_next':['Full source/theory/peer review','Publish new fixed profile','Optional unique source-only materialization',
                     'Root-only unique bounded local analysis','Independent saved-result readback; no original model replay']}
    hp=write('HANDOFF.json',encoded(handoff))
    index=[]
    for p in sorted(ROOT.rglob('*')):
        if p.is_file() and '__pycache__'not in p.parts and p.name!='DELIVERY_INDEX.json':
            index.append({'name':p.relative_to(ROOT).as_posix(),**pin(p.read_bytes())})
    write('DELIVERY_INDEX.json',encoded({'files':index,'candidate_execution':False}))
    print(json.dumps({'handoff':hp,'manifest':mfpin,'packet':packet_pin,'gzip':gzip_pin,
                      'source_count':len(all_names),'AST':len(py),'source_prep_request':request_pin,
                      'new_mathematical_runs':0},sort_keys=True))


if __name__=='__main__':
    main()
