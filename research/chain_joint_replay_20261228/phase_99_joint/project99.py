"""Read the original project receipts. No test server, CLI, model, or build is launched."""
from contextlib import redirect_stdout
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tomllib

SCRIPTS = {
    'verify87.py': 'f9565e6a93b8bdc82f7e604570c0fb49782527dddc5a63b35709e1577e7fc635',
    'sources87.py': '5400f8e0d6a1295c268e4244fbd0de70edcb23329577cc0b25e206ed72a2e946',
    'sources87.json': 'c0d2917ed9666b61e751475a986457643e410dfe079bc6da608d184acfa30a2c',
    'verify97.py': '8d9ed39fd1ed3726038f130545f1d70e4aee1fe86a2aa0aca37ca48a7b1ae884',
    'exchange97.py': '97d2302727a39e7aa0ff59221bc37a32d06ff5f5ad4b88353233ab93c2bc6dbf',
    'relay97.py': '6a4e0208641d38659edccba2962e262a6b6662b6009e1e5762bc699b0f76589c',
    'built.json': '9f9f1ab2572ef9f69770b99edcb9f385ee0c112cdf0c609f795992a54d6926be',
    'build-verified97.json': '793effbc403b204cd148e64f1b0e584afcbac84d63aa4d16c49cd901d5f53090',
}
WEIGHTS = {
    '0': '98a4af355640c262083ac773a3a2049285bc8de4a7f8e0249d0388e959f2d784',
    '3': '5c7ebdbd1b4e4040c01671b56dd025e4dcc4cb9d4021616947f2f69fe4010438',
    '4': '9bcaf5eddc834831459493b8553493e10f5ad31c93c97c09c0788ffa8069c341',
    'manifest.json': '707ccca9df06536618ff269f34f216941c76ccbfebd9dcb9702b811f96747f60',
    'current.i16le': '72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe',
}
CASES = {'native99revoke': 'revoked', 'native99fresh': 'fifth'}
SOURCE = '878b8f9bbdd03b642ff9745283126232fa83210e'
TREE = '02572ded0b3735ffd178161932c83fe4c7ed6b5d'
LOCK = '73bf08bad9cbc84754a5b67d11fc85128ddb7161a859f33d3148cc4f85df82d0'
BAZEL = '8e79248692971fec2e3f1bf04b70110286eaf17cc3a64537361bdae4ac47fd71'
RETAINED = 'hepta-infer-worker-b04-retained'
INVENTORY = ('codex', 'codex-hepta-agentd', 'hepta-cell-population', 'hepta-infer-worker', RETAINED)


def need(value, msg):
    if not value:
        raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(p):
    need(p.is_file() and not p.is_symlink(), 'file required')
    with p.open('rb') as f:
        return dict(bytes=os.fstat(f.fileno()).st_size, sha256=hashlib.file_digest(f, 'sha256').hexdigest())


def source_proof(root, audit):
    for name in ('sources87.py', 'sources87.json', 'verify87.py'):
        need(pin(audit / name)['sha256'] == SCRIPTS[name], 'reviewed source verifier')
    m = runpy.run_path(str(audit/'sources87.py'))
    src = root/'step20/strict/pair57/joint86'
    records = json.loads((audit/'sources87.json').read_bytes())
    entries = m['listing'](src)
    need(len(entries) == records['index_entries'] and m['digest'](entries) == TREE == records['candidate_tree'], 'index')
    for name, spec in records['files'].items():
        actual = m['file_record'](src/name, entries[name.encode()][1])
        need(actual == spec.get('candidate', spec.get('shared')), 'tracked source')
    need(pin(src/'codex-rs/Cargo.lock')['sha256'] == LOCK and pin(src/'MODULE.bazel.lock')['sha256'] == BAZEL, 'lock')
    cargo = tomllib.loads((src/'codex-rs/Cargo.lock').read_text())
    resolved = {r['name']: r['source'] for r in cargo['package'] if r['name'].startswith('trnm-')}
    need(sorted(resolved) == records['resolved'] and len(resolved) == 3, 'dependency set')
    suffix = 'Trillionnium-Chain.git?rev=' + SOURCE + '#' + SOURCE
    need(all(v.endswith(suffix) for v in resolved.values()), 'same revision')
    return dict(index_entries=len(entries), blobs_checked=len(records['files']), tree=TREE, cargo_lock=LOCK,
                bazel_lock=BAZEL, resolved={k: v.split('#')[-1] for k, v in resolved.items()})


