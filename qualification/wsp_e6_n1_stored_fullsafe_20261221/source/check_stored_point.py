"""One admitted N1 terminal, two native calls and conditional complete safe readout."""
import gzip
import json
import sys
import time
import traceback
from fractions import Fraction
from pathlib import Path
import durable


def main(path, output):
    durable.checks_enabled()
    protocol_raw = path.read_bytes(); protocol = json.loads(protocol_raw)
    if protocol['review_complete'] is not True or protocol['maximum_solver_calls'] != 0 or protocol['maximum_candidates'] != 1:
        raise ValueError('reviewed one stored candidate and zero solver required')
    import numpy as np
    import threadpoolctl
    import load_shared_problem as common
    import exact_shared_final
    import admit_inputs
    import stored_model
    import native_stage
    import integer_head
    if np.__version__ != '2.3.5' or not sys.version.startswith(protocol['python_version']+' '):
        raise ValueError('frozen host numerical container version')
    wall, cpu = time.monotonic(), time.process_time()
    counts, files, native_journal = {}, [], None
    result = dict(scientific_key=protocol['scientific_key'], scientific_completed=False,
                  status='ADMISSION_STARTED', counts=counts, native_counts={},
                  new_solver_calls=0, new_training_steps=0, new_Actor_calls=0,
                  new_value_DP_calls=0, new_advantage_rows=0,
                  new_floating_head_calls=0, new_H_or_B_forward_calls=0,
                  new_HIA_emissions=0, Fresh6_read=False, blind_data_read=False,
                  actual_NDU_or_deployment_admitted=False, required_allowed_filter_inherited=True)
    def event(kind, **fields):
        durable.event(output/'WORK_EVENTS.jsonl', kind, counts=counts.copy(), **fields)
    def write(name, raw):
        event('ARTIFACT_WRITE_INTENT', name=name, **durable.pin(raw))
        durable.write_bytes(output/name, raw)
        item = dict(name=name, **durable.pin(raw)); files.append(item)
        event('ARTIFACT_WRITE_COMPLETED', **item)
        return item
    def save(name, value):
        raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
        return write(name, gzip.compress(raw, mtime=0) if name.endswith('.gz') else raw)
    def budget(stage, index):
        result['last_stage'], result['last_index'] = stage, index
        if time.process_time()-cpu > protocol['resource']['cpu_seconds']-5:
            raise TimeoutError('worker soft CPU budget')
        if time.monotonic()-wall > protocol['resource']['wall_seconds']-5:
            raise TimeoutError('worker wall threshold')
    code = 1
    try:
        counts['storage_analysis_started'] = 1
        event('STORAGE_WORKER_ENTERED', maximum_candidates=1, maximum_native_calls=2)
        claim = json.loads((output/'CLAIM.json').read_bytes())
        if (claim['key'] != protocol['scientific_key']
                or claim['protocol_sha256'] != durable.pin(protocol_raw)['sha256']
                or output != Path(protocol['output'])):
            raise ValueError('same unique parent claim and output')
        threadpoolctl.threadpool_limits(limits=1)
        pools = threadpoolctl.threadpool_info()
        if any(x['num_threads'] != 1 for x in pools):
            raise ValueError('single-thread dependency metadata')
        save('HOST_ENVIRONMENT.json', dict(python=sys.version, numpy=np.__version__, threadpools=pools,
             actual_original_NumPy_head_reproduction_claimed=False))
        data = {name: durable.checked(pin) for name, pin in protocol['shared_inputs'].items()}
        admit_inputs.n1(data, protocol, counts, event)
        admit_inputs.native_qualifications(data, protocol, counts)
        compiled = common.load_problem(np, {n: data[n] for n in protocol['common_input_names']},
                                       json.loads(data['UPSTREAM_PROTOCOL']), counts, budget)
        counts['shared_R3_model_JSON_parses'] = 1
        if str(compiled['halfside']) != protocol['original_outer_box_halfside_exact']:
            raise ValueError('original Fraction box unchanged')
        counts['native_setup_started'] = 1
        event('NATIVE_SETUP_INTENT', existing_ELFs=2, emissions=0)
        native, native_journal = native_stage.start(path.parent, output, protocol)
        result['native_counts'] = native_journal.counts
        counts['native_setup_completed'] = 1
        stored, projection = native_stage.project(path.parent, output, protocol, protocol_raw,
                                                  data, native, counts, write, save, event)
        result['projection'] = projection
        candidate_raw, head_raw = stored_model.build(compiled, data['E6_MODEL'], stored,
                                  data['SHARED_PARAMETERS.f64le'], output, counts, write, save, event)
        result['candidate'] = durable.pin(candidate_raw)
        theta = np.frombuffer(head_raw, dtype='<f8').copy()
        original = exact_shared_final.check(compiled, theta, counts, budget)
        save('STORED_ORIGINAL46686_RESULT.json', original)
        q = [Fraction.from_float(float(x)) for x in theta[:147]]
        box = [abs(x-p) <= compiled['halfside'] for x, p in zip(q, compiled['parent_exact'][:147])]
        counts['stored_original_outer_box_checks'] = 147
        save('STORED_PARAMETER_DOMAIN.json', dict(passed=all(box), failed_coordinates=[i for i,x in enumerate(box) if not x],
             original_center_and_Fraction_radius_preserved=True, fixed_B49_unquantized=True))
        radius = native_stage.radius(path.parent, output, protocol, data, native, candidate_raw,
                                     head_raw, original, counts, write, save, event)
        result.update(original46686=original, original147_box_pass=all(box), native_R4=radius,
                      stored_original_contract_pass=original['passed'] and all(box) and radius['passed'])
        if result['stored_original_contract_pass']:
            records, masks, row_masks = admit_inputs.full_safe(data, protocol, counts, event, budget)
            safety = integer_head.scan(records, masks, row_masks, stored, output, counts, event, budget, save)
            result['full_safe'] = dict(checked=True, **safety)
            result['status'] = 'STORED_EXACT_FULL_SAFE_PASSED' if safety['all_groups_safe'] else 'STORED_EXACT_FULL_SAFE_FAILED'
        else:
            result['full_safe'] = dict(checked=False, reason='original_stored_contract_rejected')
            result['status'] = 'STORED_ORIGINAL_CONTRACT_REJECTED'
        finish_inputs(protocol, path)
        counts['storage_analysis_completed'] = 1
        result.update(scientific_completed=True, all_inputs_sources_kernels_postverified=True,
                      no_original_numpy_head_or_NDU_admission=True)
        event('STORAGE_ANALYSIS_COMPLETED', status=result['status'])
        code = 0
    except BaseException as exc:
        result.update(status='FAILED_CLOSED', error_type=type(exc).__name__, error=str(exc))
        write('EXCEPTION.txt', traceback.format_exc().encode())
    finally:
        result['new_weight_candidates'] = counts.get('native_projection_stage_completed', 0)
        result['new_full_checkpoints_written'] = counts.get('candidate_checkpoint_writes_completed', 0)
        excluded = {'STDOUT.log', 'STDERR.log', 'PARENT_EVENTS.jsonl', 'CLAIM.json',
                    'CHILD_LAUNCH.json', 'WORK_EVENTS.jsonl', 'RESULT_PUBLIC.json'}
        scientific_files = [dict(name=p.name, **durable.pin(p.read_bytes()))
                            for p in sorted(output.iterdir()) if p.is_file() and p.name not in excluded]
        result.update(exit_code=code, cpu_seconds=time.process_time()-cpu,
                      wall_seconds=time.monotonic()-wall, completed_artifacts=files.copy(),
                      retained_scientific_files=scientific_files,
                      partial_files_not_claimed_complete_if_scientific_completed_false=True)
        save('RESULT_PUBLIC.json', result)
        print(json.dumps(result, sort_keys=True), flush=True)
        if code:
            raise SystemExit(code)


def finish_inputs(protocol, path):
    for item in protocol['shared_inputs'].values():
        durable.checked(item)
    for name, item in protocol['source_pins'].items():
        durable.checked(dict(item, path=str(path.parent/'source'/name)))
    for item in protocol['kernels'].values():
        p = item['file']
        durable.checked(dict(p, path=str(path.parent/p['path'])))


if __name__ == '__main__':
    durable.checks_enabled()
    main(Path(sys.argv[1]), Path(sys.argv[2]))
