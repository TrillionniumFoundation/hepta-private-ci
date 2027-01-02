"""Pure HOST migration of the two actual 034 business routes to a verified 035.

Only a completed, pinned 035 proof supplied by prepare_business035 is accepted.
All original transport, input, virtual display, and business consumers remain.
"""
import ast
import copy
import hashlib
import json
import os
import re
import stat
import types
from pathlib import Path

ROOT = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
PARENT = ROOT / 'controller-business034-r1'
FACTORY = ROOT / 'controller-source-r1/factory034.py'
FACTORY_SHA = 'fdf58357be253f41651ce60412901b883d815bf6b68024cf59bfa0240c6184d6'
OLD_APK = 'd44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f'
SCOPE = 'ACTUAL034_FRAMEWORK_WINDOW_AND_PRE_NATIVE_HCSN_RECOVERY'
DRIVER_PINS = {
    'notes-r1': (433313, '2fab1ed197ecdaec174f2a2216d4f31c34c28ffe3fb21f13675e03134aca4cc2'),
    'ctrip-r1': (436251, '593e38809c02cce6583448440062d6f0d92e6f8ad5223c15384cb249db0928ec')}
RESULT_PINS = {
    'notes-r1': (27853, '689a44b30bfd987d7fd960069e1c75ffcb87f365384fc3fc9e6889177e44a6e4'),
    'ctrip-r1': (28333, '4b1ae874ed45ab1e3d2ce20452c275231e7ed4ed72cafff6021617107e27c76d')}
RENAMES = {name: name.replace('034', '035') for name in (
    'htp316_controller_support034_functional.py', 'ordinary_activation_consumer034_functional.py',
    'ordinary_start_refusal034_functional.py', 'edit1gpu034_functional_scope.py')}


def need(ok, why):
    if not ok:
        raise RuntimeError('BUSINESS035_' + why)


def enc(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(raw):
    return {'bytes': len(raw), 'sha256': sha(raw)}


def read(path):
    before = path.lstat()
    need(path.is_absolute() and path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and before.st_size <= 8 * 1024 * 1024, 'regular bounded input')
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')), 'stable input')
    return raw


def ref(path):
    return {'path': str(path), **pin(read(path))}


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    need(read(path) == raw, 'written bytes')
    return ref(path)


def replace_function(source, name, replacement):
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name]
    need(len(nodes) == 1, 'single function ' + name)
    node = nodes[0]
    lines = source.splitlines(True)
    lines[node.lineno - 1:node.end_lineno] = [replacement.strip('\n') + '\n']
    return ''.join(lines)


def successor_validator(f, proof):
    text = f.FUNCTIONAL_SUCCESSOR_VALIDATOR
    replacements = {
        'hepta.034-functional-native-inheritance.v1': 'hepta.035-functional-native-inheritance.v1',
        'hepta.functional034.readonly-successor-proof.v1': 'hepta.functional035.readonly-successor-proof.v1',
        'FUNCTIONAL_SELECTED_HISTORY_SCOPE_AND_HIA_OWNER': SCOPE,
        "{'bytes': 110240416, 'sha256': '" + OLD_APK + "'}": repr(proof['product']['apk']),
        '__PROOF_SHA__': sha(enc(proof))}
    for old, new in replacements.items():
        need(text.count(old) == 1, 'one successor identity replacement ' + old)
        text = text.replace(old, new, 1)
    extra = "    need(proof['parent_product']==" + repr(proof['parent_product']) + ", 'ACTUAL034_PARENT_PRODUCT')\n"
    marker = "    def short_ref(ref):\n"
    need(text.count(marker) == 1, 'successor helper boundary')
    text = text.replace(marker, extra + marker, 1)
    compile(text, '<035-successor-validator>', 'exec')
    return text


