"""Single persistent claim, one bounded child, no replay after failure or uncertainty."""
from pathlib import Path
import json, os, resource, shutil, signal, subprocess, sys, time, zipfile
from bound_io import need, load_protocol, load_json, read_pin, save, check_output


def rss_bytes(pid):
    try:
        raw = Path(f'/proc/{pid}/status').read_bytes()
    except FileNotFoundError:
        return 0
    need(len(raw) <= 65536, 'bounded process status')
    for line in raw.splitlines():
        if line.startswith(b'VmRSS:'):
            return int(line.split()[1])*1024
    return 0


def main():
    start, cpu = time.monotonic(), time.process_time()
    need(len(sys.argv) == 3, 'protocol and exact SHA')
    p, _ = load_protocol(sys.argv[1], sys.argv[2])
    root, output = Path(p['persistent_claim_root']), Path(p['output_root'])
    intent, receipt = root/'OWNER_LAUNCH_INTENT.json', root/'OWNER_RESULT.json'
    need(root.is_dir() and not intent.exists() and not receipt.exists() and not output.exists(),
         'no prior launch/run: same key is never replayed')
    need(shutil.disk_usage(output.parent).free >= p['resources']['minimum_free_bytes'], 'frozen output storage admission')
    saved = json.loads((root/'PRELAUNCH_SAVED.json').read_text())
    need(saved['protocol_sha256'] == sys.argv[2] and saved['library_file_id']
         and type(saved['library_version']) is int and saved['library_version'] >= 0,
         'final protocol has actual prelaunch Library checkpoint')
    archive = saved['archive']
    read_pin(archive, cap=128*1024**2)
    need(os.getxattr(archive['path'], 'user.library-file-id').decode() == saved['library_file_id']
         and int(os.getxattr(archive['path'], 'user.library-file-version')) == saved['library_version'],
         'actual immutable Library archive identity and version')
    with zipfile.ZipFile(archive['path']) as z:
        from bound_io import sha
        need(sha(z.read('event/preparation/PROTOCOL_FROZEN.json')) == sys.argv[2],
             'Library archive actually contains this final frozen protocol')
    source = load_json(p['source_manifest_pin'])['files']
    worker = source['execute_once.py']
    read_pin(worker)
    need(str(Path(__file__).resolve()) == source['owner_once.py']['path'], 'actual owner origin')
    os.umask(0o077)
    save(intent, {'event_key': p['event_key'], 'protocol_sha256': sys.argv[2],
                  'unix_ns': time.time_ns(), 'owner_pid': os.getpid(), 'child_launch_count': 1,
                  'automatic_retry': False, 'prelaunch_archive_sha256': archive['sha256']})
    environment = dict(os.environ, **p['resources']['thread_env'], PYTHONDONTWRITEBYTECODE='1')
    log = root/'CHILD_STDOUT_STDERR.txt'
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    termination, peak_rss = None, 0
    with log.open('xb') as stream:
        child = subprocess.Popen([p['python_entry'], '-B', worker['path'], sys.argv[1], sys.argv[2], str(os.getpid())],
            cwd=root, env=environment, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
        while child.poll() is None:
            elapsed = time.monotonic()-start
            peak_rss = max(peak_rss, rss_bytes(child.pid))
            if elapsed > p['resources']['wall_seconds']:
                termination = 'wall_limit'
            elif peak_rss > p['resources']['periodic_RSS_bytes']:
                termination = 'periodic_RSS_limit'
            elif log.stat().st_size > p['resources']['log_bytes']:
                termination = 'log_size_limit'
            else:
                try:
                    check_output(output, p['resources']['output_bytes'])
                except BaseException as error:
                    termination = 'output_identity_or_size_limit:'+type(error).__name__
            if termination:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                break
            time.sleep(0.05)
        code = child.wait(timeout=5)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    elapsed = time.monotonic()-start
    complete = output/'COMPLETE.json'
    operational = code == 0 and termination is None and elapsed <= p['resources']['wall_seconds'] and complete.is_file()
    result_pin, acceptance = None, False
    if operational:
        terminal = json.loads(complete.read_text())
        need(terminal['status'] == 'COMPLETE', 'complete worker terminal')
        result_pin = terminal['result']
        r = json.loads(read_pin(result_pin))
        acceptance = r['accepted'] is True
        need(terminal['scientific_acceptance'] is acceptance and r['event_key'] == p['event_key']
             and r['protocol_sha256'] == sys.argv[2], 'worker/owner terminal identity')
        check_output(output, p['resources']['output_bytes'])
    row = {'event_key': p['event_key'], 'protocol_sha256': sys.argv[2],
           'status': 'COMPLETE' if operational else 'FAILED_OR_INCOMPLETE_NO_RETRY',
           'scientific_acceptance': acceptance if operational else False,
           'exit_code': code, 'termination_reason': termination, 'child_launch_count': 1,
           'result': result_pin, 'automatic_retry': False, 'periodic_peak_RSS_bytes': peak_rss,
           'complete_child_user_system_CPU_seconds': (after.ru_utime+after.ru_stime)-(before.ru_utime+before.ru_stime),
           'owner_CPU_seconds_before_receipt': time.process_time()-cpu,
           'launch_to_reaped_exit_wall_seconds_before_receipt': elapsed,
           'cost_scope': 'All reaped child CPU; owner interval before final receipt. Outer launcher records process-exit cost separately.'}
    save(receipt, row)
    # A small terminal mirror persists even if the independent home output is lost.
    if result_pin:
        raw = read_pin(result_pin)
        mirror = root/'WORKER_RESULT_MIRROR.json'
        with mirror.open('xb') as f:
            f.write(raw); f.flush(); os.fsync(f.fileno())
        need(mirror.read_bytes() == raw, 'persistent terminal mirror readback')
    print(json.dumps(row, sort_keys=True), flush=True)
    return 0 if operational else 1


if __name__ == '__main__':
    raise SystemExit(main())
