"""Observe one frozen control owner; never retry."""
from pathlib import Path
import hashlib, json, os, resource, signal, subprocess, time

base = Path(__file__).resolve().parent
request = json.loads((base / 'REQUEST_V1.json').read_text())
admission = json.loads((base / 'ROOT_ADMISSION_V1.json').read_text())
assert admission['all_passed'] and admission['admitted_once']
assert request['source_freeze']['sha256'] == admission['source_freeze_sha256']
output = Path(request['command'][-2])
assert not output.exists()
prefix = str(output) + '_launcher'
assert not Path(prefix + '.json').exists()
started = time.monotonic()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
child, terminal, forced, error, code = None, False, False, None, None
with open(prefix + '.stdout', 'xb') as stdout, open(prefix + '.stderr', 'xb') as stderr:
    try:
        child = subprocess.Popen(request['command'], stdin=subprocess.DEVNULL,
                                 stdout=stdout, stderr=stderr, start_new_session=True)
        code = child.wait(timeout=25)
        terminal = True
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc)}
        if child is not None:
            forced = True
            try: os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            try: code = child.wait(timeout=5); terminal = True
            except BaseException: pass
after = resource.getrusage(resource.RUSAGE_CHILDREN)
logs = {}
for kind in ('stdout', 'stderr'):
    b = Path(prefix + '.' + kind).read_bytes()
    logs[kind] = {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}
receipt = {'schema': 'pft.bridge.controls.root-outer-terminal.v1',
    'owner_pid': None if child is None else child.pid, 'owner_terminal_observed': terminal,
    'owner_exit_code': code, 'forced_owner_termination': forced, 'error': error,
    'observed_waited_descendant_cpu_seconds': after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
    'observed_waited_max_rss_kib': after.ru_maxrss,
    'outer_prefix_wall_seconds': time.monotonic()-started, 'logs': logs,
    'cost_scope': 'Observed waited descendants only; unknown escaped descendants are not established. Final receipt and launcher exit excluded.',
    'output': str(output), 'automatic_retry': False}
with open(prefix + '.json', 'x') as f: json.dump(receipt, f, indent=2); f.write('\n')
print(json.dumps(receipt))
raise SystemExit(0 if terminal and code == 0 and not forced and error is None else 1)
