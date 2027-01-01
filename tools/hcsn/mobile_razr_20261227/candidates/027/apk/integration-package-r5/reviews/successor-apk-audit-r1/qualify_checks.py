#!/usr/bin/env python3
"""New auditor metadata joins only; original gate tools and Android are not run."""
import argparse
import copy
import hashlib
import io
import json
from pathlib import Path
import tarfile
import traceback

ENTRY_PIN = (42272, '67e4ca213e4b9617e58880cccf9422e354f465cb7fb9370dc4bc3ceda0c1d210')
ARCHIVE_PIN = (525204, '9920568688a6f6bf6e2b7f2fbfe23a8478fe2a77427a5326bb877ec9f0e07eca')


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    entry = here / 'generated-r2/audit_unsigned_apk_successor_r1.py'
    raw = entry.read_bytes(); assert tuple(pin(raw).values()) == ENTRY_PIN
    module = {'__name__': 'host_checks', '__file__': str(entry)}
    exec(compile(raw, str(entry), 'exec'), module)
    out = args.out.resolve(); assert out.parent.is_dir() and not out.exists(); out.mkdir(mode=0o700)
    records = []

    def record(name, fn):
        try:
            detail = fn(); records.append({'name': name, 'passed': True, 'details': detail})
        except Exception as error:
            records.append({'name': name, 'passed': False, 'error': str(error), 'traceback': traceback.format_exc()})

    def refused(fn, expected):
        try:
            fn()
        except ValueError as error:
            assert str(error) == expected, str(error)
            return {'rejection': str(error)}
        raise AssertionError('Expected refusal was not observed')

    archive_raw = (here.parent / 'actual-apk-byte-a1/ORIGINAL-AUDIT.tar.xz').read_bytes()
    assert tuple(pin(archive_raw).values()) == ARCHIVE_PIN
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode='r:xz') as bundle:
        read = lambda name: json.loads(bundle.extractfile(name).read())
        captured = {key: read('build/' + name) for key, name in (
            ('class_abi_closure', 'CLASS-ABI-CLOSURE.json'), ('json_abi_jar', 'JSON-ABI-JAR.json'),
            ('json_abi_apk', 'JSON-ABI-APK.json'))}
        result = read('build/BUILD-RESULT.json'); delta = read('build/CLASS-DELTA.json')
        manifest = read('java/APP-INTEGRATION-SOURCE-r7.json')
    inventory_path = here.parent / 'actual-legacy027-jvm-a1/originals/JAR-CLASS-INVENTORY.json'
    inventory_raw = inventory_path.read_bytes()
    current = {name + '.class': {k: row[k] for k in ('bytes', 'sha256')}
               for name, row in json.loads(inventory_raw).items()}
    old = dict(current)
    for row in delta['entries']:
        assert current.get(row['name']) == row['candidate']
        if row['parent'] is None: del old[row['name']]
        else: old[row['name']] = row['parent']
    roots = sorted(row['path'].split('/java/source/', 1)[1][:-5] for row in manifest['files'])
    verify = module['verify_gate_coverage']; report = {}
    record('actual_r4_producer_shape_readback', lambda: (verify(captured, old, current, roots, result, report),
        {'scope': 'EXISTING_METADATA_JOIN_ONLY', 'parent_index_derived_from_original_delta': True, 'counts': report})[1])
    for name, mutate, message in (
        ('missing_strict_row', lambda c: c['class_abi_closure']['strict_abi']['rows'].pop(), 'EXACT_COMPLETE_STRICT_ABI_COVERAGE_WITHOUT_EXEMPTIONS'),
        ('duplicate_strict_row', lambda c: c['class_abi_closure']['strict_abi']['rows'].append(c['class_abi_closure']['strict_abi']['rows'][0]), 'EXACT_COMPLETE_STRICT_ABI_COVERAGE_WITHOUT_EXEMPTIONS'),
        ('stale_class_count', lambda c: c['class_abi_closure']['accessor_closure'].__setitem__('merged_class_count', 1), 'DERIVED_CLASS_GATE_COUNTS'),
        ('accessor_error', lambda c: c['class_abi_closure']['accessor_closure']['unresolved_merged_accessor_calls'].append('HOST_ONLY'), 'ACCESSOR_ERROR:unresolved_merged_accessor_calls')):
        changed = copy.deepcopy(captured); mutate(changed)
        record(name, lambda changed=changed, message=message: refused(lambda: verify(changed, old, current, roots, result, {}), message))
    families = module['SUCCESSOR_FAMILIES']
    fixture_old = {family + '.class': pin(b'old:' + family.encode()) for family in families}
    fixture_old['retained/Unchanged.class'] = pin(b'unchanged')
    fixture_new = {**fixture_old, **{family + '.class': pin(b'new:' + family.encode()) for family in families}}

    class FixtureAudit:
        request = {'previous_jar': {'path': '/HOST_METADATA_FIXTURE_ONLY/previous.jar'}}
        def zip_index(self, path, expected): return fixture_old, {}
        def save(self, name, raw, source=None): return pin(raw)

    check = lambda candidate: module['verify_successor_class_inventory'](FixtureAudit(), fixture_old, candidate, {})
    record('two_family_metadata_fixture', lambda: (check(fixture_new), {'scope': 'TINY_HOST_METADATA_ONLY'})[1])
    for name, changed in (
        ('unrelated_change', {**fixture_new, 'retained/Unchanged.class': pin(b'wrong')}),
        ('family_prefix_collision', {**fixture_new, families[0] + 'Injected.class': pin(b'wrong')})):
        record(name, lambda changed=changed: refused(lambda: check(changed), 'ONLY_REVIEWED_FENCE_AND_IMPORT_FAMILIES_CHANGED'))
    assert entry.read_bytes() == raw and inventory_path.read_bytes() == inventory_raw
    output = {'schema': 'hepta.027-successor-auditor-host-directed-checks.v1', 'passed': all(r['passed'] for r in records),
        'checks': records, 'entry': pin(raw), 'existing_archive': pin(archive_raw), 'existing_jar_inventory': pin(inventory_raw),
        'source_unchanged': True, 'existing_gate_tools_rerun': False, 'actual_successor_apk_audited': False,
        'android_executed': False, 'phone_operations': 0, 'new_product_or_business_success_claimed': False}
    (out / 'RESULT.json').write_text(json.dumps(output, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'passed': output['passed'], 'checks': len(records), 'failures': [r['name'] for r in records if not r['passed']]}))
    return 0 if output['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
