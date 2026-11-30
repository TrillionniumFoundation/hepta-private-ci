"""Run the four reviewed controls once and retain actual owner return records."""
import json
from pathlib import Path
import resource
import sys
import time
import unittest
import gpu_supervisor as owner

original, observations = owner.observe, []


def recorded(*args, **kwargs):
    entry = dict(call_index=len(observations), result=None, error=None)
    observations.append(entry)
    try:
        entry['result'] = original(*args, **kwargs)
        return entry['result']
    except BaseException as exc:
        entry['error'] = dict(type=type(exc).__name__, message=str(exc))
        raise


if __name__ == '__main__':
    cpu, wall = time.process_time(), time.monotonic()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    owner.observe = recorded
    try:
        result = unittest.TextTestRunner(verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromName('test_owner_barrier'))
    finally:
        owner.observe = original
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = dict(schema='hepta-scalenet-owner-linux-controls-v1',
        success=result.wasSuccessful(), tests=result.testsRun, observations=observations,
        self_cpu_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
        actual_waited_child_user_cpu_seconds=after.ru_utime-before.ru_utime,
        actual_waited_child_system_cpu_seconds=after.ru_stime-before.ru_stime,
        original_private_models=0, gpu_jobs=0, provider_calls=0,
        scope='Manufactured admission and real short Linux process controls only')
    raw = json.dumps(report, sort_keys=True, separators=(',', ':'), allow_nan=False)
    Path('LINUX_CONTROL_RESULTS.json').write_text(raw + '\n')
    print('HEPTA_OWNER_CONTROLS ' + raw, flush=True)
    raise SystemExit(0 if result.wasSuccessful() else 1)
