#!/usr/bin/env python3
"""Run exact Start admission source with explicitly declared HOST fixtures.

This is not an actual-025-JAR, Android, runtime-generation, or phone test.
Portable packaging derivative; not executed during publication packaging.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
PROJECT = HERE
GATE = HERE / 'source/org/trillionnium/hepta/local/GeneralAppStartModelAdmission.java'
EXPECTED = '45b80830fa2e9dbc8bb3743562c9e573ff51659cbae63579df5b8c440ab4c780'

def pin(path):
    raw = path.read_bytes()
    return {'file': str(path.relative_to(PROJECT)), 'bytes': len(raw),
            'sha256': hashlib.sha256(raw).hexdigest()}

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

gate = pin(GATE)
need(gate['bytes'] == 1061 and gate['sha256'] == EXPECTED,
     'exact published source input required')
java = shutil.which('java')
need(java is not None, 'local Java runtime required')
build = HERE / 'build-r1'
need(not build.exists(), 'fresh isolated HOST output required')
build.mkdir()
classes = build / 'classes'
classes.mkdir()
exact = build / 'GeneralAppStartModelAdmission.java'
exact.write_bytes(GATE.read_bytes())
fixtures = sorted((HERE / 'fixtures').rglob('*.java'))
need(len(fixtures) == 4, 'three fixture collaborators and one harness required')
commands = []

def run(name, argv):
    completed = subprocess.run(argv, cwd=HERE, stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=40)
    (build / (name + '.stdout')).write_bytes(completed.stdout)
    (build / (name + '.stderr')).write_bytes(completed.stderr)
    need(len(completed.stdout) < 65536 and len(completed.stderr) < 65536,
         'bounded command output required')
    commands.append({'name': name, 'argv': argv, 'exit_code': completed.returncode,
                     'stdout_sha256': hashlib.sha256(completed.stdout).hexdigest(),
                     'stderr_sha256': hashlib.sha256(completed.stderr).hexdigest()})
    need(completed.returncode == 0, 'HOST source-gate command failed: ' + name)
    return completed.stdout

run('compile', [java, '-m', 'jdk.compiler/com.sun.tools.javac.Main', '-source', '8', '-target', '8',
                '-d', str(classes.relative_to(HERE)), str(exact.relative_to(HERE)), *[str(p.relative_to(HERE)) for p in fixtures]])
observed = json.loads(run('execute', [java, '-ea', '-cp', str(classes.relative_to(HERE)),
    'org.trillionnium.hepta.local.StartGateReproduction']))
need(observed == {'pass': True, 'source_gate_cases': 8, 'fixture_collaborators': True,
                 'actual025_configuration_loaded': False, 'actual025_jar_executed': False,
                 'phone_operations': 0}, 'complete reported scope required')
result = {
    'schema': 'hepta025.start-gate-source-fixture-reproduction.v1',
    'pass': True,
    'gate_source': gate,
    'fixture_sources': [pin(p) for p in fixtures],
    'runner_source': pin(Path(__file__).resolve()),
    'observed': observed,
    'commands': commands,
    'proved': [
        'A false hcsnConfiguration predicate refuses before invoking the supplied model callback',
        'Only the old callback model type and matching legacy-checkpoint SHA pass this source gate',
        'A callback exception retains its original exception identity',
    ],
    'not_proved': [
        'The actual 025 configuration predicate for the selected 316 profile',
        'The actual 025 LocalModelEngine callback method body',
        'GeneralAppStartAttempt.requireRuntime or durable refusal serialization',
        'The exact refusal observed on the phone in the current owner-button attempt',
        'An actual 025 JAR or Android end-to-end execution',
    ],
    'compiler_scope': 'HOST compiler with source8/target8; no Android or actual025 API/ABI claim',
    'portable_packaging_derivative': True,
    'original_runner_sha256': '9b2ac385c0b530a4799031ae3795e1e2386b17a03739c7acd691d9dd280708f7',
    'production_sources_changed': False,
    'host_tunnel_calls': 0,
    'phone_operations': 0,
}
target = build / 'RESULT.json'
target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(pin(target)))