def canonical_binding(old, proof):
    need(proof['schema'] == 'hepta.functional035.readonly-successor-proof.v1' and proof['passed'] is True,
         'actual signed proof')
    need(proof['product']['version_code'] == 568766035
         and proof['product']['version_name'] == '0.568766035.0-hcsn-local-bg'
         and proof['functional_scope']['scope'] == SCOPE
         and proof['parent_product'] == old['product']
         and old['product']['apk']['sha256'] == OLD_APK, 'direct actual034 parent')
    need(proof['phone_operations'] == 0 and proof['new_signer_invocations'] == 0
         and proof['new_semantic_inspector_invocations'] == 0 and proof['current_phone_idle_verified'] is False,
         'HOST proof is not phone qualification')
    value = copy.deepcopy(old)
    value['schema'] = 'hepta.035-functional-controller-product-binding.v1'
    value['product'] = copy.deepcopy(proof['product'])
    value['controller_protocol'] = old['controller_protocol'].replace('034', '035')
    value['deployment']['apk_sha256'] = proof['product']['apk']['sha256']
    evidence = value['build_evidence']
    short = lambda row: {k: row[k] for k in ('bytes', 'sha256')}
    evidence['unsigned_build_result'] = short(proof['actual_refs']['build_result'])
    evidence['unsigned_build_complete'] = short(proof['actual_refs']['build_complete'])
    evidence['build_identity'] = short(proof['build_identity_pin'])
    evidence['signed_apk_payloads'] = evidence['unsigned_apk_payloads'] = short(proof['payload_manifest_pin'])
    verification = proof['signature_verification']
    value['signature_verification'] = {k: copy.deepcopy(verification[k]) for k in
                                       ('stdout', 'stderr', 'exit_code', 'timed_out', 'apk_sha256')}
    value['signature_verification']['tool'] = short(verification['tool'])
    value['functional_successor']['schema'] = 'hepta.035-functional-native-inheritance.v1'
    value['functional_successor']['proof'] = copy.deepcopy(proof)
    for key in ('model_payloads', 'source_requirements', 'controller_evidence_route'):
        need(value[key] == old[key], 'original native ABI and route ' + key)
    unchanged = copy.deepcopy(value)
    for key in ('schema', 'product', 'controller_protocol', 'signature_verification', 'functional_successor'):
        unchanged[key] = copy.deepcopy(old[key])
    unchanged['deployment']['apk_sha256'] = old['deployment']['apk_sha256']
    for key in ('unsigned_build_result', 'unsigned_build_complete', 'build_identity',
                'signed_apk_payloads', 'unsigned_apk_payloads'):
        unchanged['build_evidence'][key] = copy.deepcopy(old['build_evidence'][key])
    need(unchanged == old, 'only product and proof binding changed')
    return value


