"""Trusted-LAN wrapper for the unchanged peer owner; no connection or fit retries."""

import time
PROCESS_ENTRY = time.perf_counter()
import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import resource
import signal
import socket
import stat
import sys
import traceback

from blas1_baseline import ORIGINAL_SOURCES, REFERENCE_COMMIT, REFERENCE_PROTOCOL, REFERENCE_RUN_ID
from blas1_baseline import canonical, identity, require_identity, save_json

ROOT = Path(__file__).resolve().parent
TCP_SOURCES = ORIGINAL_SOURCES | {'blas1_baseline.py', 'tcp_peer.py', 'qualify_tcp.py'}


def verify_tcp_freeze(protocol_sha256):
    path = ROOT / 'TCP_PROTOCOL.json'
    if identity(path)['sha256'] != protocol_sha256:
        raise ValueError('TCP protocol identity mismatch')
    protocol = json.loads(path.read_text())
    if (protocol['reference']['source_commit'] != REFERENCE_COMMIT
            or protocol['reference']['run_id'] != REFERENCE_RUN_ID
            or identity(ROOT / 'PROTOCOL.json')['sha256'] != REFERENCE_PROTOCOL
            or set(protocol['source_sha256']) != TCP_SOURCES):
        raise ValueError('original/new source binding mismatch')
    original = json.loads((ROOT / 'PROTOCOL.json').read_text())
    for name in ORIGINAL_SOURCES:
        if protocol['source_sha256'][name] != original['source_sha256'][name]:
            raise ValueError('original source identity redefined')
    for name, digest in protocol['source_sha256'].items():
        if identity(ROOT / name)['sha256'] != digest:
            raise ValueError('frozen source changed: ' + name)
    for name, expected in protocol['preserved_artifacts'].items():
        require_identity(ROOT / name, expected)
    require_identity(ROOT / 'TCP_RUNBOOK.md', protocol['runbook'])
    return protocol


def tcp_run_id(protocol_sha256, protocol):
    return hashlib.sha256(canonical({
        'schema': 'pft-two-host-tcp-run-v1', 'tcp_protocol_sha256': protocol_sha256,
        'original_run_id': REFERENCE_RUN_ID,
        'frozen_staged_files': protocol['reference']['staged_files'],
    })).hexdigest()


def require_commit(value):
    if len(value) != 40 or any(c not in '0123456789abcdef' for c in value):
        raise ValueError('externally verified runtime commit must be 40 lowercase hex characters')


