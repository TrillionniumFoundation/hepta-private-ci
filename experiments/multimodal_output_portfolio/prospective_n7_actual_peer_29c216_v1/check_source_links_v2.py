"""Only compare saved metadata and Python AST literal data; never import modules."""
from pathlib import Path
import ast
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
mf = json.loads((ROOT / 'source_review/old_runtime_v3/frozen_source/SOURCE_MANIFEST.json').read_bytes())
deps = json.loads((ROOT / 'existing_new7_snapshot/score_helper/DEPENDENCIES.json').read_bytes())
checks = []
for name, pin in deps['files'].items():
    checks.append({'name': name, 'passed': mf['files'].get(name) == pin,
                   'expected': pin, 'manifest_value': mf['files'].get(name)})
constants = {}
tree = ast.parse((ROOT / 'existing_new7_snapshot/score_helper/new7_score.py').read_bytes())
for node in tree.body:
    if (isinstance(node, ast.Assign) and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ('ACTUATORS', 'BASE', 'KERNEL')):
        constants[node.targets[0].id] = ast.literal_eval(node.value)
direct = json.loads((ROOT / 'direct_metadata_snapshot/original/RESULT.json').read_bytes())
for name, wanted in (
        ('direct_actuator', direct['checkpoint_files']['after']['actuator_identity']),
        ('base', direct['checkpoint_files']['frozen_base_identity']),
        ('kernel', direct['checkpoint_files']['frozen_kernel_identity'])):
    got = constants['ACTUATORS']['direct'] if name == 'direct_actuator' else constants[name.upper()]
    checks.append({'name': name, 'passed': got == wanted, 'expected': wanted, 'actual': got})
result = {'schema': 'repo-audit.new7.saved-source-link-review.v2',
    'passed': all(x['passed'] for x in checks), 'checks': checks, 'checks_count': len(checks),
    'direct_checkpoint_pin_from_saved_result': {k: direct['checkpoint_files']['after'][k]
        for k in ('bytes', 'sha256', 'actuator_identity', 'critic_identity')},
    'candidate_imports': 0, 'candidate_calls': 0, 'new_target_or_weight_reads': 0,
    'prior_metadata_helper_error': 'SOURCE_LINK_V1_ERROR.tool-result.json',
    'correction': 'Removed an unrelated attempted ast.literal_eval of STAGES containing bit shifts. No candidate source or recorded result changed.',
    'not_a_candidate_qualification': True}
raw = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
with (ROOT / 'SOURCE_LINK_CHECKS.json').open('xb') as f:
    f.write(raw)
    f.flush()
    os.fsync(f.fileno())
print(json.dumps({'passed': result['passed'], 'checks': len(checks), 'bytes': len(raw),
                  'sha256': hashlib.sha256(raw).hexdigest()}))
raise SystemExit(0 if result['passed'] else 1)
