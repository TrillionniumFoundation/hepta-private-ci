#!/usr/bin/env python3
"""HOST-only packaging of qualified024 original owner recovery navigation over the pinned023 APK."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET
import zipfile

sys.dont_write_bytecode = True
ROOT = Path('/home/qq/hepta-razr-final-e20-20261229')
P20 = Path('/tmp/hepta-root021-final-e20-20261231')
P18 = ROOT / 'app-candidate018'
OUTROOT = Path('/home/qq/hepta-razr-daf91a-20261231/release022/package024-candidate-r1')
PARENT_RECORD_SHA = '0b2d616d3d761800e7399600220c5b45f7c6003535257bb37cd5e6bdd770d2a5'
PARENT_JAR = '7445a45fcdaf5223e019511e293df3746e69f0948111edef4a35936254edb7d1'
PARENT_APK = '5363317c6e4dbcf186e58b55639891320f3ea20a72328232a0166f5fca8b6030'
PARENT_MANIFEST = '3d4499f13b5bc601026d0f9aef4dc4cbdb08efa0c06a82ba649333e629bf9520'
INPUTS18 = '80b1602869141549f43f2038be756c0fef3a627e2a5e6c94dde6b10fcfdc0b5a'
VERSION_CODE = 568766024
VERSION_NAME = '0.568766024.0-hcsn-local-bg'
CHECKPOINT = 'cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced'
QUALIFICATIONS = {'actual_combined_jar', 'future_bound_consumer'}
NS = '{http://schemas.android.com/apk/res/android}'
CHANGED_APK = {'AndroidManifest.xml', 'classes.dex', 'assets/hepta-build-identity.json'}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    p = Path(path)
    with p.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    return {'path': str(p), 'bytes': p.stat().st_size, 'sha256': digest}


def checked(ref):
    p = Path(ref['path'])
    need(p.is_absolute() and p.resolve() == p and p.is_file() and not p.is_symlink(), 'canonical input required: ' + str(p))
    current = pin(p)
    need(current['sha256'] == ref['sha256'] and current['bytes'] == ref.get('bytes', current['bytes']), 'input changed: ' + str(p))
    return p


def fixed(path, digest):
    return checked({'path': str(path), 'sha256': digest})


def save(path, value):
    with Path(path).open('x', encoding='utf-8') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def contains_pin(value, ref):
    if isinstance(value, dict):
        if value.get('path') == ref['path'] and value.get('sha256') == ref['sha256']:
            return value.get('bytes', ref['bytes']) == ref['bytes']
        return any(contains_pin(v, ref) for v in value.values())
    return isinstance(value, list) and any(contains_pin(v, ref) for v in value)


def manifest(raw):
    need(sha(raw) == PARENT_MANIFEST, 'parent023 manifest changed')
    text = raw.decode('utf-8')
    before = ET.fromstring(text)
    for k, value in [('versionCode', '568766023'), ('versionName', '0.568766023.0-hcsn-local-bg')]:
        need(before.get(NS + k) == value and text.count('android:' + k + '="' + value + '"') == 1, 'ambiguous parent manifest version')
    result = text.replace('android:versionCode="568766023"', 'android:versionCode="568766024"')
    result = result.replace('android:versionName="0.568766023.0-hcsn-local-bg"', 'android:versionName="' + VERSION_NAME + '"')
    after = ET.fromstring(result)
    need(after.get(NS + 'versionCode') == str(VERSION_CODE) and after.get(NS + 'versionName') == VERSION_NAME, 'new manifest version differs')
    for k in ('versionCode', 'versionName'):
        after.set(NS + k, before.get(NS + k))
    need(ET.tostring(before) == ET.tostring(after), 'manifest changes outside version')
    need(not any(n.get(NS + 'name') == 'android.permission.INTERNET' for n in before.iter()), 'INTERNET permission forbidden')
    return result


def preflight(cfg, out):
    need(cfg.get('schema') == 'hepta024.qualified-unsigned-inputs.v1' and cfg.get('status') == 'ready_for_host_build', 'unqualified package inputs')
    need(cfg.get('builder') == pin(Path(__file__).resolve()), 'builder pin differs')
    need(out.parent == OUTROOT and re.fullmatch(r'build-r[1-9][0-9]*', out.name) and not out.exists(), 'new isolated build directory required')
    freeze = json.loads(checked(cfg['parent_freeze']).read_text())
    need(cfg['parent_freeze']['path'] == str(OUTROOT / 'PARENT023-PACKAGE-INPUTS.json'), 'isolated parent freeze')
    need(freeze['pass'] is True and freeze['compiled_jar']['sha256'] == PARENT_JAR and freeze['apk']['sha256'] == PARENT_APK, 'parent023 identity differs')
    checked(freeze['compiled_jar']); checked(freeze['apk']); checked(freeze['source_manifest']); checked(freeze['manifest_source'])
    need(freeze['original_build_result']['sha256'] == 'd1869aaeb787ad3c1ce57176e512e89e94fc30f5691d9eb7c17a04228562a8e3', 'parent023 build identity')
    original_build = json.loads(checked(freeze['original_build_result']).read_text())
    need(original_build['pass'] is True and original_build['version_code'] == 568766023 and original_build['class_count'] == 2772, 'parent023 build mismatch')
    need(all(original_build[k] == freeze[k] for k in ('compiled_jar','apk','source_manifest')), 'parent023 source record differs')
    tc = json.loads(fixed(P18 / 'inputs-r3.json', INPUTS18).read_text())
    for ref in [*tc['pins'].values(), *tc['jdk_files'], *tc['dependencies']]:
        need(checked(ref).is_relative_to(ROOT / 'app-candidate013'), 'noncanonical toolchain')
    helper = load_module(fixed(P18 / 'build_candidate018-r2.py', '54c82cfa2753a8eb9462c66494f1bd530b5c6b409ed82359a32cf7290cf287cf'), 'package024_parent018')
    reader = load_module(checked(tc['support']['builder016']), 'package024_class_reader')
    closure = load_module(checked(tc['support']['synthetic_closure']), 'package024_accessor_closure')
    checked(tc['support']['json_abi_scanner']); checked(tc['support']['hia_checker'])
    jar = checked(cfg['compiled_jar'])
    need(pin(jar)['sha256'] == '745102c656071689ee2004f419e7e50b3183cfcffdbfe7a0ec20051110bdbc8a', 'reviewed navigation JAR mismatch')
    composition = json.loads(checked(cfg['composition']).read_text())
    need(composition.get('pass') is True and composition.get('jar') == pin(jar) and composition.get('parent') == freeze['compiled_jar'], 'unbound class composition')
    lineage = json.loads(checked(composition['source_lineage']).read_text())
    need(lineage['source_complete'] is False and lineage['missing_original_source_restored'] is False, 'source completeness changed')
    need({q['name'] for q in cfg['final_qualifications']} == QUALIFICATIONS and len(cfg['final_qualifications']) == 2, 'exact combined-JAR/consumer qualifications missing')
    for q in cfg['final_qualifications']:
        v = json.loads(checked(q['file']).read_text())
        need(q['pass_key'] == 'pass' and v.get('pass') is True, 'qualification failed: ' + q['name'])
        if q['name'] == 'actual_combined_jar':
            need(v['compiled_jar'] == pin(jar) and v['parent'] == freeze['compiled_jar'] and v['model316_included'] is False, 'actual combined JAR mismatch')
            expected = {'ctrip-new':105,'ctrip-legacy':84,'jd-form':162,'jd-readback':55}
            need(set(v['production_regressions']) == set(expected), 'regression family mismatch')
            for name,count in expected.items():
                case = v['production_regressions'][name]
                need(case['pass'] and case['check_count'] == count and case['production_classpath_uses_only_composed_jar'], 'actual combined production test mismatch')
                checked(case['report']); checked(case['argv'])
            checked(v['strict_abi']); checked(v['accessor_closure']); checked(v['ctrip_whole_class_inverse']); checked(v['ready_layout_proof'])
            need(v['navigation_cases'] == 64 and v['total_actual_new_jar_checks'] == 470
                 and v['original_main_methods_unchanged_except_navigation'] is True
                 and v['all_other_original_entries_byte_identical'] is True
                 and v['unchanged_original_classes'] == 2771 and v['added_classes'] == 1
                 and v['phone_operations'] == 0 and v['business_goal_verified'] is False,
                 'navigation-only production qualification differs')
            checked(v['navigation_method_inverse']); checked(v['navigation_regression'])
        else:
            need(v['checks'] == 53 and v['phone_operations'] == 0 and v['new_product_installed'] is False
                 and v['business_success'] is False and v['original_phone_records_modified'] is False
                 and v['exact_original_failure_preserved'] is True, 'future consumer qualification domain differs')
            derivation = json.loads(checked(cfg['consumer_derivation']).read_text())
            need(derivation['pass'] is True and derivation['builder'] == cfg['consumer_source']
                 and derivation['original_function_inverse_verified'] is True
                 and derivation['controller_ready_for_device_use'] is False
                 and derivation['requires_future_product_signed_binding_and_controller_chain'] is True, 'future consumer requires exact later signed product binding')
            checked(cfg['consumer_source']); checked(v['qualification_script'])
            need(v['source'] == [row['candidate'] for row in derivation['files']], 'qualified future consumer source differs')
            for row in derivation['files']: checked(row['parent']); checked(row['candidate']); checked(row['patch'])
    qualification = json.loads(checked(cfg['qualification']).read_text())
    need(qualification['pass'] is True and qualification['compiled_jar'] == pin(jar), 'isolated qualification binding')
    for component in composition['components']:
        for ref in component['source_files']: checked(ref)
    old, new = reader.zip_items(checked(freeze['compiled_jar'])), reader.zip_items(jar)
    need(len(old) == 2772 and set(old) <= set(new) and all(n.endswith('.class') for n in new), 'parent023 class removed or non-class added')
    delta = {n for n in new if n not in old or old[n] != new[n]}
    declared = json.loads(checked(composition['class_delta']).read_text())
    need(delta == {v['name'] for v in declared} and len(delta) == 2, 'exact two-class navigation delta required')
    for row in declared:
        need(sha(new[row['name']]) == row['sha256'], 'combined class differs')
        need(row['parent_sha256'] == (sha(old[row['name']]) if row['name'] in old else None), 'parent delta differs')
    abi = helper.strict_abi(old, new, reader.class_info)
    accessors = closure.verify(old, new, delta, [])
    need(accessors['pass'] is True, 'combined accessor closure failed')
    return freeze, tc, composition, reader, closure, abi, accessors, old, new, delta


def package(cfg, out, frozen, run, report):
    freeze, tc, composition, reader, closure, abi, accessors, old, new, delta = frozen
    tools = {k: checked(v) for k, v in tc['pins'].items()}
    deps = [checked(v) for v in tc['dependencies'] if Path(v['path']).name != 'json-20240303.jar']
    jar, parent_jar, parent_apk = checked(cfg['compiled_jar']), checked(freeze['compiled_jar']), checked(freeze['apk'])
    def json_gate(apk=None):
        label = 'json-abi-apk' if apk else 'json-abi-jar'
        dest = out / (label.upper() + '.json')
        argv = [sys.executable, '-I', '-B', checked(tc['support']['json_abi_scanner']),
                '--android-jar', tools['android_jar'], '--android-sha', pin(tools['android_jar'])['sha256'],
                '--jar', jar, '--jar-sha', pin(jar)['sha256'], '--baseline', parent_jar, '--baseline-sha', PARENT_JAR, '--report', dest, '--compact']
        if apk:
            argv += ['--apk', apk, '--apk-sha', pin(apk)['sha256']]
        run(label, argv)
        v = json.loads(dest.read_text())
        need(v['passed'] and v['candidate']['passed'] and (apk is None or v['apk']['passed']), 'Android JSON ABI failure')
        return pin(dest)
    save(out / 'STRICT-ABI-PRESERVATION.json', abi)
    save(out / 'SYNTHETIC-ACCESSOR-CLOSURE.json', accessors)
    report['json_abi_jar'] = json_gate()
    dex = out / 'dex'; dex.mkdir()
    argv = [tools['java'], '-Xmx768m', '-cp', tools['d8_jar'], 'com.android.tools.r8.D8', '--release', '--min-api', '30',
            '--lib', tools['android_jar'], '--output', dex]
    for dep in deps:
        argv += ['--classpath', dep]
    run('d8', [*argv, jar])
    need(sorted(p.name for p in dex.glob('*.dex')) == ['classes.dex'], 'unexpected application DEX partition')
    base = reader.zip_items(parent_apk)
    old_identity = json.loads(base['assets/hepta-build-identity.json'])
    need(old_identity['version_code'] == 568766023, 'parent APK identity differs')
    m = out / 'AndroidManifest.xml'
    with m.open('x', encoding='utf-8') as f:
        f.write(manifest(checked(freeze['manifest_source']).read_bytes()))
    resources = out / 'resources.apk'
    run('aapt-link', [tools['aapt2'], 'link', '-I', tools['android_jar'], '--manifest', m, '-o', resources, '--debug-mode', tools['base_resources']])
    linked = reader.zip_items(resources)
    need('AndroidManifest.xml' in linked and all(n == 'AndroidManifest.xml' or base.get(n) == raw for n, raw in linked.items()), 'resource changed outside manifest version')
    need(not any(n.upper().startswith('META-INF/') and n.upper().endswith(('.SF', '.RSA', '.DSA', '.EC', 'MANIFEST.MF')) for n in base), 'parent APK must be unsigned')
    payload = dict(base); payload.update(linked)
    payload['classes.dex'] = (dex / 'classes.dex').read_bytes()
    identity = dict(old_identity)
    identity.update({'version_code': VERSION_CODE, 'version_name': VERSION_NAME, 'source_mode': 'qualified024_original_owner_navigation_over_pinned023',
                     'build_configuration': dict(old_identity['build_configuration'], manifest_source_sha256=pin(m)['sha256'])})
    identity['parent023'] = {'freeze': pin(OUTROOT / 'PARENT023-PACKAGE-INPUTS.json'), 'apk': pin(parent_apk),
                             'compiled_jar': pin(parent_jar), 'identity_sha256': sha(base['assets/hepta-build-identity.json'])}
    identity['source_merge'] = {'schema': 'hepta024.reviewed-component-merge.v1', 'parent023_jar': pin(parent_jar),
        'changed_class_count': len(delta & set(old)), 'added_class_count': len(delta - set(old)),
        'preserved_original_class_count': len(set(old) - delta), 'source_restoration_claimed': False,
        'source_lineage': composition['source_lineage']}
    identity['incremental024'] = {'compiled_jar': pin(jar), 'composition': cfg['composition'], 'class_delta': composition['class_delta'],
        'source_lineage': composition['source_lineage'], 'final_qualifications': cfg['final_qualifications'],
        'native_and_model_payloads_byte_identical_to023': True, 'checkpoint_parameter_count': 4092,
        'npu_notes_business_available': True, 'default_business_provider': 'Adreno-GLES31',
        'provider_selection': 'original App runtime-settings transaction', 'automatic_fallback': False, 'phone_qualified': False}
    source_inputs = {v['path']: dict(v) for v in old_identity['source_inputs']}
    source_inputs['AndroidManifest.xml'] = {'path': 'AndroidManifest.xml', 'sha256': pin(m)['sha256']}
    source_owners = {}
    for component in composition['components']:
        for ref in component['source_files']:
            logical = re.search(r'/src/(org/.+\.java)$', ref['path'])
            name = ref.get('logical_path') or ('src/' + logical.group(1) if logical else None)
            if ref.get('role') == 'production-java' and component['name'] == 'jd_prepared_home':
                name = 'src/org/trillionnium/hepta/local/' + Path(ref['path']).name
            if name is not None:
                need(name not in source_owners, 'component Java source overlap: ' + name)
                source_inputs[name] = {'path': name, 'sha256': ref['sha256']}
                source_owners[name] = component['name']
    identity['source_inputs'] = [source_inputs[n] for n in sorted(source_inputs)]
    identity['incremental024_java_source_owners'] = source_owners
    identity['incremental024_source_files'] = {c['name']: c['source_files'] for c in composition['components']}
    payload['assets/hepta-build-identity.json'] = (json.dumps(identity, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n').encode()
    need(set(payload) == set(base) and {n for n in base if payload[n] != base[n]} == CHANGED_APK, 'undeclared APK entry change')
    need(payload['classes2.dex'] == base['classes2.dex'], 'dependency DEX changed')
    need(sha(payload['assets/hcsn/hcsn-razr-edit1.weights.bin']) == CHECKPOINT, 'checkpoint changed')
    preserved = {n: {'bytes': len(raw), 'sha256': sha(raw)} for n, raw in sorted(base.items()) if n not in CHANGED_APK}
    save(out / 'APK-PAYLOAD-PRESERVATION.json', {'pass': True, 'parent023': pin(parent_apk), 'entries': preserved})
    save(out / 'BUILD-IDENTITY.json', identity)
    parent_sources = json.loads(checked(freeze['source_manifest']).read_text())
    lineage_result = {'schema': 'hepta024.distributed-source-lineage.v1', 'parent023': freeze['source_manifest'],
        'parent_sources': parent_sources, 'components': composition['components'],
        'compiled_jar': pin(jar), 'source_complete': False, 'source_restoration_claimed': False}
    save(out / 'FINAL-SOURCE-MANIFEST-024.json', lineage_result)
    unaligned = out / 'unaligned-unsigned.apk'
    unsigned = out / ('hepta-local-' + VERSION_NAME + '-unsigned.apk')
    with zipfile.ZipFile(parent_apk) as z:
        need(all(i.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED) for i in z.infolist()), 'unsupported parent compression')
        stored = {i.filename for i in z.infolist() if i.compress_type == zipfile.ZIP_STORED}
    reader.write_zip(unaligned, payload, stored)
    run('zipalign', [tools['zipalign'], '-p', '-f', '4', unaligned, unsigned])
    run('alignment', [tools['zipalign'], '-c', '-p', '4', unsigned])
    run('badging', [tools['aapt2'], 'dump', 'badging', unsigned])
    badging = (out / 'badging.stdout').read_text()
    need("versionCode='568766024'" in badging and "versionName='" + VERSION_NAME + "'" in badging, 'compiled APK version differs')
    need('android.permission.INTERNET' not in badging, 'compiled INTERNET permission forbidden')
    rebuilt = reader.zip_items(unsigned)
    need(rebuilt == payload, 'aligned APK payload differs')
    hia_checker = load_module(checked(tc['support']['hia_checker']), 'package021_hia_checker')
    report['native_hia_apk'] = hia_checker.verify_apk(rebuilt)
    report['json_abi_apk'] = json_gate(unsigned)
    dex_result = closure.verify_apk(unsigned, accessors)
    need(dex_result['pass'] is True, 'APK DEX accessor closure failed')
    save(out / 'SYNTHETIC-ACCESSOR-DEX.json', dex_result)
    for ref in [cfg['compiled_jar'], cfg['composition'], freeze['apk'], freeze['compiled_jar'], *[q['file'] for q in cfg['final_qualifications']]]:
        checked(ref)
    for component in composition['components']:
        for ref in component['source_files']:
            checked(ref)
    report.update({'pass': True, 'apk': dict(pin(unsigned), signed=False), 'source_manifest': pin(out / 'FINAL-SOURCE-MANIFEST-024.json'),
        'class_count': len(new), 'class_delta_count': len(delta), 'strict_nonprivate_abi_exemptions': 0,
        'checkpoint_parameter_count': 4092, 'default_business_provider': 'Adreno-GLES31',
        'npu_notes_business_available': True, 'native_and_model_payloads_byte_identical_to023': True,
        'manifest_permissions_or_components_added': False, 'dependency_dex_preserved': True,
        'payload_changes': {n: {'parent_sha256': sha(base[n]), 'sha256': sha(payload[n]), 'bytes': len(payload[n])} for n in sorted(CHANGED_APK)}})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', type=Path, required=True)
    ap.add_argument('--inputs-sha256', required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--preflight', action='store_true')
    a = ap.parse_args()
    cfg = json.loads(fixed(a.inputs, a.inputs_sha256).read_text())
    frozen = preflight(cfg, a.out)
    if a.preflight:
        print(json.dumps({'pass': True, 'phase': 'preflight', 'phone_calls': 0, 'signed': False, 'compiled_jar': cfg['compiled_jar']}))
        return 0
    a.out.mkdir(mode=0o700)
    (a.out / 'compiler-tmp').mkdir()
    env = dict(os.environ, TMPDIR=str(a.out / 'compiler-tmp'), PYTHONDONTWRITEBYTECODE='1')
    report = {'schema': 'hepta024.qualified-jar-unsigned-build.v1', 'pass': False, 'version_code': VERSION_CODE,
        'version_name': VERSION_NAME, 'builder': pin(Path(__file__).resolve()), 'inputs': pin(a.inputs),
        'compiled_jar': cfg['compiled_jar'], 'parent_freeze': cfg['parent_freeze'],
        'parent_apk': frozen[0]['apk'], 'composition': cfg['composition'], 'final_qualifications': cfg['final_qualifications'],
        'qualification': cfg['qualification'], 'consumer_source': cfg['consumer_source'], 'source_restoration_claimed': False, 'signed': False, 'installed': False, 'phone_calls': 0,
        'business_phone_qualified': False, 'commands': []}
    def run(label, argv):
        argv = list(map(str, argv))
        save(a.out / (label + '.ARGV.json'), argv)
        begin = time.monotonic()
        with (a.out / (label + '.stdout')).open('xb') as so, (a.out / (label + '.stderr')).open('xb') as se:
            p = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=so, stderr=se, timeout=180, env=env)
        row = {'label': label, 'returncode': p.returncode, 'seconds': time.monotonic() - begin}
        report['commands'].append(row)
        print(json.dumps(row), flush=True)
        need(p.returncode == 0, label + ': ' + (a.out / (label + '.stderr')).read_text(errors='replace')[-6000:])
    try:
        package(cfg, a.out, frozen, run, report)
    except BaseException as e:
        report.update({'error': repr(e), 'traceback': traceback.format_exc()})
    save(a.out / 'BUILD-RESULT.json', report)
    print(json.dumps({'pass': report['pass'], 'result': pin(a.out / 'BUILD-RESULT.json')}), flush=True)
    return 0 if report['pass'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
