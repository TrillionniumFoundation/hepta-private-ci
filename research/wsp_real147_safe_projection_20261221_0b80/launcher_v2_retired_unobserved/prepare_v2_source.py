"""Byte-copy the approved V1 scientific sources; prepare a launcher-only amendment.

This file only reads source/receipt bytes and writes a separate review envelope.
It imports no target module, reads no world, and starts no scientific process.
"""
from pathlib import Path
import ast
import difflib
import hashlib
import json

BASE = Path(__file__).resolve().parent.parent
OLD = BASE / 'head147_real_projection_v1'
OUT = Path(__file__).resolve().parent / 'frozen_review_v2'
EVENT = 'wsp0b80-real147-projection-once-v2-preload'
REMOTE = '/home/qian-qi/wsp0b80-real147-safe-projection-v2-preload-20261221'


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def put(name, raw):
    path = OUT / name
    with path.open('xb') as stream:
        stream.write(raw)
    return pin(raw)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n').encode()


old_protocol_raw = (OLD/'REAL_PROTOCOL_FROZEN.json').read_bytes()
old_protocol = json.loads(old_protocol_raw)
assert pin(old_protocol_raw)['sha256'] == '67f2a080950a0721126877de8fa8dc9705dc2082f3cd9fcc94775b068b38d3d7'
qualification_raw = (OLD/'SYNTHETIC_RESULT.json').read_bytes()
assert pin(qualification_raw) == old_protocol['synthetic_result']
qualification = json.loads(qualification_raw)
assert set(qualification['sources']) == set(old_protocol['sources'])
assert all(qualification['sources'][name] == identity for name, identity in old_protocol['sources'].items())
OUT.mkdir(mode=0o700, exist_ok=False)
old_runner = (OLD/'run_real_once.py').read_text()
old_gate = """        for name, identity in qualification['sources'].items():
            if name in protocol['sources'] and protocol['sources'][name] != identity:
                raise ValueError('source changed after synthetic qualification: '+name)
"""
new_gate = """        amendment = protocol['launcher_only_amendment']
        if amendment['changed_source'] != 'run_real_once.py' or set(qualification['sources']) != set(protocol['sources']):
            raise ValueError('exact original qualification source axis')
        if amendment['qualified_original_runner'] != qualification['sources']['run_real_once.py'] or \\
           amendment['amended_runner'] != protocol['sources']['run_real_once.py'] or \\
           amendment['qualified_original_runner'] == amendment['amended_runner']:
            raise ValueError('explicit original/new launcher identity pair')
        for name, identity in qualification['sources'].items():
            expected_identity = amendment['amended_runner'] if name == 'run_real_once.py' else identity
            if protocol['sources'][name] != expected_identity:
                raise ValueError('scientific source changed after original synthetic qualification: '+name)
"""
assert old_runner.count(old_gate) == 1
new_runner = old_runner.replace(old_gate, new_gate)
anchor = '        import numpy.linalg\n'
assert new_runner.count(anchor) == 1
new_runner = new_runner.replace(anchor, anchor + "        if sys.version_info[:2] == (3, 14):\n            import _ast_unparse  # Python 3.14 ast.unparse dependency, before the closed open scope.\n")
new_runner = new_runner.replace("'FROZEN_REVIEWED_ONCE'", "'FROZEN_LAUNCHER_V2_REQUIRES_PARENT_APPROVAL'")
new_runner = new_runner.replace('wsp0b80-real147-projection-once-v1', EVENT)
ast.parse(new_runner)
compile(new_runner, 'run_real_once.py', 'exec')

sources, unchanged = {}, []
for name, identity in old_protocol['sources'].items():
    original = (OLD/name).read_bytes()
    assert pin(original) == identity
    raw = new_runner.encode() if name == 'run_real_once.py' else original
    if name != 'run_real_once.py':
        assert raw == original
        unchanged.append(name)
    sources[name] = put(name, raw)
