#!/usr/bin/env python3
"""Compose three reviewed HOST class deltas; this does not qualify or install an APK."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import re
import sys
import traceback
import zipfile

sys.dont_write_bytecode = True
ROOT = Path('/home/qq/hepta-razr-final-e20-20261229')
OUTPUT = ROOT / 'combined020-r1'
PARENT = ROOT / 'flight019-prepare-budget-candidate-r1/build-r1/combined-app.jar'
PARENT_SHA = '1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65'
NAMES = {'jd_home_supplement', 'npu_notes_business', 'flight_protocol_cleanup'}


def need(value, reason):
    if not value:
        raise ValueError(reason)


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def pin(path):
    path = Path(path)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': digest(path)}


def checked(ref):
    need(type(ref) is dict and {'path', 'sha256'} <= set(ref), 'missing exact input reference')
    p = Path(ref['path'])
    need(p.is_absolute() and p.is_file() and not p.is_symlink() and p.resolve() == p,
         'canonical regular input required: ' + str(p))
    need(re.fullmatch('[0-9a-f]{64}', ref['sha256']) and digest(p) == ref['sha256'],
         'input digest differs: ' + str(p))
    if 'bytes' in ref:
        need(p.stat().st_size == ref['bytes'], 'input size differs: ' + str(p))
    return p


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')


def contains_pin(value, ref):
    if isinstance(value, dict):
        if value.get('path') == ref['path'] and value.get('sha256') == ref['sha256']:
            return value.get('bytes', ref['bytes']) == ref['bytes']
        return any(contains_pin(v, ref) for v in value.values())
    return isinstance(value, list) and any(contains_pin(v, ref) for v in value)


def classes(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        need(len(names) == len(set(names)) and bool(names), 'duplicate or empty class archive')
        need(all(re.fullmatch(r'[A-Za-z0-9_$/]+\.class', n) for n in names), 'non-class archive entry')
        return {n: z.read(n) for n in names}


def write_jar(path, values):
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(values.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', type=Path, required=True)
    ap.add_argument('--inputs-sha256', required=True)
    ap.add_argument('--out', type=Path, required=True)
    a = ap.parse_args()
    inp = checked({'path': str(a.inputs), 'sha256': a.inputs_sha256})
    cfg = json.loads(inp.read_text())
    need(cfg.get('schema') == 'hepta020.reviewed-components.v1' and cfg.get('status') == 'ready_for_host_composition',
         'reviewed component input is not ready')
    need(cfg.get('composer') == pin(Path(__file__).resolve()), 'composer source pin differs')
    need(len(cfg['components']) == 3 and {v['name'] for v in cfg['components']} == NAMES,
         'exact three reviewed components required')
    need(a.out.parent == OUTPUT and re.fullmatch(r'build-r[1-9][0-9]*', a.out.name) and not a.out.exists(),
         'new isolated output required')
    parent = checked({'path': str(PARENT), 'bytes': 8127611, 'sha256': PARENT_SHA})
    old = classes(parent)
    need(len(old) == 2741, 'original019 inventory differs')
    combined, owners, refs, component_rows = dict(old), {}, [pin(parent), pin(inp)], []
    for component in cfg['components']:
        jar = checked(component['jar'])
        current = classes(jar)
        need(set(old) <= set(current), component['name'] + ': deleted parent classes')
        delta = {n: raw for n, raw in current.items() if n not in old or old[n] != raw}
        need(bool(delta), component['name'] + ': no component change')
        declared = component['class_delta_sha256']
        need(set(delta) == set(declared), component['name'] + ': undeclared class mutation')
        for name, raw in delta.items():
            need(name.startswith('org/trillionnium/hepta/'), 'non-Hepta class mutation: ' + name)
            need(hashlib.sha256(raw).hexdigest() == declared[name], 'component class digest differs: ' + name)
            need(name not in owners, 'components overlap; compose source and requalify explicitly: ' + name)
            combined[name] = raw
            owners[name] = component['name']
        need(component['source_files'] and component['qualified_reports'], 'component sources and qualifications required')
        for ref in component['source_files']:
            refs.append(pin(checked(ref)))
        for q in component['qualified_reports']:
            report = json.loads(checked(q['file']).read_text())
            need(q['pass_key'] in ('pass', 'passed') and report.get(q['pass_key']) is True,
                 component['name'] + ': qualification has not passed')
            need(contains_pin(report, pin(jar)), component['name'] + ': qualification is not bound to the actual component JAR')
            refs.append(pin(checked(q['file'])))
        refs.append(pin(jar))
        component_rows.append({'name': component['name'], 'jar': pin(jar), 'class_delta_sha256': declared,
                               'source_files': component['source_files'], 'qualified_reports': component['qualified_reports']})
    helper = load_module(checked(cfg['strict_abi_helper']), 'frozen018_abi_helper')
    reader = load_module(checked(cfg['class_parser']), 'frozen016_class_parser')
    closure = load_module(checked(cfg['synthetic_closure']), 'frozen018_accessor_closure')
    for key in ('strict_abi_helper', 'class_parser', 'synthetic_closure'):
        refs.append(pin(checked(cfg[key])))
    abi = helper.strict_abi(old, combined, reader.class_info)
    accessor = closure.verify(old, combined, set(owners), [])
    need(accessor['pass'] is True, 'combined accessor closure failed')
    a.out.mkdir(mode=0o700)
    report = {'schema': 'hepta020.host-class-composition.v1', 'pass': False, 'phone_operations': 0,
              'apk_built': False, 'signed': False, 'installed': False, 'final_combined_regressions_passed': False,
              'source_restoration_claimed': False, 'components': component_rows, 'parent': pin(parent),
              'composer': pin(Path(__file__).resolve()), 'inputs': pin(inp)}
    try:
        write_jar(a.out / 'combined-app.jar', combined)
        write_jar(a.out / 'class-overlay.zip', {n: combined[n] for n in owners})
        need(classes(a.out / 'combined-app.jar') == combined, 'combined JAR readback differs')
        need(classes(a.out / 'class-overlay.zip') == {n: combined[n] for n in owners}, 'overlay readback differs')
        delta = [{'name': n, 'owner': owners[n], 'parent_sha256': hashlib.sha256(old[n]).hexdigest() if n in old else None,
                  'sha256': hashlib.sha256(combined[n]).hexdigest(), 'bytes': len(combined[n])} for n in sorted(owners)]
        save(a.out / 'STRICT-ABI-PRESERVATION.json', abi)
        save(a.out / 'SYNTHETIC-ACCESSOR-CLOSURE.json', accessor)
        save(a.out / 'CLASS-DELTA.json', delta)
        save(a.out / 'SOURCE-LINEAGE.json', {'source_complete': False, 'missing_original_source_restored': False,
             'original019_jar_still_required': True, 'components': component_rows})
        for ref in refs:
            checked(ref)
        report.update({'pass': True, 'jar': pin(a.out / 'combined-app.jar'), 'overlay': pin(a.out / 'class-overlay.zip'),
                       'class_delta': pin(a.out / 'CLASS-DELTA.json'), 'source_lineage': pin(a.out / 'SOURCE-LINEAGE.json'),
                       'class_count': len(combined), 'changed_class_count': len(set(old) & set(owners)),
                       'added_class_count': len(set(owners) - set(old)), 'preserved_original_class_count': len(set(old) - set(owners)),
                       'strict_abi_exemptions': 0, 'synthetic_accessor_exemptions': 0})
    except BaseException as e:
        report.update({'error': repr(e), 'traceback': traceback.format_exc()})
    save(a.out / 'RESULT.json', report)
    print(json.dumps({'pass': report['pass'], 'result': pin(a.out / 'RESULT.json')}), flush=True)
    return 0 if report['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
