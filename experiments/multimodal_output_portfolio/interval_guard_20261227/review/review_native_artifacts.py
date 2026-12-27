"""Verify retained HIA evidence without executing native code or SMT."""
import hashlib
import importlib.util
import json
from pathlib import Path

GUARD = Path('/home/agent/ndu_interval_guard_20261227')
ARTIFACTS = GUARD/'native_retrieval/completed_pages'
OUT = Path(__file__).parent
EXPECTED = {
    'evaluation.json':'b96487f191065bdb04b7051a1e4d8fe9d83513071962746cc67a8a0cb1b3f9cf',
    'measurements.json':'7b1f3ba0bee28064a24aea0225c674d8173a39603d96db6a03c81eddad967814',
    'cost.json':'6612025c5e7d903365952c6a0d82ff7f538aab62e1dcc4355113630592e35aad',
    'native_evidence.json':'bbe83e0de94c48c1045698d5f1a76d0c337f8f647c8e12a8ee90c334b578c9fa',
    'build_receipt.json':'42dde828b20a0436dce190fef621a429992abb1b923267a3f0ad773a32b64e06',
    'native_artifact.so':'fd88f493d76bfcf04c2b9bbf220be62a3e1f961e1f4ac1b236a51cf1e75e7954',
    'object_artifact.o':'5c541286808aabc967e61cdd60a06174e1a12460a8c5dd383ec4ca715cc25c2d'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(name):
    return json.loads((ARTIFACTS/name).read_bytes())

def main():
    files = {}
    for name,expected in EXPECTED.items():
        path = ARTIFACTS/name
        assert sha(path) == expected, name
        files[name] = {'local_path':str(path),'bytes':path.stat().st_size,'sha256':expected,
                       'exceeds_512000_byte_git_blob_limit':path.stat().st_size > 512000}
    workload_path = GUARD/'workload.json'
    assert sha(workload_path) == '44cab5d975ecfc77db29afa9ba948acd11029155b2ee0d86857645259737a82e'
    assert sha(GUARD/'choose_interval.hia') == '220bf30b9879ad0e1e8ee23f76a3488f10f2058674c627be0698b3e87e9cb934'
    workload = json.loads(workload_path.read_bytes())
    measurement,evaluation,evidence,build = [read(n+'.json') for n in ('measurements','evaluation','native_evidence','build_receipt')]
    assert measurement['workload']['sha256'] == sha(workload_path)
    assert len(workload['cases']) == len(measurement['observations']) == measurement['planned_cases'] == 368
    assert measurement['planned_workload_complete'] and evaluation['planned_workload_complete']
    assert evaluation['report_complete'] and evaluation['termination_confirmed']
    assert measurement['outcome'] == evaluation['outcome'] == 'unchanged'
    assert measurement['metric'] == 'artifact_bytes'
    assert int(measurement['baseline_value']) == int(measurement['candidate_value']) == files['native_artifact.so']['bytes']
    assert measurement['improvement_ratio'] == 0 and not evaluation['net_optimization_benefit_proved'] and not evaluation['adopted']
    core = '14e8002a45dfae59dc3a193b852fe12b46ea82f1eaeda407ac1c735754c9fdc8'
    for side in ('baseline','candidate'):
        assert evaluation[side+'_core_sha256'] == core
        assert measurement[side+'_artifact']['sha256'] == EXPECTED['native_artifact.so']
    assert build['core_sha256'] == core and build['object_sha256'] == EXPECTED['object_artifact.o']
    assert build['native_artifact']['sha256'] == EXPECTED['native_artifact.so']
    spec = importlib.util.spec_from_file_location('exact_interval_policy',GUARD/'interval_policy.py')
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    counts = {'returned':0,'trapped':0,'large_integer_argument_occurrences':0,'cases_with_large_integer_arguments':0}
    maximum_argument = 0
    elapsed_native = {side:0 for side in ('baseline','candidate')}
    trap_codes = {side:[] for side in ('baseline','candidate')}
    for index,(case,observation) in enumerate(zip(workload['cases'],measurement['observations'])):
        assert observation['index'] == index and observation['function'] == case['function'] == 'choose'
        args = case['arguments']
        assert args == observation['arguments'] and len(args) == 6
        assert all(type(x) is int and 0 <= x <= 2**64-1 for x in args)
        large = sum(x > 2**53 for x in args)
        counts['large_integer_argument_occurrences'] += large
        counts['cases_with_large_integer_arguments'] += bool(large)
        maximum_argument = max(maximum_argument,*args)
        expected = case['expected']
        try:
            value = policy.choose(tuple(zip(args[::2],args[1::2])))
        except ValueError:
            assert expected['status'] == 'trapped'
        else:
            assert expected == {'status':'returned','values':[value]}
        counts[expected['status']] += 1
        for side in ('baseline','candidate'):
            native,vm = observation[side+'_native'],observation[side+'_vm']
            assert native['status'] == vm['status'] == expected['status']
            assert vm['ledger']['input_sha256'] == vm['ledger']['program_sha256'] == core
            assert vm['ledger']['source_used'] is False
            if expected['status'] == 'returned':
                assert native['values'] == vm['values'] == expected['values'] and native['mismatch'] is False
                elapsed_native[side] += int(native['elapsed_ns'])
            else:
                assert native['returncode'] == -6
                trap_codes[side].append(native['returncode'])
            resources = vm['ledger']['resources']
            assert all(resources[k] == 0 for k in ('allocations','frees','live_bytes','live_local_loans','live_owners','peak_bytes'))
    assert counts['returned'] == 365 and counts['trapped'] == 3 and maximum_argument == 2**64-1
    for side in ('baseline','candidate'):
        normal = measurement['native_runs'][side]['normal']['report']
        assert normal['complete'] and normal['completed_cases'] == normal['measured_calls'] == 365
        assert len(normal['observations']) == 365
        assert all(x['status'] == 'returned' and x['mismatch'] is False for x in normal['observations'])
        assert sum(int(x['elapsed_ns']) for x in normal['observations']) == elapsed_native[side]
    proof = evidence['validation']
    assert evidence['outcome'] == 'proved' and proof['ok'] and proof['complete'] and proof['core_sha256'] == core
    assert proof['image_binding']['final_image_sha256'] == EXPECTED['native_artifact.so']
    assert proof['image_binding']['object_sha256'] == EXPECTED['object_artifact.o']
    obligations = proof['obligations']
    assert len(obligations) == len(evidence['queries']) == 5
    expected_names = ['caller_contract_nonvacuous','machine_memory_access_bounds','sysv_stack_alignment_and_preservation',
        'all_inputs_reach_a_terminal_model_outcome','core_to_final_image_return_abort_and_caller_bytes']
    assert [x['name'] for x in obligations] == expected_names
    for obligation,query in zip(obligations,evidence['queries']):
        assert obligation['result'] == obligation['expected'] and obligation['query_file'] == query['name']
        assert obligation['query_sha256'] == query['sha256'] == query['artifact']['sha256']
    assert [x['result'] for x in obligations] == ['sat','unsat','unsat','unsat','unsat']
    assert evidence['proof_binding']['status'] == 'proved' and not evidence['proof_binding']['global_safety_proved']
    result = {'schema':'hepta.ndu.interval-native-original-artifact-review.v1','passed':True,
        'source_sha256':sha(Path(__file__)),'artifacts':files,'workload_sha256':sha(workload_path),
        'python_reference_source_sha256':sha(GUARD/'interval_policy.py'),'core_sha256':core,
        'all_original_artifact_bytes_hash_verified':True,'integer_parser':'Python json.loads, exact int; no JavaScript numeric round trip',
        'cases':counts,'maximum_argument':maximum_argument,'baseline_and_candidate_native_and_vm_matched_all_cases':True,
        'native_returned_call_elapsed_ns_sum':elapsed_native,
        'timing_scope':'Original observed 365 normal calls per side, including ctypes FFI overhead; no speedup test or new timing execution.',
        'trap_process_returncodes':trap_codes,'proof_obligations':obligations,
        'proof_claim':evidence['proof_binding']['property'],'proof_assumptions':evidence['proof_binding']['assumptions'],
        'unproved_obligations':evidence['proof_binding']['unproved_obligations'],
        'native_evaluation_reexecuted':False,'native_binary_reexecuted':False,'solver_reexecuted':False,
        'observed_outcome':'unchanged','net_optimization_benefit_proved':False,
        'large_artifact_delivery':'Complete original measurements.json and cost.json require authorized release assets; do not split into Git blobs or change repository limits.',
        'scope':'A six-u64 three-action interval guard and its retained final ELF; not a neural-generator, floating-point NDU, universal HIA-soundness, or all-modal optimality proof.'}
    (OUT/'NATIVE_ARTIFACT_REVIEW.json').write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+'\n')
    print(json.dumps({'passed':True,'cases':counts,'maximum_argument':maximum_argument,'obligations':5,
                      'artifact_bytes':{k:v['bytes'] for k,v in files.items()}}))

if __name__ == '__main__':
    main()
