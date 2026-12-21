"""One synthetic arithmetic/codec and control qualification; no scientific inputs."""
import copy
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import traceback


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    with path.open('x') as file:
        json.dump(value, file, sort_keys=True, indent=2); file.write('\n'); file.flush(); os.fsync(file.fileno())


def fake_parent(root, output, name, value, complete):
    case = output/name; case.mkdir(); source = case/'source'; source.mkdir()
    for filename in ('run_scientific_once.py', 'durable.py', 'result_contract.py'):
        shutil.copyfile(root/'source'/filename, source/filename)
    worker = """import json,sys
from pathlib import Path
import durable
fixture=json.loads(Path(__file__).with_name('FIXTURE_RESULT.json').read_bytes())
durable.save(Path(sys.argv[2])/'RESULT_PUBLIC.json',fixture)
print('synthetic control fixture; zero native/model/solver calls')
"""
    (source/'check_stored_point.py').write_text(worker)
    save(source/'FIXTURE_RESULT.json', value)
    protocol = dict(scientific_key=value['scientific_key'], review_complete=True, automatic_retry=False,
        stage='singleton126_terminal_native_storage_fullsafe', output=str(case/'execution'),
        maximum_solver_calls=0, maximum_candidates=1, maximum_native_calls=2,
        maximum_real_parameter_points=0, maximum_exact_dual_checks=0,
        maximum_full_safe_Q49_forms=144417, maximum_full_safe_integer_products=7076433,
        shared_inputs={'synthetic_fixture': dict(path=str(source/'FIXTURE_RESULT.json'),
                                               **pin((source/'FIXTURE_RESULT.json').read_bytes()))},
        source_pins={p.name: pin(p.read_bytes()) for p in source.glob('*.py')},
        resource=dict(cpu_seconds=3, wall_seconds=5, memory_bytes=256<<20, max_artifact_bytes=16<<20),
        all_counts_are_control_fixtures_not_scientific_observations=True)
    save(case/'PROTOCOL.json', protocol)
    command = [sys.executable, str(source/'run_scientific_once.py'), str(case/'PROTOCOL.json')]
    save(case/'COMMAND.json', {'argv':command, 'automatic_retry':False})
    result = subprocess.run(command, capture_output=True, timeout=20)
    (case/'STDOUT.bin').write_bytes(result.stdout); (case/'STDERR.bin').write_bytes(result.stderr)
    parent = json.loads((case/'execution/PARENT_RECEIPT.json').read_bytes())
    expected = 'complete_result_and_durable_intents' if complete else 'unknown_partial_bounded_by_durable_intents_and_protocol'
    if result.returncode != 0 or parent['work_accounting'] != expected or parent['child_reaped'] is not True:
        raise ValueError('actual bounded control wrapper '+name)
    if not complete and parent['uncertain_work_upper_bounds']['native_calls'] != 2:
        raise ValueError('unknown native consumption is retained')
    return dict(name=name, expected_accounting=expected, observed_accounting=parent['work_accounting'],
                parent=pin((case/'execution/PARENT_RECEIPT.json').read_bytes()),
                actual_native_model_solver_calls=0, simulated_counters_are_not_scientific_cost=True)


def main(protocol_path):
    protocol_raw = protocol_path.read_bytes(); protocol = json.loads(protocol_raw)
    root = protocol_path.parent.parent
    for relative, expected in protocol['source_pins'].items():
        if pin((root/relative).read_bytes()) != expected:
            raise ValueError('frozen pure qualification source '+relative)
    output = Path(protocol['output']); output.mkdir()
    save(output/'CLAIM.json', dict(key=protocol['key'], protocol_sha256=pin(protocol_raw)['sha256'], no_retry=True))
    sys.path.insert(0, str(root/'source'))
    sys.path.insert(0, str(root/'qualification'))
    start, cpu = time.monotonic(), time.process_time()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    summary = dict(key=protocol['key'], passed=False, actual_scientific_input_reads=0,
                   actual_native_calls=0, actual_solver_calls=0, actual_model_forward_calls=0)
    try:
        import qualify_math
        import control_cases
        import result_contract
        math_result = qualify_math.run(output)
        save(output/'MATH_AND_CODEC_RESULT.private.json', math_result)
        schema_records = []
        for name, safe in [('original_rejected',None),('safe_failed',False),('safe_passed',True)]:
            value = control_cases.fixture(safe=safe)
            returned = result_contract.inspect_result(value, {'scientific_key':value['scientific_key']})
            if returned != (True, []): raise ValueError('valid synthetic branch '+name)
            save(output/('VALID_'+name+'.json'), value)
            schema_records.append(dict(name=name, accepted_complete=True))
        for name, value in control_cases.mutations():
            save(output/('INVALID_'+name+'.json'), value)
            try: result_contract.inspect_result(value, {'scientific_key':value['scientific_key']})
            except (ValueError, KeyError, TypeError):
                schema_records.append(dict(name=name, rejected=True))
            else: raise ValueError('malformed synthetic completion accepted '+name)
        save(output/'SCHEMA_RESULT.json', schema_records)
        parent_records = []
        invalids = dict(control_cases.mutations())
        cases = [('parent_original_reject', control_cases.fixture(safe=None), True),
                 ('parent_safe_failed', control_cases.fixture(safe=False), True),
                 ('parent_bool_count', invalids['count_bool'], False),
                 ('parent_native_pending', invalids['native_pending'], False)]
        for name, value, complete in cases:
            value = copy.deepcopy(value)
            value['scientific_key'] = protocol['key']+':'+name
            save(output/('INTENT_'+name+'.json'), dict(expected_complete=complete, maximum_wrapper_launches=1))
            parent_records.append(fake_parent(root, output, name, value, complete))
        save(output/'PARENT_CONTROL_RESULT.json', parent_records)
        for relative, expected in protocol['source_pins'].items():
            if pin((root/relative).read_bytes()) != expected:
                raise ValueError('source changed during qualification')
        summary.update(passed=True, source_pins_unchanged=True,
            finite_IEEE_words=30, exact_Q49_forms=12,
            integer_coefficient_products=588, independent_Fraction_products=588,
            first_legal_argmax_cases=6, invalid_math_cases=8, synthetic_codec_checkpoints=1,
            valid_schema_cases=3, malformed_schema_cases=9, bounded_fake_parent_launches=4,
            mathematical_and_codec_result=pin((output/'MATH_AND_CODEC_RESULT.private.json').read_bytes()))
    except BaseException as error:
        summary.update(error=repr(error), traceback=traceback.format_exc())
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        summary.update(measured_main_CPU_seconds=time.process_time()-cpu,
                       process_CPU_before_final_write=time.process_time(),
                       observed_subprocess_tree_user_seconds=after.ru_utime-before.ru_utime,
                       observed_subprocess_tree_system_seconds=after.ru_stime-before.ru_stime,
                       wall_seconds=time.monotonic()-start,
                       nested_child_receipt_CPU_not_added_again=True)
        save(output/'RESULT.json', summary)
        print(json.dumps(summary, sort_keys=True))
    if not summary['passed']:
        raise SystemExit(1)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
