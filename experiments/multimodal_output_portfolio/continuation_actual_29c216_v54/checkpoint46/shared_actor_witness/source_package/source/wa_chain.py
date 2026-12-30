"""Read-only complete local stage artifacts; this is not a process dispatcher."""
from pathlib import Path
import wa_contract as C
from wa_io import need, fields, descriptor, read, parse, pin, name, SOURCE_ROOT


def stage(result_desc, receipt_desc, kind, check):
    result_raw = descriptor(result_desc, 16 << 20, check)
    receipt_raw = descriptor(receipt_desc, 2 << 20, check)
    root = Path(result_desc['path']).parent
    need(Path(result_desc['path']).name == 'RESULT.json'
         and receipt_desc['path'] == str(root / 'RECEIPT.json'), 'One exact completed local stage directory')
    result, receipt = parse(result_raw), parse(receipt_raw, allow_float=True)
    need(result['schema'] == C.PROFILE + '.' + kind + '-result' and result['passed'] is True
         and receipt['schema'] == C.PROFILE + '.receipt' and receipt['kind'] == kind
         and receipt['passed'] is True and receipt['error'] is None and receipt['preservation_errors'] == []
         and receipt['result'] == pin(result_raw), 'Complete same-stage successful result/receipt')
    manifest = parse(read(root / 'OUTPUT_MANIFEST.json', 4 << 20, check))
    fields(manifest, ('files', 'nonrefundable_reserved_bytes', 'attempted_files', 'reservation_refunds',
                      'failed_partial_files_may_remain'), 'Complete finite output member map')
    need(type(manifest['files']) is dict and 1 <= len(manifest['files']) <= C.LIMITS[kind]['files']
         and manifest['reservation_refunds'] == 0 and manifest['failed_partial_files_may_remain'] is False,
         'No failed prefix counted as completed source')
    bodies = {}; total = 0
    for rel, wanted in manifest['files'].items():
        name(rel); fields(wanted, ('bytes', 'sha256'), 'Whole stage file pin')
        raw = read(root / rel, 32 << 20, check, wanted); total += len(raw)
        need(total <= C.LIMITS[kind]['output_bytes'], 'Bounded full original stage bytes')
        bodies[rel] = raw
    actual = set(); entries = 0
    for p in root.rglob('*'):
        entries += 1
        need(entries <= 10 * C.LIMITS[kind]['files'] + 2, 'Finite original stage traversal before reading excess entries')
        need(not p.is_symlink(), 'No original stage symlink')
        if p.is_file(): actual.add(p.relative_to(root).as_posix())
    need(actual == set(bodies) | {'OUTPUT_MANIFEST.json', 'RECEIPT.json'}
         and bodies['RESULT.json'] == result_raw, 'Whole completed original namespace, not selected summary')
    before, after = (parse(bodies[n]) for n in ('SOURCE_BEFORE.json', 'SOURCE_AFTER.json'))
    own = pin((SOURCE_ROOT / 'SOURCE_MANIFEST.json').read_bytes())
    need(before == after and before['manifest'] == own, 'Same frozen new path source before/after')
    process = parse(bodies['PROCESS.json'], allow_float=True)
    need(process['passed'] is True and process['error'] is None and process['preservation_errors'] == []
         and process['kind'] == kind and process['resources'] == C.LIMITS[kind], 'Actual local stage complete closure')
    return result, bodies

