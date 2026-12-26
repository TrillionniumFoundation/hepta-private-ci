import os
for variable in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'BLIS_NUM_THREADS'):
    os.environ[variable] = '1'
import time
START_CPU, START_WALL = 0.0, time.monotonic()
import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import json
from pathlib import Path
import resource
import signal
import sys
import traceback

import numpy as np
from core import NAMES, OFFSETS, SHAPES, continuation, finite_difference_check, initial_parameters, objective, unpack
from prepare import pin, prepare


def save(path, value):
    payload = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        stream.write(payload)
    return pin(payload)


def interrupted(signum, frame):
    raise TimeoutError('frozen full-bp preparation and fit boundary')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='run1')
    options = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = (root / options.output).resolve()
    assert output.is_relative_to(root) and output != root
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU, (238, 240))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024 ** 2, 8 * 1024 ** 2))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(600)
    result = dict(schema='hepta.wsp.full-bp-fit-result.v1', completed=False, completed_updates=0,
                  training_encoder_backward_calls=0, trace=[], production_adoption=False,
                  new_worlds=0, new_PMF_evaluations=0, fresh2_accessed=False, evaluation_performed=False)
    parameters = baseline = model = None
    try:
        frozen_raw = (root / 'SOURCE_FREEZE.json').read_bytes()
        frozen = json.loads(frozen_raw)
        for filename, expected in frozen['source_pins'].items():
            assert pin((root / filename).read_bytes()) == expected, filename
        manifest_raw = (root / 'INPUTS.private.json').read_bytes()
        assert pin(manifest_raw) == frozen['input_manifest']
        protocol = json.loads((root / 'PROTOCOL.json').read_bytes())
        assert np.__version__ == protocol['numpy_version']
        result.update(source_freeze=pin(frozen_raw), protocol=pin((root / 'PROTOCOL.json').read_bytes()),
                      numpy_version=np.__version__, python_version=sys.version)
        save(output / 'START.private.json', dict(argv=sys.argv, source_freeze=result['source_freeze'],
             started_at_UTC=datetime.now(timezone.utc).isoformat(), protocol=protocol))
        result['gradient_check'] = finite_difference_check()
        model, fixture, result['preparation'] = prepare(json.loads(manifest_raw), output)
        baseline = initial_parameters(model)
        parameters = baseline.copy()
        predictions, _hidden = continuation(parameters, fixture['encoder_inputs'], fixture['risk_features'])
        forward_error = float(np.max(np.abs(predictions - fixture['parent_q'])))
        original_hinges = np.maximum(fixture['rhs'], 0.0)
        original_loss = float(original_hinges @ (fixture['weights'] * original_hinges))
        initial_loss = objective(parameters, fixture)
        assert forward_error <= protocol['initial_forward_tolerance']
        assert abs(initial_loss - original_loss) <= protocol['initial_objective_tolerance']
        head_delta = (1e-4 * np.cos(np.arange(159) * 0.29)).reshape(3, 53)
        embedded = baseline.copy()
        _encoder, _bias, embedded_head, embedded_bias, embedded_extra = unpack(embedded)
        embedded_head += head_delta[:, :48]
        embedded_bias += head_delta[:, 48]
        embedded_extra += head_delta[:, 49:]
        embedded_output, _hidden = continuation(embedded, fixture['encoder_inputs'], fixture['risk_features'])
        containment_error = float(np.max(np.abs(embedded_output - fixture['parent_q'] - fixture['cached_features'] @ head_delta.T)))
        assert containment_error <= 1e-12
        result['preflight'] = dict(initial_loss=initial_loss, original_zero159_loss=original_loss,
            initial_forward_max_absolute_error=forward_error, direct159_containment_max_absolute_error=containment_error,
            editable_parameters=4287, original_affine_parameters=159, source_shapes=[list(shape) for shape in SHAPES])
        save(output / 'PREPARATION.json', dict(preparation=result['preparation'], gradient_check=result['gradient_check'], preflight=result['preflight']))
        radius_exact = Fraction(protocol['radius'])
        safe_radius = float(radius_exact) * (1 - 2.0 ** -40)
        save(output / 'FIT_INTENT.json', dict(source_freeze=result['source_freeze'], training_inputs=result['preparation']['training_inputs'],
             initialization=pin(baseline.astype('<f8').tobytes()), steps=4096, editable_parameters=4287,
             started_at_UTC=datetime.now(timezone.utc).isoformat(), prep_CPU_seconds=time.process_time() - START_CPU))
        first_moment, second_moment = np.zeros_like(parameters), np.zeros_like(parameters)
        fit_started = time.process_time()
        maximum_norm, projection_steps = 0.0, 0
        for step in range(1, 4097):
            if time.process_time() - START_CPU > 230:
                raise TimeoutError('ten-second CPU reserve for failure evidence')
            _loss, gradient = objective(parameters, fixture, True)
            result['training_encoder_backward_calls'] += 1
            first_moment = 0.9 * first_moment + 0.1 * gradient
            second_moment = 0.999 * second_moment + 0.001 * gradient * gradient
            proposed = parameters - 0.01 * (first_moment / (1 - 0.9 ** step)) / (np.sqrt(second_moment / (1 - 0.999 ** step)) + 1e-8)
            displacement = proposed - baseline
            displacement_norm = float(np.linalg.norm(displacement))
            if displacement_norm > safe_radius:
                proposed = baseline + displacement * (safe_radius / displacement_norm)
                projection_steps += 1
            actual_norm = float(np.linalg.norm(proposed - baseline))
            assert np.isfinite(proposed).all() and actual_norm < float(radius_exact)
            parameters = proposed
            maximum_norm = max(maximum_norm, actual_norm)
            result['completed_updates'] = step
            if step in (1, 16, 64, 256, 1024, 4096):
                record = dict(step=step, objective=objective(parameters, fixture), delta_norm=actual_norm,
                              CPU_seconds=time.process_time() - START_CPU)
                result['trace'].append(record)
                save(output / ('STEP_' + str(step) + '.json'), record)
                print(json.dumps(record, sort_keys=True), flush=True)
        result.update(fit_CPU_seconds=time.process_time() - fit_started, projection_steps=projection_steps,
                      maximum_observed_joint_norm=maximum_norm, safe_radius=safe_radius,
                      final_objective=result['trace'][-1]['objective'], fit_reporting_forward_calls=6)
        exact_displacements = [Fraction(float(value)) - Fraction(float(original))
                               for value, original in zip(parameters, baseline, strict=True)]
        exact_norm_squared = sum((value * value for value in exact_displacements), Fraction())
        assert exact_norm_squared <= radius_exact * radius_exact
        result['exact_checkpoint_radius'] = dict(passed=True, norm_squared=str(exact_norm_squared), radius_squared=str(radius_exact * radius_exact))
        result['block_changes'] = {name: dict(changed_words=int(np.count_nonzero(parameters[start:stop] != baseline[start:stop])),
             delta_norm=float(np.linalg.norm(parameters[start:stop] - baseline[start:stop])))
             for name, start, stop in zip(NAMES, OFFSETS[:-1], OFFSETS[1:], strict=True)}
        assert all(detail['changed_words'] > 0 for detail in result['block_changes'].values())
        encoder, encoder_bias, head, head_bias, risk_weights = unpack(parameters)
        checkpoint = json.loads(json.dumps(model))
        checkpoint['network']['w1'], checkpoint['network']['b1'] = encoder.tolist(), encoder_bias.tolist()
        checkpoint['network']['w2'][:3], checkpoint['network']['b2'][:3] = head.tolist(), head_bias.tolist()
        assert checkpoint['network']['w2'][3] == model['network']['w2'][3] and checkpoint['network']['b2'][3] == model['network']['b2'][3]
        assert {key: value for key, value in checkpoint.items() if key != 'network'} == {key: value for key, value in model.items() if key != 'network'}
        artifacts = {'PARAMETERS.f64le': parameters.astype('<f8').tobytes(), 'DELTA.f64le': (parameters - baseline).astype('<f8').tobytes(),
                     'RISK_COEFFICIENTS.f64le': risk_weights.astype('<f8').tobytes(),
                     'CHECKPOINT.private.json.gz': gzip.compress((json.dumps(checkpoint, sort_keys=True, separators=(',', ':')) + '\n').encode(), mtime=0)}
        artifact_pins = {}
        for filename, payload in artifacts.items():
            with (output / filename).open('xb') as stream:
                stream.write(payload)
            artifact_pins[filename] = pin(payload)
        frozen_parameters = dict(schema='hepta.wsp.full-bp-parameters-frozen.v1', frozen_at_UTC=datetime.now(timezone.utc).isoformat(),
            completed_updates=4096, encoder_backward_calls=4096, source_freeze=result['source_freeze'], artifacts=artifact_pins,
            exact_checkpoint_radius=result['exact_checkpoint_radius'], fixed_nonnetwork_fields=True,
            analytic_terminal_decoder_required=True, secondary_comparison_only=True, fresh2_accessed=False,
            new_world_evaluation_performed=False, production_adoption=False)
        result['parameters_frozen'] = save(output / 'PARAMETERS_FROZEN.json', frozen_parameters)
        result.update(completed=True, artifacts=artifact_pins, exposure_status=protocol['exposure_status'])
    except BaseException as error:
        result.update(error=dict(type=type(error).__name__, message=str(error)), traceback=traceback.format_exc())
        if parameters is not None:
            partial = parameters.astype('<f8').tobytes()
            (output / 'FAILED_PARAMETERS.f64le').write_bytes(partial)
            result['failed_parameters'] = pin(partial)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        result.update(CPU_seconds=time.process_time() - START_CPU, wall_seconds=time.monotonic() - START_WALL,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      command_exit=0 if result['completed'] else 1)
        result_pin = save(output / 'RESULT.private.json', result)
        with (root / 'ATTEMPTS.private.jsonl').open('a') as ledger:
            ledger.write(json.dumps(dict(output=output.name, exit=result['command_exit'], CPU_seconds=result['CPU_seconds'],
                completed_updates=result['completed_updates'], result=result_pin, error=result.get('error')), sort_keys=True) + '\n')
    print(json.dumps({name: result[name] for name in ('completed', 'command_exit', 'completed_updates', 'training_encoder_backward_calls', 'CPU_seconds')}, sort_keys=True), flush=True)
    return result['command_exit']


if __name__ == '__main__':
    sys.exit(main())
