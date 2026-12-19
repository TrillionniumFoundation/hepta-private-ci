"""Inspect candidate Rust as bytes and exact text deltas only."""
import base64
import difflib
import hashlib
import json
from pathlib import Path

R = Path('/tmp/hepta-ndu-root-20261218-recovered')
B = Path('/workspace/hepta-ndu-research/publication_queue/control_theory/terminal_attempt_settlement_v1')
p = json.loads((R / 'stage1_packet.json').read_text())
d = p['delivery']
checks = []

def check(n, ok):
    checks.append({'name': n, 'ok': bool(ok)})

def ident(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(), 'blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest(), 'lines': len(b.splitlines())}

check('frozen_package', json.loads((B / 'REVIEW_PACKAGE.json').read_text()) == d)
for row in d['sources'] + d['documents']:
    b = (B / 'files' / row['path'] if row in d['sources'] else B / row['path']).read_bytes()
    actual = ident(b)
    for key in ('bytes', 'sha256', 'blob', 'lines'):
        check(row['path'] + ':' + key, actual[key] == row[key])
    if row in d['sources'] and not row['base_blob'] and 'tests' not in row['path']:
        check(row['path'] + ':new_production_under_500', actual['lines'] < 500)
fresh = {x['path']: x for x in p['fresh']}
for row in d['sources']:
    if row['base_blob']:
        old = (B / 'preimages' / row['path']).read_bytes()
        f = fresh[row['path']]
        data = f['actual']['content']
        fb = base64.b64decode(data) if f['actual'].get('encoding') == 'base64' else data.encode()
        check(row['path'] + ':base_blob', ident(old)['blob'] == row['base_blob'] == f['actual']['sha'])
        check(row['path'] + ':fresh_full_preimage', fb == old)
delta = json.loads((B / 'EXACT_DELTA.json').read_text())
check('23_exact_changes', len(delta['changes']) == d['change_counts']['substitutions'] == 23)
added = removed = 0
for row in d['sources']:
    new = (B / 'files' / row['path']).read_text()
    if row['base_blob']:
        old = (B / 'preimages' / row['path']).read_text()
        changes = [x for x in delta['changes'] if Path(x['path']).name == Path(row['path']).name]
        forward = old
        for i, c in enumerate(changes):
            check(row['path'] + ':forward_unique:' + str(i), forward.count(c['old']) == 1)
            forward = forward.replace(c['old'], c['new'], 1)
        check(row['path'] + ':exact_forward', forward == new)
        inverse = new
        for i, c in enumerate(reversed(changes)):
            check(row['path'] + ':inverse_unique:' + str(i), inverse.count(c['new']) == 1)
            inverse = inverse.replace(c['new'], c['old'], 1)
        check(row['path'] + ':exact_inverse', inverse == old)
    else:
        old = ''
    for op, a, b, c, e in difflib.SequenceMatcher(None, old.splitlines(), new.splitlines(), autojunk=False).get_opcodes():
        if op in ('replace', 'delete'):
            removed += b - a
        if op in ('replace', 'insert'):
            added += e - c
check('13_sources_166104_bytes', len(d['sources']) == 13 and sum(r['bytes'] for r in d['sources']) == 166104)
check('actual_source_delta', (added, removed) == (672, 5))
check('source_and_contract_gate', added + removed + len((B / 'CONTRACT_ZH.md').read_text().splitlines()) == 727)
report = {'schema': 'hepta.root.terminal-attempt-source-reception.v1', 'delivery_git': '3f3fef351772b215780d3fe9b90eb655a94e7ec3',
          'peer_git': '240f71121bbf65fd20d90da3bd737f51d89ab532', 'fresh_preimages_commit': p['fresh_parent'],
          'checks': checks, 'check_count': len(checks), 'failed_checks': [x for x in checks if not x['ok']],
          'added': added, 'removed': removed, 'source_bytes': 166104,
          'root_semantic_scope': {'four_new_sources_full': [191, 154, 111, 113], 'all_23_delta_blocks': True,
                                  'final_contract_full': 50, 'source_audit_full': 45,
                                  'existing_nine_files': 'exact changes and direct wiring context, not nine new full-file semantic reads'},
          'compiled': False, 'tests_run': False, 'candidate_AST_import_execution': False,
          'default_config_attachment_in_this_stage': False, 'all_legacy_training_migrated': False,
          'complete_cost_accounting': False, 'automatic_resume': False}
(R / 'stage1_ROOT_RECEPTION.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ('check_count', 'failed_checks', 'added', 'removed', 'source_bytes')}))
if report['failed_checks']:
    raise SystemExit(1)
