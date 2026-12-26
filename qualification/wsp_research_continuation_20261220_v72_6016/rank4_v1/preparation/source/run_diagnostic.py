"""SOURCE_ONLY; root must admit the frozen contract before the sole child."""
from pathlib import Path
import argparse
import json
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rank4_binding import admit, recheck, sha
from exact_compatibility import Budget, Unresolved, diagnose
from evidence_store import Evidence, json_bytes, write_once


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--protocol', required=True)
    args = parser.parse_args()
    start_cpu, start_wall = time.process_time_ns(), time.monotonic_ns()
    protocol_path = Path(args.protocol).resolve()
    raw = protocol_path.read_bytes()
    q0 = json.loads(raw)
    out = Path(q0['scientific_output'])
    if out.exists():
        raise ValueError('create-only scientific output')
    out.mkdir(mode=0o700)
    budget = None
    store = None
    progress = {'active_column': None, 'completed_columns': 0, 'basis_rank_so_far': 0, 'rank_G': None}
    status, conclusion, error, index = 'FAILED', None, None, None
    input_source_unchanged = False
    try:
        q, raw_bound, original, factors_raw = admit(protocol_path)
        if raw_bound != raw:
            raise ValueError('protocol changed before binding')
        budget = Budget()
        store = Evidence(out, Unresolved)
        conclusion = diagnose(original['scorer1_packed'], factors_raw, store, budget, progress)
        done = conclusion['completed_columns']
        if store.written['TARGETS.bin'] != 328 * done or len(store.objects) != 2 * done:
            raise ValueError('full committed targets/relations')
        if budget.counts['initial_f32_decodes'] != 390144:
            raise ValueError('all fixed original words decoded')
        if budget.counts['target_products'] != 1536 * done or budget.counts['target_additions'] != 1536 * done:
            raise ValueError('full target counts')
        if conclusion['decision'] == 'COMPATIBLE_CERTIFIED' and done != 504:
            raise ValueError('compatibility requires all columns')
        if conclusion['decision'] == 'INCOMPATIBLE_CERTIFIED' and not (out / 'INCOMPATIBILITY_WITNESS.json').is_file():
            raise ValueError('complete original-word incompatibility witness')
        status = 'COMPLETED'
    except Unresolved as exc:
        status = 'UNRESOLVED_RESOURCE_CAP'
        error = {'type': type(exc).__name__, 'message': str(exc)}
        conclusion = {'decision': 'UNRESOLVED', 'rank_G': progress['rank_G'],
                      'rank_joint': None, 'rank_joint_lower_bound': progress['basis_rank_so_far'],
                      'rank_N': None, 'rank_N_computed': False,
                      'completed_columns': progress['completed_columns']}
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    finally:
        try:
            if store is not None:
                index = store.finish()
            if 'original' in locals():
                recheck(q, original, protocol_path.parent / 'source')
                if protocol_path.read_bytes() != raw:
                    raise ValueError('protocol changed after arithmetic')
                input_source_unchanged = True
        except BaseException as exc:
            status = 'FAILED_RETENTION_OR_IDENTITY'
            error = {'type': type(exc).__name__, 'message': str(exc), 'previous': error}
            conclusion = None
    result = {'schema': 'pocket4.rank4-compatibility.result.v1', 'key': q0['key'],
              'status': status, 'conclusion': conclusion, 'error': error,
              'protocol_sha256': sha(raw), 'progress': progress,
              'counts': budget.counts if budget else None,
              'max_integer_bits': budget.max_integer_bits if budget else None,
              'basis_object_bytes': budget.basis_object_bytes if budget else None,
              'input_source_pins_unchanged': input_source_unchanged,
              'evidence_complete_index_written': index is not None,
              'new_Gram_matrices': 0, 'new_projector_or_candidate': 0,
              'new_model_forward': 0, 'new_optimization_solver_calls': 0,
              'new_native_calls': 0, 'new_training_steps': 0,
              'exact_fraction_free_diagnostic_started': budget is not None,
              'actual_rank_N_not_computed': True,
              'scope': 'Exact real coefficient-map compatibility on the fixed original scorer1 inputs only; no F32 edit or end-to-end/NDU conclusion.',
              'worker_cpu_ns_before_result': time.process_time_ns()-start_cpu,
              'worker_wall_ns_before_result': time.monotonic_ns()-start_wall}
    data = json_bytes(result)
    if len(data) > 131072:
        raise ValueError('terminal cap')
    write_once(out / 'RESULT.json', data)
    print(json.dumps({'status': status, 'conclusion': conclusion, 'counts': result['counts']}, sort_keys=True))
    return 0 if status in ('COMPLETED', 'UNRESOLVED_RESOURCE_CAP') else 1


if __name__ == '__main__':
    sys.exit(main())