put('SYNTHETIC_RESULT.json', qualification_raw)
put('ORIGINAL_REAL_PROTOCOL_FROZEN.json', old_protocol_raw)
prior = {}
for relative in ('remote_execution/REAL_ORIGINAL_REQUEST.json',
                 'remote_execution/REAL_ORIGINAL_START.json',
                 'remote_execution/REAL_FIRST_STATUS_AND_LOG.json',
                 'remote_execution/failed_output/STOPPED.json'):
    raw = (OLD/relative).read_bytes()
    name = 'PRIOR_V1_'+Path(relative).name
    prior[name] = put(name, raw)

protocol = dict(old_protocol)
protocol.update(schema='hepta.real147.actual-projection-launcher-amendment.v2',
    status='FROZEN_LAUNCHER_V2_REQUIRES_PARENT_APPROVAL', event=EVENT, root=REMOTE, sources=sources)
protocol['launcher_only_amendment'] = dict(
    changed_source='run_real_once.py',
    qualified_original_runner=old_protocol['sources']['run_real_once.py'],
    amended_runner=sources['run_real_once.py'],
    unchanged_other_source_count=len(unchanged),
    original_real_protocol=pin(old_protocol_raw),
    original_qualification=old_protocol['synthetic_result'],
    qualification_scope='Reuse completed original synthetic qualification only for byte-identical scientific sources. The amended launcher is separately source-reviewed; it was not executed in that qualification.',
    preload='Only Python3.14 explicitly imports _ast_unparse before install_scope. Python3.12 does not import a nonexistent module.',
    dependency_source=dict(path='/usr/lib/python3.14/_ast_unparse.py',bytes=40422,
        sha256='2c477f40fe644f8e8454e8af97aaf3de90579bdce5ddfe597f29d3012d10443f'),
    scientific_open_scope_changed=False,
    original_numeric_profile_and_all_177_input_pins_changed=False,
    original_scientific_limits_changed=False,
    original_failed_event=dict(event=old_protocol['event'], job_id='1a29c97be3e-d253-88de',
        durable_state='failed',exit_code=1,head_calls_started=0,head_calls_completed=0,
        projection_started=False,replayed=False,evidence=prior),
    parent_approval_required_before_stage_and_execution=True)
protocol_raw = json_bytes(protocol)
protocol_pin = put('REAL_PROTOCOL_FROZEN.json', protocol_raw)
runner_diff = ''.join(difflib.unified_diff(old_runner.splitlines(True), new_runner.splitlines(True),
    fromfile='v1/run_real_once.py', tofile='v2/run_real_once.py'))
put('RUNNER_V1_TO_V2.diff', runner_diff.encode())
put('PROTOCOL_V1_TO_V2.diff', ''.join(difflib.unified_diff(old_protocol_raw.decode().splitlines(True),
    protocol_raw.decode().splitlines(True),fromfile='v1/REAL_PROTOCOL_FROZEN.json',
    tofile='v2/REAL_PROTOCOL_FROZEN.json')).encode())
request = dict(host='rog',executable='/usr/bin/timeout',
    args=['--signal=KILL','240','/usr/bin/python3','-I','-B',REMOTE+'/run_real_once.py',protocol_pin['sha256']],
    cwd=REMOTE,env=protocol['environment'],idempotency_key=EVENT,nice=15,
    cpu_quota_percent=100,memory_max_bytes=1073741824,timeout_seconds=270)
put('PROPOSED_ORIGINAL_REQUEST.json',json_bytes(request))
index = dict(schema='hepta.real147.launcher-v2-review-index.v1',protocol=protocol_pin,
    original_protocol=pin(old_protocol_raw),source_count=len(sources),unchanged_other_sources=unchanged,
    amended_runner=sources['run_real_once.py'],original_runner=old_protocol['sources']['run_real_once.py'],
    only_changed_original_source='run_real_once.py',
    source_validation='All exact byte pins and Python parse/compile; no target module import or execution',
    science_started=False,staged_remote=False,requires_parent_approval=True,
    sources=sources,prior_failed_evidence=prior)
put('REVIEW_INDEX.json',json_bytes(index))
print(json.dumps(dict(protocol=protocol_pin,runner=sources['run_real_once.py'],unchanged=len(unchanged),
    review_root=str(OUT),actual_head_calls=0,projection_calls=0),sort_keys=True))
