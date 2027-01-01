"""Bind source-only drafts; no target import, actual model reads or execution."""
from pathlib import Path
import hashlib,json

ROOT = Path(__file__).resolve().parent
SOURCES = (
    'MATHEMATICS_ZH.md','ORIGINAL_NUMERIC_PROFILE.json','REUSED_SOURCE_IDENTITIES.json',
    'interval_math.py','interval_oracle.py','body_words.py','belief_inputs.py','qualify_belief.py',
    'belief_pipeline.py','synthetic_checks.py','run_synthetic_once.py','run_real_once.py','prepare_protocols.py',
    'dyadic_exact.py','dual_projection.py','export_inputs.py','sparse_oracle.py','cached_program.py',
    'joint_deploy.original.py','numeric_profile.py','event_io.py','own_evaluation.py','actual_check.py')


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def main():
    sources = {name: identity((ROOT/name).read_bytes()) for name in SOURCES}
    common = dict(status='DRAFT_NOT_FOR_EXECUTION', sources=sources, production_or_broker_changes=0,
        existing_failures_or_UNKNOWN_replayed=False,
        env={key: '1' for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS',
                                 'NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS')})
    synthetic = dict(common, schema='hepta.belief49.synthetic-protocol.v1',
        event='wsp0b80-belief49-synthetic-once-v1', actual_private_inputs=0,
        limits=dict(CPU_soft=8, CPU_hard=9, AS_bytes=512*1024**2, wall_alarm=15,
                    timeout_seconds=20, output_bytes=4*1024**2),
        scope='independent Decimal100 interval probes, exact49 words, dense/oracle comparison, closed-form projection,8 negative fixtures')
    binding_path = ROOT/'REAL_INPUT_BINDING.json'
    binding = json.loads(binding_path.read_bytes()) if binding_path.exists() else {}
    real = dict(common, schema='hepta.belief49.actual-projection-protocol.v1',
        event='wsp0b80-belief49-projection-once-v1',
        root='/home/qian-qi/wsp0b80-belief49-safe-projection-v1-20261221',
        export_root='/home/qian-qi/wsp0b80-head147-reward-only-export-preparation-v1/export_once',
        export_manifest=dict(bytes=96498, sha256='7fa5bc6ef1fde7390510a49777c67382e48e9a5e5d93cc5d693ecbe3d1012c26'),
        export_result=dict(bytes=8051, sha256='3f51c31b49d9242ff909bb2f4da7852e864df72c673d8548ac04a5a34d1bc2d6'),
        qualified_baseline=binding.get('qualified_baseline'), belief_reference_body=binding.get('belief_reference_body'),
        synthetic_result=None, pending_bindings=['completed original baseline','sealed old Belief49 reference','synthetic result'],
        fixed_scientific_axis=dict(worlds=177, states=76984, mutable_words=49, protected_words=147,
            interval_rows_maximum=153968, alphas_hex=[float(x).hex() for x in (1.,1.-2.**-40,.5,0.)],
            actual_candidate_head_calls_maximum=230952, new_parent_baseline_head_calls=0,
            original_rho_squared='7473634191514381335401/18889465931478580854784'),
        baseline_policy='Reuse only completed same-original-AST full76984 baseline with allQ/action words matching; preserve originalH identity. Actual candidate checks protectedQ0-3 words again.',
        method_order=['derive saved-logit parent-feasible intervals','fixed bounded floating projection',
            'all four actual bodies exact row/radius check before forward','actual unchangedQ/action-advantage gate',
            'selected exact own occupancy/direct-reward identity if actions change'],
        solver=dict(max_dimension=49,max_constraints=153968,max_queries=256,max_updates=1024),
        limits=dict(CPU_soft=180,CPU_hard=181,AS_bytes=768*1024**2,NOFILE=128,FSIZE_bytes=4*1024**2,
            wall_alarm=220,wrapper_timeout=240,H_timeout=270,H_memory_max_bytes=1024**3,H_cpu_quota_percent=100,
            exact_CPU_reserve=160,exact_wall_reserve=195,finalization_CPU_reserve=170,finalization_wall_reserve=205,
            output_bytes=64*1024**2,terminal_reserve_bytes=1024**2,exact_operation_cap=160000000,exact_bit_cap=8192),
        route='Same qualified ROG numeric producer and existing own28.9MB immutable export; exceeds observed private Colab8MiB input cap. No current GPU unavailability claim.',
        prohibited=['new fitting','new Actor/hidden reconstruction','new optimal DP','independent payload inputs',
                    'alpha search after actual gate','production activation'])
    for name, value in [('SYNTHETIC_PROTOCOL_DRAFT.json',synthetic),('REAL_PROTOCOL_DRAFT.json',real)]:
        raw=(json.dumps(value,indent=2,sort_keys=True)+'\n').encode()
        (ROOT/name).write_bytes(raw)
        print(json.dumps(dict(name=name, **identity(raw))))


if __name__ == '__main__':
    main()
