"""File identities only. Do not import or call any reviewed module."""
from pathlib import Path
import hashlib
import json

ROOT = Path('/workspace/scratch/29c21622cfa1/root_action_ce_interval_v1')
OUT = Path(__file__).resolve().parent
pins, checks = {}, []

def read(name, expected=None):
    data = (ROOT/name).read_bytes()
    got = dict(path=str(ROOT/name), bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    pins[name] = got
    if expected is not None:
        checks.append(dict(name=name, passed=(got['bytes'],got['sha256']) ==
                           (expected['bytes'],expected['sha256']), expected=expected, actual=got))
    return data

mf = read('SOURCE_MANIFEST.json', dict(bytes=1150,
    sha256='0bce9d76847fd810a005740ba2f69926d0ff3ee7af0963db75e288205b1f158b'))
manifest = json.loads(mf)
for name, identity in manifest['files'].items():
    read(name, identity)
read('SOURCE_ONLY_STATUS.json')
original = Path(manifest['frozen_existing_envelope_source']).read_bytes()
copied = (ROOT/'source/action_ce_error_bounds.py').read_bytes()
checks.append(dict(name='inherited-envelope-exact', passed=original == copied,
                   original=manifest['frozen_existing_envelope_source']))
for name, identity in pins.items():
    data = (ROOT/name).read_bytes()
    checks.append(dict(name='after:'+name,
                       passed=(len(data),hashlib.sha256(data).hexdigest()) ==
                       (identity['bytes'],identity['sha256'])))
report = dict(schema='ndu.action-ce-interval.independent-identities.v1',
              status='PASSED' if all(x['passed'] for x in checks) else 'FAILED',
              source_files=pins, identity_checks=checks, check_count=len(checks),
              candidate_imports_calls=0, new_AST_compile_or_qualification=0,
              new_target_model_native_Rust_remote_Git=0)
with (OUT/'IDENTITY_CHECKS.json').open('xb') as f:
    f.write((json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(dict(status=report['status'], files=len(pins), checks=len(checks),
                     candidate_calls=0),sort_keys=True))
raise SystemExit(0 if report['status']=='PASSED' else 1)
