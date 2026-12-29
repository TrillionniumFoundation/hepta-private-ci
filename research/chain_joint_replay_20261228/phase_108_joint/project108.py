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
    'verify106.py': '439a87cb32246a502ed54a8d11a2f8cec2afdc68c640c104186691631dde8e0f',
    'exchange106.py': '3523975b695952c8fd66d9990c3d989f41daeabee1e80366e24e750fc7d6c940',
    'relay106.py': 'd896ddd0292545eff3b7eb2b2066f33ca10fbf1a7d4cef5ec38c4053087ca83b',
    'prime14.py': '8086c388a45878a23a9b1c799fc9c67622fd0240f8b66086a319a357a1eaa83d',
    'open106.rs': 'c9bf230a5cb830c075d416628def21c75e324b94cec30b584d952475b77d9974',
    'built.json': '1d6e3bff19db3d1c985245696257134fa14d5da9342a429a4b14520a5f68fa02',
    'binding.json': '988898b70c8ab7e67987db7789747387a58de941f01ba5e0e6a632addfb6f2ba',
    'adapted.json': '38e51e49153a5919cf513b156d28df08a44083ae34b88c1b87eec1ddc9d704a0',
    'calibrated106.json': '161ecf9a839a795ce494fb72dbcc3083a40b7d464915058d8ce2d86b8ceebe55',
    'export.json': 'd34bacf0877fe7e71ada2941e6cd953752201c0510343181254dd1e725c7a87d',
    'baseline.json': 'c9a43ea0ad040f10b15c3c753b03c8468c490a02592583076393fa80d231e883',
    'test-only.patch': '321750ca9a605d33f446b6d896d5c5765dd98da3f2194efb1f52dcd612232826',
}
WEIGHTS = {
    '0': '98a4af355640c262083ac773a3a2049285bc8de4a7f8e0249d0388e959f2d784',
    '3': '5c7ebdbd1b4e4040c01671b56dd025e4dcc4cb9d4021616947f2f69fe4010438',
    '4': '9bcaf5eddc834831459493b8553493e10f5ad31c93c97c09c0788ffa8069c341',
    'manifest.json': '707ccca9df06536618ff269f34f216941c76ccbfebd9dcb9702b811f96747f60',
    'current.i16le': '72c6294cd28a71254f3581e96c72a06c1085f54d4b5a2aa6f124d8d1ad921dfe',
}
CASES = {'native108revoke': 'revoked', 'native108fresh': 'fifth'}
SOURCE = '878b8f9bbdd03b642ff9745283126232fa83210e'
PARENT = '02572ded0b3735ffd178161932c83fe4c7ed6b5d'
TREE = 'c6f7d0ba7cbca8beab71411e826ddff500afba45'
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
    base = root/'step20/strict/pair57/joint86'
    src = root/'step108/build/joint'
    exchange = root/'step106/export'
    for name in ('binding.json','test-only.patch'):
        need(pin(exchange/name)['sha256']==SCRIPTS[name],'pinned basis')
    binding = json.loads((exchange/'binding.json').read_bytes())
    records = json.loads((audit/'sources87.json').read_bytes())
    previous = m['listing'](base)
    entries = m['listing'](src)
    need(len(entries) == records['index_entries'] and m['digest'](entries) == TREE == binding['after'], 'index')
    need(m['digest'](previous)==PARENT==binding['before']==records['candidate_tree'], 'prior index')
    changed = sorted(k.decode() for k in entries if entries[k]!=previous[k])
    need(previous.keys()==entries.keys() and changed==sorted(binding['updates']) and len(changed)==2,'only test files')
    current = {}
    bearing = {}
    old_keys = {k for changes in binding['updates'].values() for k in changes}
    for name, spec in records['files'].items():
        old = m['file_record'](base/name, previous[name.encode()][1])
        need(old == spec.get('candidate', spec.get('shared')), 'parent tracked source')
        value = m['file_record'](src/name,entries[name.encode()][1])
        actual = (src/name).read_bytes()
        bearing[name] = sum(actual.count(k.encode()) for k in old_keys)
        if name in changed:
            raw = (base/name).read_bytes()
            for a,b in binding['updates'][name].items():
                need(raw.count(a.encode())==1 and len(a)==len(b) and len(a) in (40,64),'fixed literal')
                raw=raw.replace(a.encode(),b.encode())
            need(raw==actual,'all candidate bytes')
            current[name]=value
        else:
            need(value==old,'unchanged selected source')
    need(sum(bearing.values())==0,'stale prior literals in selected files')
    need(pin(src/'codex-rs/Cargo.lock')['sha256'] == LOCK and pin(src/'MODULE.bazel.lock')['sha256'] == BAZEL, 'lock')
    cargo = tomllib.loads((src/'codex-rs/Cargo.lock').read_text())
    resolved = {r['name']: r['source'] for r in cargo['package'] if r['name'].startswith('trnm-')}
    need(sorted(resolved) == records['resolved'] and len(resolved) == 3, 'dependency set')
    suffix = 'Trillionnium-Chain.git?rev=' + SOURCE + '#' + SOURCE
    need(all(v.endswith(suffix) for v in resolved.values()), 'same revision')
    return dict(index_entries=len(entries), blobs_checked=len(records['files']), tree=TREE, prior=PARENT, delta=current,
                old_pins_checked=len(old_keys), stale_literal_count=sum(bearing.values()), cargo_lock=LOCK,
                bazel_lock=BAZEL, resolved={k: v.split('#')[-1] for k, v in resolved.items()})


