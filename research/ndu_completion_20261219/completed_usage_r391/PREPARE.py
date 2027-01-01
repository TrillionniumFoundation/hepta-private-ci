from pathlib import Path
import base64
import difflib
import gzip
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
SOURCE = ROOT / 'ndu_r386_completed_usage_fix_v1'
OUT = ROOT / 'r391_completed_usage_publication'
PREFIX = 'research/ndu_completion_20261219/completed_usage_r391/'


def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest(),
            hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest())


raw = (SOURCE / 'SOURCE_ONLY.packet.json').read_bytes()
assert pin(raw) == (
    2591026, '8b4bdbcf5d90f5422d56b693b1210f90a685ab899ca7f9287c73c87e17b51423',
    '5a11a30fc129a122ae9e9f7793252d3f361f02a4')
files = {}
for row in json.loads(raw)['files']:
    name, content = row['filename'], row['content'].encode()
    assert name not in files and not Path(name).is_absolute() and '..' not in Path(name).parts
    assert pin(content)[:2] == (row['bytes'], row['sha256']), name
    files[name] = content
assert len(files) == 47
expected_before = {
    'codex-rs/core/src/session/mod.rs': '5bdd0b54c0ac7c1ca98edbfaf901630df7528545',
    'codex-rs/core/src/session/turn.rs': 'cc1997a810846dd6c7607685f437e53210dc7576',
    'codex-rs/core/tests/suite/rollout_budget.rs': 'd9fc921348a71b85e918e9ca25e9815a75ae1b17'}
after = sorted(name[6:] for name in files if name.startswith('after/'))
assert len(after) == 5
assert set(after) == set(expected_before) | {
    'codex-rs/core/src/session/completed_usage_tests.rs',
    'codex-rs/core/src/session/token_usage.rs'}
rows, combined, changed = [], [], 0
for path in after:
    new = files['after/' + path]
    old = files.get('before/' + path, b'')
    if path in expected_before:
        assert pin(old)[2] == expected_before[path]
    patch = list(difflib.unified_diff(old.decode().splitlines(keepends=True),
                                    new.decode().splitlines(keepends=True),
                                    fromfile='a/' + path if old else '/dev/null',
                                    tofile='b/' + path))
    changed += sum(1 for line in patch if line.startswith(('+', '-'))
                   and not line.startswith(('+++', '---')))
    combined.extend(patch)
    row = dict(path=path, text=new.decode(), git_blob=pin(new)[2],
               expected_status='modified' if path in expected_before else 'added')
    if path in expected_before:
        row.update(before_text=old.decode(), before_blob=pin(old)[2])
    rows.append(row)
assert ''.join(combined).encode() == files['COMPLETE.patch']
assert changed == 393
old_method = files['before/codex-rs/core/src/session/mod.rs'].decode().split(
    '    pub(crate) async fn record_token_usage_info(')[1].split(
    '    pub(crate) async fn recompute_token_usage')[0]
new_module = files['after/codex-rs/core/src/session/token_usage.rs'].decode()
assert old_method.count('record_rollout_budget_usage') == 1
assert new_module.count('record_rollout_budget_usage') == 1
assert new_module.split('pub(super) async fn record_token_usage_info_after_budget')[1].count(
    'record_rollout_budget_usage') == 0
report = dict(
    schema='ndu.completed-usage.root-source-admission.v1', status='SOURCE_ONLY_RUST_UNRUN',
    frozen_source_base='8835664f9220e3d598daf6cfa5aa5d1f5d7916ae',
    packet_bytes=pin(raw)[0], packet_sha256=pin(raw)[1], packet_git_blob=pin(raw)[2],
    complete_members_checked=47, exact_patch_rebuilt=True, changed_source_lines=393,
    exact_existing_paths=3, new_paths=2,
    parent_applicability='Publication performs complete current-parent before guards and added/modified compare before ref CAS.',
    root_semantic_review='Complete five-file patch, README, source chain, regressions and normal gate plan; previously inspected real Completed, state, persistence and abort source.',
    ordering='Synchronous original budget Result precedes Completed presentation waits; remaining event/state/contributor ordering and error propagation are retained.',
    primary_regression='Actual HTTP/SSE sampler and Session task abort with a full event queue; separate real state-lock cancellation fixture.',
    compatibility_regressions='Valid first Completed and invalid-first-unit duplicate behavior via a second real turn reminder.',
    intended_regression_instances=4, executed_regression_instances=0,
    rust_parse_compile_test_fix_fmt=0, model_provider_calls=0,
    canonical_audit_credit=0, accepted_canonical=1977, remaining_canonical=1921,
    scope='No cross-attempt provider billing, crash durability, completed-event delivery or physical NDU fee claim.')
report_raw = (json.dumps(report, indent=2) + '\n').encode()
rows.append(dict(path=PREFIX + 'ROOT_SOURCE_ADMISSION.json', text=report_raw.decode(),
                 git_blob=pin(report_raw)[2]))
assert changed + report_raw.count(b'\n') < 500
plan = dict(label='completed_usage_accounting_fix',
            parent='17ae6cadbd76735943655fb1e5a4a94d70365638',
            mode='EXACT_COMPLETED_USAGE_PATCH',
            message='fix(core): charge admitted completion usage before cancellable presentation',
            files=rows)
(OUT / 'ROOT_SOURCE_ADMISSION.json').write_bytes(report_raw)
plan_raw = json.dumps(plan, ensure_ascii=False) + '\n'
(OUT / 'PRODUCTION_PLAN.json').write_text(plan_raw)
compressed = gzip.compress(raw, mtime=0)
wrapper = dict(encoding='base64', compression='gzip', original_bytes=len(raw),
               original_sha256=pin(raw)[1], original_git_blob=pin(raw)[2],
               compressed_bytes=len(compressed), compressed_sha256=pin(compressed)[1],
               data=base64.b64encode(compressed).decode())
assert gzip.decompress(compressed) == raw
evidence = []
for name, data in [('COMPLETE_SOURCE_PACKET.gzip.base64.json',
                    (json.dumps(wrapper, separators=(',', ':')) + '\n').encode()),
                   ('PREPARE.py', Path(__file__).read_bytes())] + [
                       (name, files[name]) for name in (
                           'README.md', 'SOURCE_CHAIN.md', 'REGRESSION_OBLIGATIONS.md', 'NORMAL_GATE_PLAN.md')]:
    evidence.append(dict(path=PREFIX + name, text=data.decode(), git_blob=pin(data)[2]))
assert sum(r['text'].count('\n') for r in evidence) < 500
evidence_plan = dict(label='completed_usage_complete_evidence', parent='SET_PRODUCTION_HEAD',
                     message='research: retain complete completion-accounting source and real regression definitions',
                     files=evidence)
evidence_raw = json.dumps(evidence_plan, ensure_ascii=False) + '\n'
(OUT / 'EVIDENCE_PLAN.json').write_text(evidence_raw)
print(json.dumps(dict(status='SOURCE_ONLY', production_chars=len(plan_raw),
                      production_lines=changed+report_raw.count(b'\n'),
                      evidence_chars=len(evidence_raw),
                      evidence_lines=sum(r['text'].count('\n') for r in evidence))))
