"""Read retained original records; publish factual results without host paths."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import time

ROOT=Path(__file__).resolve().parent
ACTUAL=ROOT/'actual_v1'
OUTPUT=ROOT/'public_actual_v1'


def read(path):return json.loads(path.read_bytes())


def main():
    started=time.perf_counter();cpu=time.process_time()
    r=read(ACTUAL/'SYMBOLIC_UNIT_RESULTS_V1.json');op=read(ACTUAL/'SYMBOLIC_UNIT_OPERATOR_V1.json')
    freeze=read(ROOT/'SYMBOLIC_UNIT_FREEZE_V1.json')
    assert r['status']==op['status']=='symbolic_units_passed_full_artifact_chain_pending'
    assert op['child_terminated'] and op['returncode']==0 and not op.get('timed_out')
    assert op['source_before']==op['source_after']==freeze['files'] and op['source_unchanged']
    for name,expected in op['output_files_before_operator_receipt'].items():
        data=(ACTUAL/name).read_bytes()
        assert {'bytes':len(data),'sha256':sha256(data).hexdigest()}==expected
    queries=r['queries'];trace=[json.loads(s) for s in (ACTUAL/'QUERY_TRACE.jsonl').read_text().splitlines()]
    assert len(queries)==16 and len(trace)==32 and r['methods_run']==6 and r['failures']==r['errors']==0
    for i,q in enumerate(queries):
        data=(ACTUAL/f'query_{i:02d}.smt2').read_bytes()
        assert q['index']==i and q['status']=='completed' and q['result']==q['expected']
        assert q['query_sha256']==sha256(data).hexdigest() and q['query_bytes']==len(data)
        begin,end=trace[2*i]['query'],trace[2*i+1]['query']
        assert begin['index']==i and begin['status']=='attempted' and all(q[k]==v for k,v in end.items())
        assert set(q)-set(end)==({'decoded_instructions','machine_bytes_hex','machine_steps'} if 2<=i<=13 else set())
        if q['result']=='sat':
            w=q['counterexample'];x=int(w['x']);actual=int(w['mutant']);expected=int(w['expected'])
            independent=(x//(1<<32) if q['name']=='mutant_arithmetic_instead_of_logical' else
                (x//(1<<31))%2 if q['name']=='mutant_stale_cf' else int(x//(1<<32)==0))
            assert expected==independent and actual!=expected
    assert sum(q['result']=='unsat' for q in queries)==13 and sum(q['result']=='sat' for q in queries)==3
    observed=r['observed_process']
    assert len(observed['cpu_affinity'])==1 and observed['address_space_limit']==[536870912,536870912] and observed['cpu_seconds_limit']==[60,61]
    assert r['solver_identity']=={'name':'Z3',**freeze['required_solver']}
    summary={'schema':'pft971240.hia-shr32-symbolic-public-results.v1','status':'passed_for_frozen_symbolic_units',
        'scope':'AST-selected exact Core theory plus complete x64 model; artificial raw machine bytes',
        'identities':{'source_freeze_sha256':sha256((ROOT/'SYMBOLIC_UNIT_FREEZE_V1.json').read_bytes()).hexdigest(),
            'source_archive_sha256':'82de968a4c1d3ed112842d2ec871926ceb1b7b506ab4d0a97ba0cde271f3881b',
            'raw_results_sha256':sha256((ACTUAL/'SYMBOLIC_UNIT_RESULTS_V1.json').read_bytes()).hexdigest(),
            'raw_operator_sha256':sha256((ACTUAL/'SYMBOLIC_UNIT_OPERATOR_V1.json').read_bytes()).hexdigest(),
            'summary_source_sha256':sha256(Path(__file__).read_bytes()).hexdigest()},
        'source_before_after':op['source_after'],'source_unchanged':True,'solver_identity':r['solver_identity'],
        'methods_run':r['methods_run'],'failures':r['failures'],'errors':r['errors'],'counts':r['counts'],
        'query_instances':16,'distinct_query_file_sha256':len({q['query_sha256'] for q in queries}),'trace_rows':32,
        'unsat_correct_model_queries':13,'sat_deliberately_mutated_model_queries':3,'queries':queries,
        'unittest_stdout':r['stdout'],'actual_process':{k:observed[k] for k in ['python','cpu_affinity','address_space_limit','cpu_seconds_limit']},
        'actual_cgroup_independently_observed':False,'child_process_limits_observed_and_checked':True,
        'cost':{**op['cost'],'nested_model_and_unit_wall_seconds':r['wall_seconds'],
            'nested_query_wall_sum_seconds':sum(q['wall_seconds'] for q in queries),
            'wall_measurement_scope_precise':'operator start before source-before check through result validation/cleanup; excludes final source-after check/output inventory/receipt write',
            'readback_and_library_cost_included':False,'full_research_cost_complete':False},
        'qualification_processes':1,'qualification_reruns':0,'dependency_installs':0,'live_changes':0,
        'hia_service_requests':0,'hia_native_images_built_or_executed':0,'solver_native_library_loaded':True,
        'models_executed':0,'npz_loads':0,'weights_changed':0,'whole_checker_imported':False,
        'whole_program_admission':False,'elf_binding':False,'native_hia_proof_receipt_issued':False,
        'full_wide_u64_chain_complete':False,'kernel_proof_of_hardware_isa_or_checker_soundness':False,
        'private_locators_redacted':True,'trace_note':'12 machine rows add code/instruction/step metadata after the completion-trace append'}
    assert observed['sys_executable'] not in json.dumps(summary)
    OUTPUT.mkdir(exist_ok=False)
    with (OUTPUT/'SHR32_SYMBOLIC_PUBLIC_RESULTS_V1.json').open('x') as f:json.dump(summary,f,indent=2,sort_keys=True);f.write('\n')
    analysis={'schema':'pft971240.hia-shr32-readonly-summary-execution.v1','status':'completed',
        'source_sha256':summary['identities']['summary_source_sha256'],'wall_seconds':time.perf_counter()-started,
        'cpu_seconds':time.process_time()-cpu,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'scope':'local read-only metadata/SMT identity and summary generation; excluded from symbolic qualification cost',
        'smt_calls':0,'remote_reads':0,'native_or_model_executions':0}
    with (OUTPUT/'READONLY_SUMMARY_EXECUTION_V1.json').open('x') as f:json.dump(analysis,f,indent=2);f.write('\n')
    print(json.dumps({'status':summary['status'],'query_counts':[13,3],
        'public_result_sha256':sha256((OUTPUT/'SHR32_SYMBOLIC_PUBLIC_RESULTS_V1.json').read_bytes()).hexdigest(),
        'analysis':analysis},indent=2))


if __name__=='__main__':main()
