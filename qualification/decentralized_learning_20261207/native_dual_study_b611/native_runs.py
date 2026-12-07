"""Execute the pinned native research binary; retain refusals and real costs."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for part in iter(lambda: stream.read(1 << 20), b''): h.update(part)
    return h.hexdigest()


def save(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, sort_keys=True, allow_nan=False)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())


def read(path):
    return json.loads(Path(path).read_text())


def execute(binary, binary_pin, source, output, logs, seconds=60):
    assert sha(binary) == binary_pin and not output.exists()
    logs.mkdir(parents=True, exist_ok=False)
    save(logs / 'INTENT.json', dict(binary=str(binary), binary_sha256=binary_pin,
         source=str(source), source_sha256=sha(source), output=str(output), timeout_seconds=seconds))
    started = time.perf_counter_ns(); before = resource.getrusage(resource.RUSAGE_CHILDREN)
    timed_out = False
    with (logs / 'stdout.txt').open('xb') as so, (logs / 'stderr.txt').open('xb') as se:
        child = subprocess.Popen([str(binary), str(source), str(output)], stdout=so, stderr=se, start_new_session=True)
        try:
            code = child.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            timed_out = True; os.killpg(child.pid, signal.SIGKILL); code = child.wait()
    elapsed = time.perf_counter_ns() - started; after = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(returncode=code, timed_out=timed_out, whole_child_observed_wall_ns=elapsed,
                  child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
                  candidate_persisted=(output/'CANDIDATE.json').is_file(),
                  completed_fit_result=(output/'RESULT.json').is_file(),
                  completed_mapping_result=(output/'MAP.json').is_file(),
                  lack_of_artifact_does_not_prove_zero_computation=True,
                  stdout_sha256=sha(logs/'stdout.txt'), stderr_sha256=sha(logs/'stderr.txt'))
    save(logs/'RESULT.json', result)
    return result