def build_proof(root, audit, exchange):
    proof = source_proof(root, audit)
    for name in SCRIPTS:
        if name in ('verify87.py','sources87.py','sources87.json'):
            continue
        need(pin(exchange/name)['sha256'] == SCRIPTS[name], 'pinned receiver')
    baseline = json.loads((exchange/'baseline.json').read_bytes())
    export = json.loads((exchange/'export.json').read_bytes())
    need(export['source']==SOURCE and not export['production'],'new export source')
    for name,record in baseline['changed'].items():
        file=exchange/'fixture'/name
        raw=exchange/'baseline/prefix.bin' if name=='prefix.bin' else exchange/'native'/name
        need(pin(file)==record['actual'] and raw.read_bytes()==file.read_bytes(),'new fixture bytes')
    proof.update(fixture_pins={k:obj['actual'] for k,obj in baseline['changed'].items()})
    b = json.loads((exchange/'built.json').read_bytes())
    need(b['source'] == SOURCE and not b['production'], 'receiver')
    for f, key in [('build/debug/trnm-pon-node', 'cli'), ('open106', 'helper')]:
        identity = pin(exchange/f)
        need(identity['bytes'] == b[key]['size'] and identity['sha256'] == b[key]['sha256'], 'receiver executable')
    calls = root/'step79dispatch'
    for name, expected in WEIGHTS.items():
        need(pin(calls/'step18-weight'/name)['sha256'] == expected, 'fixed public test inputs')
    proof.update(receiver=b['source'], fixture=b['fixture_source'], receiver_tree=b['tree'],
                 cli=b['cli'], helper=b['helper'], pinned_test_inputs=WEIGHTS)
    d = root/'step108/build'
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
    cal = exchange/'runs/cli_only_106'
    m = runpy.run_path(str(exchange/'verify106.py'))
    old_argv = sys.argv
    try:
        sys.argv = ['verify106.py','--linked',str(folder)]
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
    for f in ('application.json','manifest.json','prefix.bin','task/packet.bin'):
        use='task.bin' if f=='task/packet.bin' else f
        need((folder/'prime'/use).read_bytes()==(exchange/'fixture'/f).read_bytes(), 'session input byte equality')
    report = (folder/'normal/report.json').read_bytes()
    need(json.loads(report)['reference_sha256']==json.loads((exchange/'binding.json').read_bytes())['reference_sha256'],
         'caller reference from exported manifest')
    return dict(linked=json.loads(linked), linked_sha256=sha(linked), linked_bytes=len(linked),
                report_sha256=sha(report), after=pin(folder/'normal/after.json'),
                commands=records), json.loads(report)['session_tag']


def project(root, build_only=False, source_only=False):
    os.environ.update(GIT_NO_LAZY_FETCH='1', GIT_ALLOW_PROTOCOL='file', GIT_OPTIONAL_LOCKS='0',
                      GIT_NO_REPLACE_OBJECTS='1', GIT_TERMINAL_PROMPT='0')
    audit = root/'step87/audit'
    exchange = root/'step106/export'
    if source_only:
        return source_proof(root, audit)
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
    parser.add_argument('--source-only', action='store_true')
    args = parser.parse_args()
    print(json.dumps(project(args.root.resolve(strict=True), args.build_only, args.source_only), indent=2, sort_keys=True))
