#!/usr/bin/env python3
"""Bounded read-only refresh of already observed pocket4 paths; no model import."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

ROOT = Path('/home/alex/.local/state/heptatrader/neuron-learning')
GUARD = ROOT / 'resident-resource-guard-20261008'
CANDIDATES = ROOT / 'laya-resident-reset-1791349390533/candidates'
READINESS = ROOT / 'source-readiness/61995fcedc2993d7ac33d2ed86c9613068c5a3ecd0d1c377e612639cd5a0958f/status.json'


def instant():
    now = datetime.datetime.now(datetime.timezone.utc)
    return {'utc': now.isoformat(), 'new_york': now.astimezone(ZoneInfo('America/New_York')).isoformat()}


def file_json(path, keys):
    try:
        stat = path.stat()
        if stat.st_size > 1048576:
            return {'path': str(path), 'error': 'bounded read refused >1MiB'}
        raw = path.read_bytes()
        obj = json.loads(raw)
        return {'path': str(path), 'bytes': len(raw), 'mtime_ns': stat.st_mtime_ns,
                'sha256': hashlib.sha256(raw).hexdigest(), 'data': {k: obj.get(k) for k in keys}}
    except (OSError, ValueError) as exc:
        return {'path': str(path), 'error': type(exc).__name__ + ': ' + str(exc)}


def process(pid):
    path = Path('/proc') / str(pid)
    try:
        raw = (path / 'cmdline').read_bytes()[:16384]
        argv = [x.decode('utf-8', 'replace') for x in raw.split(b'\0') if x]
        status = (path / 'status').read_text()
        fields = dict(line.split(':', 1) for line in status.splitlines() if ':' in line)
        return {'pid': int(pid), 'argv': argv,
                'status': {k: fields.get(k, '').strip() for k in ['Name', 'State', 'PPid', 'VmRSS', 'Threads']},
                'cwd': os.readlink(path / 'cwd'), 'cgroup': (path / 'cgroup').read_text().strip()}
    except (OSError, ValueError):
        return None


def main():
    result = {'schema': 'hepta.pocket4.read-only-status-refresh.v1', 'started': instant(),
              'scope': 'known service units, known readiness/admission files, process table and one known candidate directory',
              'model_calls': 0, 'training_calls': 0, 'checkpoint_bytes_read': 0, 'base_hash_recomputed': False,
              'service_mutations': 0, 'orders_sent_by_this_refresh': 0}
    units = ['heptatrader-laya-trainer.service', 'heptatrader-laya-evaluator.service',
             'heptatrader-learning-source-health.service']
    result['services'] = {}
    for unit in units:
        try:
            done = subprocess.run(['systemctl', '--user', 'show', unit, '--no-pager',
                '--property=Id,LoadState,ActiveState,SubState,MainPID,ControlGroup,ActiveEnterTimestamp,ExecMainStartTimestamp'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=8, check=False)
            result['services'][unit] = {'returncode': done.returncode,
                'properties': dict(line.split('=', 1) for line in done.stdout.splitlines() if '=' in line),
                'stderr': done.stderr[:2048]}
        except subprocess.TimeoutExpired:
            result['services'][unit] = {'error': 'read-only systemctl show timed out'}
    matched = []
    entries = list(Path('/proc').iterdir())
    assert len(entries) < 16384
    for path in entries:
        if not path.name.isdecimal():
            continue
        try:
            if path.stat().st_uid != os.getuid():
                continue
            raw = (path / 'cmdline').read_bytes()[:16384]
            argv = [x.decode('utf-8', 'replace') for x in raw.split(b'\0') if x]
            modules = [argv[i+1] for i, item in enumerate(argv[:-1]) if item == '-m']
            relevant = any(m.startswith('historical_training.') or m == 'laya_cell.source_readiness' for m in modules)
            relevant = relevant or any(Path(x).name in ['resident_closed_action_training.py', 'resident_training.py',
                       'resident_evaluator.py', 'resident_worker.py'] for x in argv[1:3])
            if relevant:
                value = process(path.name)
                if value:
                    matched.append(value)
        except OSError:
            pass
    result['matched_research_processes'] = sorted(matched, key=lambda x: x['pid'])
    result['process_matching_scope'] = 'historical_training.* modules, source_readiness, and named resident Python entry files; one instantaneous same-UID /proc snapshot'
    result['readiness'] = file_json(READINESS, ['at_ms', 'assessment_kind', 'counts', 'reasons',
        'latest_source_quote_ms', 'source_asof_ms', 'status', 'ready', 'orders_sent'])
    result['admission'] = {role: file_json(GUARD / (role + '-admission.json'), ['schema', 'at_ms',
        'resource_role', 'role', 'admit_new_worker', 'reasons', 'full_memory_psi', 'memory_bytes',
        'minimum_available_bytes', 'resource_profile', 'existing_workers_interrupted',
        'historical_dataset_validation', 'automatic_trading']) for role in ['trainer', 'evaluator']}
    result['fresh_memory'] = {'meminfo': [line for line in Path('/proc/meminfo').read_text().splitlines()
        if line.startswith(('MemTotal:', 'MemAvailable:', 'SwapTotal:', 'SwapFree:'))],
        'memory_pressure': Path('/proc/pressure/memory').read_text()}
    children = [p for p in CANDIDATES.iterdir() if p.is_dir()]
    assert len(children) <= 4096
    latest = sorted(children, key=lambda p: p.stat().st_mtime_ns, reverse=True)[:3]
    result['candidates'] = {'path': str(CANDIDATES), 'count': len(children), 'latest': []}
    for path in latest:
        entry = {'name': path.name, 'mtime_ns': path.stat().st_mtime_ns, 'children': []}
        for p in sorted(path.iterdir()):
            if len(entry['children']) >= 32:
                break
            s = p.stat()
            entry['children'].append({'name': p.name, 'directory': p.is_dir(), 'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns})
        artifact = path / 'artifact'
        if artifact.is_dir():
            entry['artifact_files'] = [{'name': p.name, 'bytes': p.stat().st_size, 'mtime_ns': p.stat().st_mtime_ns}
                for p in sorted(artifact.iterdir())[:32] if p.is_file()]
        result['candidates']['latest'].append(entry)
    result['finished'] = instant()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
