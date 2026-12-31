"""Five genuine local CLI calls; all files are newly generated synthetic data."""
from fractions import Fraction as F
import hashlib
import json
import os
import resource
import subprocess
import sys
import time
from affine_exact import Line
from ledger_model import canonical_json, context_wire, message_wire
from qualification_support import ROOT, COUNTS, TRACES, context, prepare


def run_cli(name, mode, context_file, input_file, output_file, directory, expected_exit):
    receipt_file = directory / (name + '_RECEIPT.json')
    row = {'api': 'real_binary_cli', 'name': name, 'process_attempted': True,
           'process_started': False, 'terminal_received': False}
    TRACES.append(row)
    COUNTS['real_CLI_calls'] += 1
    started, old = time.perf_counter(), resource.getrusage(resource.RUSAGE_CHILDREN)
    process = None
    try:
        process = subprocess.Popen([sys.executable, '-B', str(ROOT / 'compact_cli.py'),
            '--mode', mode, '--context', str(context_file), '--input', str(input_file),
            '--output', str(output_file), '--receipt', str(receipt_file)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        row.update(process_started=True, pid=process.pid)
        stdout, stderr = process.communicate(timeout=10)
        row.update(terminal_received=True, exit_code=process.returncode)
        COUNTS['real_CLI_completed'] += 1
        for suffix, data in (('STDOUT.txt', stdout), ('STDERR.txt', stderr)):
            with (directory / (name + '_' + suffix)).open('xb') as handle:
                handle.write(data)
        assert process.returncode == expected_exit
        receipt = json.loads(receipt_file.read_bytes())
        assert receipt['sources_unchanged'] is True
        assert receipt['status'] == ('completed' if expected_exit == 0 else 'rejected')
        row['receipt'] = receipt
        if expected_exit == 0:
            COUNTS['real_CLI_successes'] += 1
            output = output_file.read_bytes()
            assert receipt['output'] == {'bytes': len(output), 'sha256': hashlib.sha256(output).hexdigest()}
        else:
            COUNTS['expected_CLI_rejections'] = COUNTS.get('expected_CLI_rejections', 0) + 1
        return receipt
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.communicate()
            row['terminated_after_error'] = True
        now = resource.getrusage(resource.RUSAGE_CHILDREN)
        row.update(wall_seconds=time.perf_counter() - started,
                   waited_cpu_seconds=now.ru_utime + now.ru_stime - old.ru_utime - old.ru_stime,
                   waited_process_peak_rss_kib=now.ru_maxrss)


def real_cli_controls():
    directory = ROOT / 'qualification_v1' / 'cli'
    directory.mkdir(mode=0o700)
    ctx = context(3, (F(-1), F(2)))
    raw = ((Line(F(1, 3), F(2, 7)), Line(F(3), F(-1))),
           (Line(F(0), F(0)),), (Line(F(5, 9), F(-2, 3)),))
    message = prepare(ctx, 'cli', raw)
    context_file, message_file = directory / 'CONTEXT.json', directory / 'MESSAGE.json'
    source = canonical_json(message_wire(message))
    for path, data in ((context_file, canonical_json(context_wire(ctx))), (message_file, source)):
        with path.open('xb') as handle:
            handle.write(data)
    packet, recovered = directory / 'PACKET.bin', directory / 'RECOVERED.json'
    run_cli('ENCODE', 'encode', context_file, message_file, packet, directory, 0)
    run_cli('DECODE', 'decode', context_file, packet, recovered, directory, 0)
    assert recovered.read_bytes() == source and message_file.read_bytes() == source
    bad = directory / 'TRAILING.bin'
    with bad.open('xb') as handle:
        handle.write(packet.read_bytes() + b'\x00')
    missing_output = directory / 'REJECTED.json'
    run_cli('BAD_PACKET', 'decode', context_file, bad, missing_output, directory, 1)
    assert not missing_output.exists()
    duplicate = directory / 'DUPLICATE_CONTEXT.json'
    with duplicate.open('xb') as handle:
        handle.write(b'{"budget":{},"budget":{}}')
    run_cli('DUPLICATE_CONTEXT', 'decode', duplicate, packet, directory / 'NO_CONTEXT.json', directory, 1)
    sentinel = directory / 'EXISTING.json'
    with sentinel.open('xb') as handle:
        handle.write(b'preserve-original')
    run_cli('NO_OVERWRITE', 'decode', context_file, packet, sentinel, directory, 1)
    assert sentinel.read_bytes() == b'preserve-original'
    assert all((f.stat().st_mode & 0o777) == 0o600 for f in directory.iterdir() if f.is_file())
    return {'real_cli_calls': 5, 'successful_conversions': 2, 'expected_rejected_calls': 3,
            'exact_JSON_byte_roundtrip': True, 'binary_bytes': packet.stat().st_size,
            'JSON_bytes': len(source), 'context_bootstrap_bytes': context_file.stat().st_size}
