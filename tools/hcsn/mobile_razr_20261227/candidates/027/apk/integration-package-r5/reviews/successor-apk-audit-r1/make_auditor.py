#!/usr/bin/env python3
"""Freeze an explicit successor of the independently completed r4 auditor."""
import argparse
import ast
import difflib
import hashlib
import json
from pathlib import Path

BASE_PIN = (22090, "6f8ffcba46abf56a0bea976639481d6ab244054b50d08edfdba4e16eeca7a845")
OLD_MANIFEST_PIN = (12298, "905a6b40961e24f033f76a058271b5b067230bf1375ae3b799b21bf29bf941af")
PREFIX = "tools/hcsn/mobile_razr_20261227/candidates/027/java/"
NEW_PATHS = {"source/org/trillionnium/hepta/background/PublicOwnGroupPhysicalFence.java",
             "source/org/trillionnium/hepta/local/LocalModelImport.java"}


def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest())


def literals(raw):
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                result[node.targets[0].id] = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                pass
    return result


def rows(value):
    output = {}
    for row in value:
        assert row['path'].startswith(PREFIX)
        name = row['path'][len(PREFIX):]
        assert name not in output and '..' not in name.split('/')
        output[name] = {key: row[key] for key in ('bytes', 'sha256')}
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ('manifest', 'old-manifest', 'java-recipe', 'packager', 'out'):
        parser.add_argument('--' + flag, type=Path, required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    base_path = here.parent / 'audit_unsigned_apk_actual_r1.py'
    base_raw = base_path.read_bytes()
    assert pin(base_raw) == BASE_PIN
    old_raw = args.old_manifest.read_bytes()
    assert pin(old_raw) == OLD_MANIFEST_PIN
    old = json.loads(old_raw)
    raw = {key: getattr(args, key.replace('-', '_')).read_bytes() for key in ('manifest', 'java-recipe', 'packager')}
    manifest = json.loads(raw['manifest'])
    assert args.manifest.name == 'APP-INTEGRATION-SOURCE-r8.json'
    assert manifest['schema'] == 'hepta.027-app-owner-integration-source.v8'
    production, old_production = rows(manifest['files']), rows(old['files'])
    assert len(production) == 23 and len(old_production) == 21
    assert set(production) - set(old_production) == NEW_PATHS
    assert all(production[name] == identity for name, identity in old_production.items())
    assert rows(manifest['build_tools']) == rows(old['build_tools'])
    recipe, package = literals(raw['java-recipe']), literals(raw['packager'])
    assert recipe['SOURCE_MANIFEST'] == package['SOURCE_MANIFEST'] == pin(raw['manifest'])
    assert package['OVERLAY_ENTRY'] == pin(raw['java-recipe'])
    assert package['NATIVE_ENTRY'] == (37407, '1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791')
    assert package['NATIVE_TARGET'] == 'aarch64-none-linux-android31' and package['MIN_ANDROID_API'] == 31
    assert package['STEM'] == '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'
    assert package['HEAD'] == '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'
    helper_path = here / 'successor_checks.py'
    helper_raw = helper_path.read_bytes()
    text = base_raw.decode()
    operations = []

    def replace(before, after, expected=1):
        nonlocal text
        assert text.count(before) == expected, (before, text.count(before), expected)
        text = text.replace(before, after)
        operations.append({'before': before, 'after': after, 'matches': expected})

    base_constants = literals(base_raw)
    for name in ('RESULT_PIN', 'JAVA_JAR_PIN', 'JAVA_RESULT_PIN'):
        replace(name + ' = ' + repr(base_constants[name]).replace("'", '"'), name + ' = None')
    replace('PACKAGER_PIN = ' + repr(base_constants['PACKAGER_PIN']).replace("'", '"'),
            'PACKAGER_PIN = ' + repr(pin(raw['packager'])))
    replace('JAVA_MANIFEST_PIN = ' + repr(base_constants['JAVA_MANIFEST_PIN']).replace("'", '"'),
            'JAVA_MANIFEST_PIN = ' + repr(pin(raw['manifest'])) + '\n'
            + 'JAVA_ENTRY_PIN = ' + repr(pin(raw['java-recipe'])) + '\n'
            + 'JAVA_MANIFEST_SCHEMA = ' + repr(manifest['schema']) + '\n'
            + 'EXPECTED_PRODUCTION_SOURCES = ' + repr(production) + '\n'
            + 'EXPECTED_BUILD_TOOLS = ' + repr(rows(manifest['build_tools'])))
    replace('Read the fixed actual unsigned 027 build and preserve private audit evidence.',
            'Audit the explicit Fence/import successor of the audited unsigned 027 build.')
    replace('def inspect(audit, result_path, report):', helper_raw.decode() + '\n\ndef inspect(audit, result_path, report):')
    replace('APP-INTEGRATION-SOURCE-r7.json', 'APP-INTEGRATION-SOURCE-r8.json', expected=3)
    replace('    old_classes, _ = audit.zip_index(parent["compiled_jar"]["path"], PARENT_JAR_PIN)',
            '    source_roots = verify_successor_java(audit, result, overlay, parse(source_raw), report)\n'
            '    old_classes, _ = audit.zip_index(parent["compiled_jar"]["path"], PARENT_JAR_PIN)')
    replace('    class_delta = captured["class_delta"]',
            '    verify_successor_class_inventory(audit, old_classes, new_classes, report)\n'
            '    verify_gate_coverage(captured, old_classes, new_classes, source_roots, result, report)\n'
            '    class_delta = captured["class_delta"]')
    replace('    need(changed == {r["name"] for r in class_delta["entries"]} and len(old_classes) == 2806 and len(new_classes) == 2828, "ACTUAL_JAR_DELTA")',
            '    need(len(class_delta["entries"]) == len({r["name"] for r in class_delta["entries"]})\n'
            '         and changed == {r["name"] for r in class_delta["entries"]}, "ACTUAL_JAR_DELTA")')
    replace('    with zipfile.ZipFile(apk_ref["path"]) as apk:\n',
            '    verify_unsigned_tail(audit, apk_ref, report)\n'
            '    with zipfile.ZipFile(apk_ref["path"]) as apk:\n'
            '        verify_actual_dex(apk, dg, report)\n')
    replace('def main():\n', 'def main():\n    global RESULT_PIN, JAVA_JAR_PIN, JAVA_RESULT_PIN\n')
    replace('    parser.add_argument("--result", required=True, type=Path)\n'
            '    parser.add_argument("--out", required=True, type=Path)\n'
            '    args = parser.parse_args()\n'
            '    result_path, out = args.result.absolute(), args.out.absolute()\n',
            '    parser.add_argument("--request", required=True, type=Path)\n'
            '    parser.add_argument("--request-sha256", required=True)\n'
            '    args = parser.parse_args()\n'
            '    request_path = args.request.absolute()\n'
            '    preflight = Audit(request_path.parent)\n'
            '    request_raw = preflight.raw(request_path, maximum=1048576)\n'
            '    request = request_value(request_raw, args.request_sha256)\n'
            '    result_path, out = Path(request["result"]["path"]), Path(request["out"])\n'
            '    RESULT_PIN = tuple(request["result"][k] for k in ("bytes", "sha256"))\n'
            '    JAVA_RESULT_PIN = tuple(request["java_result"][k] for k in ("bytes", "sha256"))\n'
            '    JAVA_JAR_PIN = tuple(request["java_jar"][k] for k in ("bytes", "sha256"))\n'
            '    need(out.resolve() == out and request_path != out and out not in request_path.parents, "AUDIT_REQUEST_OUTPUT_SEPARATION")\n'
            '    for key in ("result", "java_result", "java_jar", "previous_jar"):\n'
            '        protected = Path(request[key]["path"]).parent\n'
            '        need(out != protected and out not in protected.parents and protected not in out.parents, "AUDIT_INPUT_TREE_SEPARATION")\n')
    replace('    audit = Audit(out)\n', '    audit = Audit(out)\n    audit.request = request\n')
    replace('        audit.save("audit-source.py", source)\n',
            '        audit.save("audit-source.py", source)\n'
            '        audit.raw(request_path, (len(request_raw), args.request_sha256))\n'
            '        audit.save("AUDIT-REQUEST.private.json", request_raw, request_path)\n')
    raw_entry = text.encode()
    compile(raw_entry, 'audit_unsigned_apk_successor_r1.py', 'exec')
    final_constants = literals(raw_entry)
    for name in ('NATIVE_COMPLETE_PIN', 'NATIVE_RESULT_PIN', 'NATIVE_MANIFEST_PIN', 'NATIVE_SOURCE_PIN',
                 'JNI_PIN', 'STEM', 'HEAD', 'LEGACY', 'PARENT_JAR_PIN', 'PARENT_APK_PIN', 'COMMANDS'):
        assert final_constants[name] == base_constants[name]
    out = args.out.resolve()
    assert out.parent.is_dir() and not out.exists()
    out.mkdir(mode=0o700)
    (out / 'audit_unsigned_apk_successor_r1.py').write_bytes(raw_entry)
    (out / 'EXACT-SOURCE-DELTA.patch').write_text(''.join(difflib.unified_diff(base_raw.decode().splitlines(True),
        text.splitlines(True), fromfile='audit_unsigned_apk_actual_r1.py', tofile='audit_unsigned_apk_successor_r1.py')))
    report = {'schema': 'hepta.027-successor-auditor-generation.v1', 'source_generated': True,
              'actual_successor_audited': False, 'base': dict(zip(('bytes', 'sha256'), BASE_PIN)),
              'source': dict(zip(('bytes', 'sha256'), pin(raw_entry))),
              'inputs': {name: dict(zip(('bytes', 'sha256'), pin(value))) for name, value in raw.items()},
              'helper': dict(zip(('bytes', 'sha256'), pin(helper_raw))), 'operations': operations,
              'fixed_native_and_model_contract_preserved': True, 'only_two_new_source_families': sorted(NEW_PATHS),
              'source_generation_is_not_an_apk_or_phone_qualification': True}
    (out / 'GENERATION.json').write_text(json.dumps(report, sort_keys=True, indent=2) + '\n')
    print(json.dumps({'source_generated': True, 'out': str(out), 'entry': report['source']}))


if __name__ == '__main__':
    main()