def private_ipv4(value):
    address = ipaddress.IPv4Address(value)
    if not any(address in ipaddress.IPv4Network(network)
               for network in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')):
        raise ValueError('an explicitly observed RFC1918 IPv4 address is required')
    return str(address)


def cgroup_resources(expected_cpu_percent=100):
    if expected_cpu_percent not in (100, 200):
        raise ValueError('only the frozen owner or qualifier resource profile is admitted')
    memberships = Path('/proc/self/cgroup').read_text().splitlines()
    unified = [line[3:] for line in memberships if line.startswith('0::')]
    if len(unified) != 1 or not unified[0].startswith('/'):
        raise ValueError('one current cgroup-v2 membership is required')
    directory = Path('/sys/fs/cgroup') / unified[0].lstrip('/')
    cpu_text = (directory / 'cpu.max').read_text().strip()
    memory_text = (directory / 'memory.max').read_text().strip()
    parts = cpu_text.split()
    if len(parts) != 2 or parts[0] == 'max':
        raise ValueError('a finite current-cgroup CPU quota is required')
    quota, period = map(int, parts)
    memory = int(memory_text)
    if quota <= 0 or period <= 0 or quota * 100 != period * expected_cpu_percent or memory != 1073741824:
        raise ValueError('expected CPUQuota=' + str(expected_cpu_percent) + '% and MemoryMax=1 GiB')
    return {'membership': unified[0], 'cpu_max_path': str(directory / 'cpu.max'),
            'memory_max_path': str(directory / 'memory.max'), 'cpu_max_raw': cpu_text,
            'memory_max_raw': memory_text, 'quota_us': quota, 'period_us': period,
            'cpu_quota_percent': expected_cpu_percent, 'memory_max_bytes': memory,
            'scope': 'Actual current process cgroup files; before/after observations, not continuous monitoring.'}


def prepare_stage(stage, peer, protocol, run_id):
    own_name = f'block_{peer}.npz'
    own = require_identity(stage / own_name, protocol['reference']['staged_files'][own_name])
    manifest = {'run_id': run_id, 'files': protocol['reference']['staged_files']}
    path = stage / 'MANIFEST.json'
    encoded = canonical(manifest) + b'\n'
    if path.exists():
        if path.read_bytes() != encoded:
            raise ValueError('refusing to overwrite a different or original staging manifest')
    else:
        with path.open('xb') as stream:
            stream.write(encoded)
    return {'owned_file': own_name, 'owned_file_identity': own, 'manifest': identity(path),
            'scope': 'Global identity manifest; this owner needs only its own block file.'}


def endpoint(value):
    return {'ip': value[0], 'port': value[1]}


def run_peer(args):
    require_commit(args.source_commit)
    if args.out.resolve() == args.stage.resolve() or args.stage.resolve() in args.out.resolve().parents:
        raise ValueError('owner output must be separate from staging')
    args.out.mkdir(parents=True, exist_ok=False)
    record = {'schema': 'pft-tcp-owner-receipt-v1', 'peer': args.peer, 'pid': os.getpid(),
              'source_commit': args.source_commit, 'tcp_protocol_sha256': args.protocol_sha256,
              'private_argv': list(sys.argv), 'status': 'started', 'exit_code': 2,
              'training_invocations': 0, 'connection_attempts': 0}
    listener = connection = None
    detached_fd = detached_stat = None
    try:
        protocol = verify_tcp_freeze(args.protocol_sha256)
        run_id = tcp_run_id(args.protocol_sha256, protocol)
        record['tcp_run_id'] = run_id
        record['resources_before'] = cgroup_resources()
        record['staging'] = prepare_stage(args.stage, args.peer, protocol, run_id)
        from math_core import environment
        import train
        record['environment'] = environment(1)
        record['startup_wall_seconds'] = time.perf_counter() - PROCESS_ENTRY
        connect_started = time.perf_counter()
        record['connection_attempts'] = 1
        try:
            if args.peer == 0:
                bind_ip, expected_ip = private_ipv4(args.bind_ip), private_ipv4(args.expected_peer_ip)
                listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                listener.bind((bind_ip, 0))
                listener.listen(1)
                address = endpoint(listener.getsockname())
                record['expected_peer_ip'] = expected_ip
                save_json(args.out / 'READY.json', {
                    'schema': 'pft-tcp-ready-v1', 'status': 'listening', 'peer': 0,
                    'pid': os.getpid(), 'tcp_run_id': run_id, 'tcp_protocol_sha256': args.protocol_sha256,
                    'endpoint': address, 'expected_peer_ip': expected_ip, 'accept_deadline_seconds': 60,
                })
                listener.settimeout(max(0.001, connect_started + 60 - time.perf_counter()))
                connection, remote = listener.accept()
                listener.close()
                listener = None
                if remote[0] != expected_ip:
                    raise ValueError('accepted peer IP differs from the predeclared address')
            else:
                address = private_ipv4(args.connect_ip)
                if not 1 <= args.connect_port <= 65535:
                    raise ValueError('peer 1 requires the actual READY port')
                record['requested_connect'] = {'ip': address, 'port': args.connect_port}
                connection = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                connection.settimeout(10)
                connection.connect((address, args.connect_port))
                if connection.getpeername()[0] != address:
                    raise ValueError('connected address differs from the predeclared address')
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            nodelay = connection.getsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY)
            if nodelay != 1:
                raise ValueError('TCP_NODELAY observation must be 1')
            record['connection'] = {'local': endpoint(connection.getsockname()),
                                    'remote': endpoint(connection.getpeername()), 'tcp_nodelay': nodelay}
        finally:
            record['connection_wall_seconds'] = time.perf_counter() - connect_started
        detached_fd = connection.detach()
        detached_stat = os.fstat(detached_fd)
        record['training_invocations'] = 1
        sys.argv = [str(ROOT / 'train.py'), '--mode', 'peer', '--peer', str(args.peer),
                    '--stage', str(args.stage), '--out', str(args.out / 'worker'),
                    '--run-id', run_id, '--fd', str(detached_fd)]
        core_started = time.perf_counter()
        signal.setitimer(signal.ITIMER_REAL, 300)
        try:
            train.main()
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            record['core_call_wall_seconds'] = time.perf_counter() - core_started
        record['resources_after'] = cgroup_resources()
        record.update(status='completed', exit_code=0)
    except Exception:
        record['status'] = 'failed'
        record['error'] = traceback.format_exc()
        (args.out / 'FAILURE.txt').write_text(record['error'])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if listener is not None:
            listener.close()
        if connection is not None:
            connection.close()
        if detached_fd is not None and detached_stat is not None:
            try:
                current = os.fstat(detached_fd)
                if stat.S_ISSOCK(current.st_mode) and (current.st_dev, current.st_ino) == (detached_stat.st_dev, detached_stat.st_ino):
                    os.close(detached_fd)
            except OSError:
                pass
        if 'resources_after' not in record:
            try:
                record['resources_after'] = cgroup_resources()
            except (OSError, ValueError) as error:
                record['resource_readback_error'] = str(error)
        usage = resource.getrusage(resource.RUSAGE_SELF)
        record['cost_before_final_receipt'] = {
            'process_entry_wall_seconds': time.perf_counter() - PROCESS_ENTRY,
            'user_seconds': usage.ru_utime, 'system_seconds': usage.ru_stime,
            'peak_rss_kib': usage.ru_maxrss,
            'scope': 'One process entry through startup, connect, original train.main and unwind; final receipt/manifest writes are outside this timer.',
        }
        record['publication'] = 'Private receipt: redact endpoints, argv and cgroup/path strings in public copies; preserve original SHA.'
        save_json(args.out / 'WRAPPER.json', record)
        files = {str(path.relative_to(args.out)): identity(path) for path in sorted(args.out.rglob('*'))
                 if path.is_file() and path != args.out / 'MANIFEST.json'}
        save_json(args.out / 'MANIFEST.json', {'files': files, 'excludes_self': True,
                                              'total_file_bytes_excluding_manifest': sum(v['bytes'] for v in files.values())})
    return record['exit_code']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--peer', type=int, choices=(0, 1), required=True)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--protocol-sha256', required=True)
    parser.add_argument('--source-commit', required=True)
    parser.add_argument('--bind-ip')
    parser.add_argument('--expected-peer-ip')
    parser.add_argument('--connect-ip')
    parser.add_argument('--connect-port', type=int)
    args = parser.parse_args()
    if args.peer == 0 and (not args.bind_ip or not args.expected_peer_ip or args.connect_ip or args.connect_port):
        parser.error('peer 0 requires only --bind-ip and --expected-peer-ip')
    if args.peer == 1 and (not args.connect_ip or args.connect_port is None or args.bind_ip or args.expected_peer_ip):
        parser.error('peer 1 requires only --connect-ip and --connect-port')
    cpus = sorted(os.sched_getaffinity(0))
    if len(cpus) < 2:
        raise ValueError('two allowed logical CPUs are required')
    os.sched_setaffinity(0, cpus[:2])
    os.environ.update(OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1')

    def interrupted(signum, frame):
        raise InterruptedError('TCP owner interrupted or core deadline expired: ' + str(signum))

    for name in (signal.SIGTERM, signal.SIGINT, signal.SIGALRM):
        signal.signal(name, interrupted)
    return run_peer(args)


if __name__ == '__main__':
    raise SystemExit(main())