def build_proof(root, audit, exchange):
    proof = source_proof(root, audit)
    for name in ('verify97.py', 'exchange97.py', 'relay97.py', 'built.json', 'build-verified97.json'):
        need(pin(exchange/name)['sha256'] == SCRIPTS[name], 'pinned receiver')
    b = json.loads((exchange/'built.json').read_bytes())
    need(b['source'] == SOURCE and not b['production'], 'receiver')
    for f, key in [('build/debug/trnm-pon-node', 'cli'), ('open97', 'helper')]:
        identity = pin(exchange/f)
        need(identity['bytes'] == b[key]['size'] and identity['sha256'] == b[key]['sha256'], 'receiver executable')
    calls = root/'step79dispatch'
    for name, expected in WEIGHTS.items():
        need(pin(calls/'step18-weight'/name)['sha256'] == expected, 'fixed public test inputs')
    proof.update(receiver=b['source'], fixture=b['fixture_source'], receiver_tree=b['tree'],
                 cli=b['cli'], helper=b['helper'], pinned_test_inputs=WEIGHTS)
    d = root/'step99/build'
    exe = d/'artifacts/debug'
    binaries = [p for p in (exe/'deps').glob('b04_ordinary-*') if not p.suffix and os.access(p, os.X_OK)]
    need(len(binaries)==1 and re.fullmatch(r'b04_ordinary-[a-f0-9]{16}', binaries[0].name), 'one test')
    test_path = 'deps/' + binaries[0].name
    artifacts = {name: pin(exe/name) for name in (*INVENTORY, test_path)}
    need(artifacts[RETAINED] == pin(calls/'build/debug'/RETAINED), 'existing experiment worker')
    proof.update(binaries=artifacts, test=test_path, logs={name: pin(d/(name+'.log')) for name in ('bins','fixture')})
    return proof


def command_proof(exchange, name):
    folder = exchange/'runs'/name
    cal = exchange/'runs/cli_only_97'
    m = runpy.run_path(str(exchange/'verify97.py'))
    old_argv = sys.argv
    try:
        sys.argv = ['verify97.py','--linked',str(folder)]
        with redirect_stdout(io.StringIO()) as out:
            m['main']()
    finally:
        sys.argv = old_argv
    linked = out.getvalue().encode()
    records = {}
    for f in sorted((folder/'process').glob('*.json')):
        local = f.read_bytes()
        if f.name == 'bootstrap.json' or f.name.startswith('init-'):
            sub = 'prime'
        else:
            sub = 'normal'
        result = (folder/sub/f.name).read_bytes()
        need(local == (cal/'process'/f.name).read_bytes() and result == (cal/sub/f.name).read_bytes(), 'calibration bytes')
        item = json.loads(local)
        need(item['exit'] == 0 and item['output_sha256'] == sha(result), 'command')
        records[f.stem] = dict(action=item['command'], entry_sha256=sha(local), bytes=len(result),
                               output_sha256=sha(result), exit=item['exit'])
    need(len(records) == 14, 'helper and thirteen node invocations')
    report = (folder/'normal/report.json').read_bytes()
    return dict(linked=json.loads(linked), linked_sha256=sha(linked), linked_bytes=len(linked),
                report_sha256=sha(report), after=pin(folder/'normal/after.json'),
                commands=records), json.loads(report)['session_tag']


def project(root, build_only=False):
    os.environ.update(GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='file', GIT_OPTIONAL_LOCKS='0',
                      GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0')
    audit = root/'step87/audit'
    exchange = root/'step97/exchange'
    build = build_proof(root, audit, exchange)
    if build_only:
        return build
    prior = runpy.run_path(str(audit/'verify87.py'))
    for name, key in [('hepta-cell-population', 'POP'), ('hepta-infer-worker', 'WORKER'), (RETAINED, 'RETAINED')]:
        need(build['binaries'][name]['sha256'] == prior[key], 'worker must match original marker check')
    sessions = set()
    cases = {}
    for name, kind in CASES.items():
        log = (root/'step79dispatch'/name/'caller.log').read_bytes()
        evidence = prior['trace_rows'](log, kind, True, TREE)
        paired, tag = command_proof(exchange, name)
        need(tag not in sessions, 'two distinct runs')
        sessions.add(tag)
        cases[name] = dict(selector=prior['CASES'][kind], caller=dict(bytes=len(log),sha256=sha(log)),
                           phases=evidence, receiver=paired)
    return dict(build=build, cases=cases, distinct_local_sessions=len(sessions))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Original private r4 evidence')
    parser.add_argument('--build-only', action='store_true')
    args = parser.parse_args()
    print(json.dumps(project(args.root.resolve(strict=True), args.build_only), indent=2, sort_keys=True))