def prepare_routes(proof, proof_ref, output):
    need(output.is_absolute() and output.resolve() == output and not output.exists(), 'fresh route tree')
    raw = read(FACTORY)
    need(sha(raw) == FACTORY_SHA, 'original AST helpers')
    f = types.ModuleType('business035_original_ast_helpers')
    f.__file__ = str(FACTORY)
    exec(compile(raw, str(FACTORY), 'exec'), f.__dict__)
    new_apk = proof['product']['apk']['sha256']
    need(re.fullmatch('[0-9a-f]{64}', new_apk) and new_apk != OLD_APK, 'real distinct signed035 APK')
    def target(text):
        return text.replace('568766034', '568766035').replace(OLD_APK, new_apk)
    def normalize(text):
        text = text.replace('568766035', '568766034').replace(new_apk, OLD_APK)
        for old, new in RENAMES.items():
            text = text.replace(repr(new), repr(old))
        return text
    prepared = []
    for route in ('notes-r1', 'ctrip-r1'):
        leaf = route.split('-')[0]
        parent = PARENT / route
        dest = output / route
        oldname = 'ordinary_task_driver034_' + leaf + '_wireless.py'
        newname = oldname.replace('034', '035')
        result_raw = read(parent / 'RESULT.json')
        need((len(result_raw), sha(result_raw)) == RESULT_PINS[route], 'actual034 source manifest')
        manifest = json.loads(result_raw)
        need(manifest['passed'] is True and manifest['controller_executed'] is False
             and manifest['native_model_or_abi_changed'] is False, 'original migration completed')
        files = {}
        original_refs = [ref(parent / 'RESULT.json')]
        for row in manifest['files']:
            path = Path(row['path'])
            relative = path.relative_to(parent)
            need('sessions' not in relative.parts and '__pycache__' not in relative.parts
                 and all(not part.startswith('entry-') for part in relative.parts)
                 and (relative.parts[0] in ('controller', 'deps') or str(relative) == 'PRODUCT-BINDING.json'),
                 'only recorded original source and payload closure')
            data = read(path)
            need(ref(path) == row and str(relative) not in files, 'recorded original source pin')
            files[str(relative)] = data
            original_refs.append(row)
        driver = files['controller/' + oldname]
        need((len(driver), sha(driver)) == DRIVER_PINS[route], 'actual034 business driver')
        oldbinding = json.loads(files['PRODUCT-BINDING.json'])
        need(f.literal(driver, 'HTP316_BUILD_BINDING') == oldbinding
             and sha(enc(oldbinding)) == f.literal(driver, 'HTP316_BUILD_BINDING_SHA256'), 'original complete binding')
        binding = canonical_binding(oldbinding, proof)
        binding_sha = sha(enc(binding))
        outputs = dict(files)
        outputs['PRODUCT-BINDING.json'] = enc(binding)
        method_audits = {}
        changed_files = []
        companions = {}
        for name, newname_companion in RENAMES.items():
            before = files['controller/' + name]
            text = target(before.decode())
            if name.startswith('htp316_controller_support'):
                for key, value in {'PROTOCOL': binding['controller_protocol'], 'BINDING_SCHEMA': binding['schema'],
                                   'VERSION_CODE': 568766035, 'VERSION_NAME': proof['product']['version_name']}.items():
                    text = f.constant(text, key, value)
                text = replace_function(text, 'require_functional_successor', successor_validator(f, proof))
            elif name.startswith('ordinary_start_refusal'):
                text = f.constant(text, 'PROTOCOL', f.literal(before, 'PROTOCOL').replace('034', '035'))
            elif name.startswith('edit1gpu'):
                for key in ('PROTOCOL', 'ROUTE', 'START_PROTOCOL'):
                    text = f.constant(text, key, f.literal(before, key).replace('034', '035'))
                text = f.constant(text, 'PRODUCT_SOURCE_SHA', binding_sha)
            after = text.encode()
            oldfunc, newfunc = f.functions(before), f.functions(after)
            need(set(oldfunc) == set(newfunc), 'companion function inventory')
            changed = [key for key in oldfunc if oldfunc[key] != newfunc[key]]
            for key in changed:
                need(name.startswith('htp316_controller_support') and key == 'require_functional_successor'
                     or normalize(newfunc[key]) == oldfunc[key], 'identity-only companion function ' + name + ':' + key)
            method_audits[name] = {'functions': len(oldfunc), 'changed_functions': changed,
                                   'unchanged_functions': len(oldfunc) - len(changed)}
            del outputs['controller/' + name]
            outputs['controller/' + newname_companion] = after
            companions[name] = after
            changed_files.append({'old': name, 'new': newname_companion, 'before': pin(before), 'after': pin(after)})
        preparation = 'controller/ordinary_htp316_start_preparation.py'
        before = files[preparation]
        after = target(before.decode()).encode()
        need(f.functions(before) == f.functions(after), 'start preparation functions unchanged')
        outputs[preparation] = after
        changed_files.append({'old': preparation, 'new': preparation, 'before': pin(before), 'after': pin(after)})
        text = target(driver.decode())
        for old, new in RENAMES.items():
            text = text.replace(repr(old), repr(new))
        guard = f.literal(driver, '_PRECREATE_BUSY_GUARD')
        guard['path'] = str(dest / 'controller/deps/admission/CURRENT_DOMAIN_GUARD.py')
        values = {
            'CONTROLLER_PROTOCOL': f.literal(driver, 'CONTROLLER_PROTOCOL').replace('034', '035'),
            'CONTROLLER_EVIDENCE_ROUTE': f.literal(driver, 'CONTROLLER_EVIDENCE_ROUTE').replace('034', '035'),
            'WIRELESS_DOMAIN': f.literal(driver, 'WIRELESS_DOMAIN').replace('034', '035'),
            'HTP316_BUILD_BINDING': binding, 'HTP316_BUILD_BINDING_SHA256': binding_sha,
            'HTP316_PRODUCT_BINDING': {'version_code': 568766035, 'version_name': proof['product']['version_name'], 'apk_sha256': new_apk},
            'HTP316_SUPPORT_PIN': pin(companions['htp316_controller_support034_functional.py']),
            'ACTIVATION_CONSUMER_SHA': sha(companions['ordinary_activation_consumer034_functional.py']),
            'START_REFUSAL_PIN': pin(companions['ordinary_start_refusal034_functional.py']),
            'HTP316_START_PREPARATION_PIN': pin(after), '_PRECREATE_BUSY_GUARD': guard}
        if route == 'ctrip-r1':
            values['EDIT1GPU_SCOPE_PIN'] = pin(companions['edit1gpu034_functional_scope.py'])
        for key, value in values.items():
            text = f.constant(text, key, value)
        after_driver = text.encode()
        oldfunc, newfunc = f.functions(driver), f.functions(after_driver)
        need(set(oldfunc) == set(newfunc), 'driver function inventory')
        changed = [key for key in oldfunc if oldfunc[key] != newfunc[key]]
        for key in changed:
            need(normalize(newfunc[key]) == oldfunc[key], 'identity-only driver function ' + key)
        critical = ['Phone.allow', 'Phone.wire', 'Phone.original_wire032', 'Phone.command', 'Phone.installed',
                    'Phone.lock_check', 'physical', 'create', 'release', 'tap', 'load_protocol',
                    'operation_lock_identity', 'acquire_operation_lock', 'operation_lock_deadline', 'collect_general_observation',
                    'require_instrumentation_cleanup_known']
        for key in critical:
            need(oldfunc[key] == newfunc[key], 'original critical guard ' + key)
        for key in ('MODULE_PINS', 'HTP316_PAYLOAD_PINS'):
            need(f.literal(after_driver, key) == f.literal(driver, key), 'unchanged original ' + key)
        need(outputs['controller/fixed_wireless_transport032.py'] == files['controller/fixed_wireless_transport032.py'], 'original fixed wireless transport')
        for name in files:
            if name.startswith(('controller/htp316/', 'controller/protocol/', 'deps/htp316/')):
                need(outputs[name] == files[name], 'original workflow, input protocol, and model ABI')
        del outputs['controller/' + oldname]
        outputs['controller/' + newname] = after_driver
        support = f.module(companions['htp316_controller_support034_functional.py'],
                           dest / 'controller' / RENAMES['htp316_controller_support034_functional.py'], 'business035_' + leaf + '_support')
        support.binding(binding, binding_sha)
        for name, data in outputs.items():
            if name.endswith('.py'):
                compile(data, name, 'exec')
        audit = {'schema': 'hepta.035.actual-business-route-preservation.v1', 'passed': True, 'route': route,
            'parent_driver': {'path': str(parent / 'controller' / oldname), **pin(driver)},
            'driver_functions': len(oldfunc), 'identity_only_changed_driver_functions': changed,
            'unchanged_driver_functions': len(oldfunc) - len(changed), 'exact_original_ui_guard_functions': critical,
            'companion_methods': method_audits, 'changed_files': changed_files,
            'native_model_payloads_unchanged': True, 'notes_htp316_workflow_unchanged': True,
            'fixed_wireless_transport_unchanged': True, 'transport_cohort_pins_unchanged': True,
            'ctrip_preparation_cap_preserved': True, 'phone_operations': 0, 'controller_executed': False,
            'old_sessions_copied': False, 'business_success_claimed': False}
        prepared.append((route, newname, outputs, audit, original_refs))
    for _, _, _, _, originals in prepared:
        for row in originals:
            need(ref(Path(row['path'])) == row, 'source changed before publication')
    output.mkdir(mode=0o700)
    receipts = []
    for route, newname, outputs, audit, originals in prepared:
        dest = output / route
        dest.mkdir(mode=0o700)
        published = [put(dest / name, data) for name, data in sorted(outputs.items())]
        (dest / 'controller/sessions').mkdir(mode=0o700)
        audit_ref = put(dest / 'SOURCE-PRESERVATION.json', enc(audit))
        for row in originals:
            need(ref(Path(row['path'])) == row, 'source changed after publication')
        result = {'schema': 'hepta.035.actual-business-route-migration.v1', 'passed': True, 'route': route,
            'controller_entry': ref(dest / 'controller' / newname), 'binding': ref(dest / 'PRODUCT-BINDING.json'),
            'source_preservation': audit_ref, 'source': ref(Path(__file__).resolve()), 'actual035_proof': proof_ref,
            'original_inputs': originals, 'files': published, 'phone_operations': 0, 'controller_executed': False,
            'new_empty_sessions': str(dest / 'controller/sessions'), 'native_model_or_abi_changed': False,
            'business_success_claimed': False}
        result_ref = put(dest / 'RESULT.json', enc(result))
        receipts.append({'result': result_ref, 'entry': result['controller_entry'], 'binding': result['binding'], 'audit': audit_ref})
    return receipts
