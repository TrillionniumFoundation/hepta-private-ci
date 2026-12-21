"""Synthetic prelaunch-space checks only; never starts a child or reads a model."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import hashlib, importlib.util, json, os, sys, time
sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

def pin(p):
    b = p.read_bytes()
    return dict(path=str(p), bytes=len(b), sha256=hashlib.sha256(b).hexdigest())

def save(p, value):
    with p.open('x') as f:
        json.dump(value, f, indent=2, sort_keys=True); f.write('\n'); f.flush(); os.fsync(f.fileno())

def main():
    cpu, wall = time.process_time(), time.monotonic()
    protocol_path = HERE/'PROTOCOL_FROZEN.json'; raw = protocol_path.read_bytes(); p = json.loads(raw)
    out = HERE/'execution_v1'; out.mkdir()
    save(out/'CLAIM.json', dict(key=p['key'], protocol_sha256=hashlib.sha256(raw).hexdigest()))
    for item in p['source_pins']:
        got = pin(Path(item['path']))
        assert got == item
    sys.path.insert(0, str(ROOT/'source'))
    spec = importlib.util.spec_from_file_location('n2_space_review_runner', ROOT/'source/run_scientific_once.py')
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    minimum = p['minimum_free_bytes']; results = []
    for name, blocks, size, passed in p['availability_cases']:
        with patch.object(m.os, 'statvfs', return_value=SimpleNamespace(f_bavail=blocks, f_frsize=size)):
            try:
                value = m.prelaunch_space(out, minimum)
                assert passed and value == dict(directory=str(out), available_bytes=blocks*size, minimum_bytes=minimum)
                results.append(dict(name=name, passed=True, accepted=True, observed=value))
            except OSError:
                assert not passed
                results.append(dict(name=name, passed=True, accepted=False))
    for bad in p['invalid_minimums']:
        with patch.object(m.os, 'statvfs', side_effect=AssertionError('invalid minimum must reject first')):
            try: m.prelaunch_space(out, bad)
            except ValueError: results.append(dict(name='invalid_minimum', value=bad, passed=True))
            else: raise AssertionError('invalid minimum accepted')
    with patch.object(m.os, 'statvfs', side_effect=OSError('synthetic unavailable filesystem')):
        try: m.prelaunch_space(out, minimum)
        except OSError: results.append(dict(name='statvfs_error_propagates', passed=True))
        else: raise AssertionError('failed statvfs accepted')
    fake_out = out/'UNCREATED_SCIENTIFIC_OUTPUT'
    fake = dict(review_complete=True, automatic_retry=False,
        stage='singleton126_terminal_native_storage_fullsafe', maximum_solver_calls=0, maximum_candidates=1,
        source_pins={q.name:{k:v for k,v in pin(q).items() if k!='path'} for q in sorted((ROOT/'source').glob('*.py'))},
        shared_inputs={}, dependency_pins={}, output=str(fake_out), prelaunch_minimum_free_bytes=minimum)
    fake_path = out/'FAKE_PROTOCOL.json'; save(fake_path, fake)
    with patch.object(m.os, 'statvfs', return_value=SimpleNamespace(f_bavail=minimum-1, f_frsize=1)), \
         patch.object(m.subprocess, 'Popen', side_effect=AssertionError('no child permitted')) as spawned:
        try: m.main(fake_path)
        except OSError as exc: message = str(exc)
        else: raise AssertionError('low-space entry admitted')
        assert spawned.call_count == 0 and not fake_out.exists() and not (fake_out/'CLAIM.json').exists()
    results.append(dict(name='real_entry_low_space_before_output_claim_or_child', passed=True, exception=message,
                        output_exists=False, claim_exists=False, child_launches=0))
    result = dict(status='PASS', key=p['key'], cases=results, case_count=len(results),
        source_pins=p['source_pins'], synthetic_metadata_protocols=1,
        actual_scientific_inputs_read=0, actual_parameter_operations=0, native_calls=0, head_calls=0,
        Actor_calls=0, DP_calls=0, solver_calls=0, child_processes=0,
        cpu_seconds_before_final_write=time.process_time()-cpu, wall_seconds_before_final_write=time.monotonic()-wall)
    save(out/'RESULT.json', result)
    print(json.dumps(dict(result=pin(out/'RESULT.json'), status=result['status'], cases=len(results),
                         cpu_seconds=result['cpu_seconds_before_final_write'])))

if __name__ == '__main__': main()
