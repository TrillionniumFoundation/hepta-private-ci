"""Unbound template for read-only verification of a real signed 035 product.

The freezer supplies actual references only after the original signer completes.
This module does not sign, install, invoke an inspector, or contact the phone.
"""
import copy
import hashlib
import json
import re
import stat
import sys
import types
from pathlib import Path

EXPECTED = None
VERIFICATION = None
SOURCES = None
COMPLETIONS = None
SCOPE = 'ACTUAL034_FRAMEWORK_WINDOW_AND_PRE_NATIVE_HCSN_RECOVERY'
CERT = '202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5'
VERSION = 568766035
VERSION_NAME = '0.568766035.0-hcsn-local-bg'
REQUEST_KEYS = {'build_result', 'sign_result', 'signing_input', 'signed_apk'}


def need(ok, why):
    if not ok:
        raise RuntimeError('Functional035 successor: ' + why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(row):
    need(type(row) is dict and type(row.get('path')) is str
         and Path(row['path']).is_absolute() and type(row.get('bytes')) is int
         and row['bytes'] >= 0 and type(row.get('sha256')) is str
         and re.fullmatch('[0-9a-f]{64}', row['sha256']), 'complete file reference')
    return {k: row[k] for k in ('path', 'bytes', 'sha256')}


def read_pin(row, maximum=512 * 1024 * 1024):
    row = fingerprint(row)
    path = Path(row['path'])
    before = path.lstat()
    need(path.resolve(strict=True) == path and stat.S_ISREG(before.st_mode)
         and before.st_nlink == 1 and 0 <= before.st_size <= maximum, 'canonical bounded file')
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, k) == getattr(after, k) for k in
             ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns'))
         and len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'unchanged pinned file')
    return raw


def load_source(name):
    row = SOURCES[name]
    raw = read_pin(row, 8 * 1024 * 1024)
    module = types.ModuleType('actual035_readonly_' + name)
    module.__file__ = row['path']
    exec(compile(raw, row['path'], 'exec'), module.__dict__)
    need(read_pin(row) == raw, 'source changed')
    return module


class OriginalCommandReplay:
    """Read the original five command outputs after exact argv and pin checks."""
    def __init__(self, inputs, qualification):
        self.inputs = inputs
        self.root = Path(VERIFICATION['path']).parent
        self.rows = qualification['commands']
        self.next = 0
        need([r['name'] for r in self.rows] == [
            'compile-semantic-inspector', 'inspect-actual034', 'inspect-actual035',
            'actual-parent-manifest', 'actual-candidate-manifest'], 'five original verifier commands')

    def command(self, name, argv):
        need(self.next < len(self.rows), 'unexpected replay command')
        row = self.rows[self.next]
        need(row['name'] == name and row['argv'] == [str(x) for x in argv]
             and row['returncode'] == 0 and row['timed_out'] is False,
             'original verifier command binding: ' + name)
        values = {}
        for stream in ('stdout', 'stderr'):
            need(row[stream]['path'] == str(self.root / 'commands' / (name + '.' + stream)),
                 'original command stream path')
            values[stream] = self.inputs.read(row[stream], 16 * 1024 * 1024)
        self.next += 1
        return values['stdout']


def replay_independent_verifier(p, inputs, v, f, b, qualification):
    """Recompute original artifact checks without making a new verification run.

    The source verifier's inspect_methods seam is replaced only with a reader of
    its already completed, fixed command records. All five argv, raw output pins,
    class identities, method bytes, and resulting METHOD-DELTA bytes are checked.
    The resulting dictionary describes the original run, not a new inspection.
    """
    replay = OriginalCommandReplay(inputs, qualification)

    def observed_methods(p, inputs, run, f, b):
        inputs.read({'path': str(v.INSPECTOR), 'sha256': v.INSPECTOR_SHA})
        exports = []
        for name in ('jdk.internal.org.objectweb.asm', 'jdk.internal.org.objectweb.asm.tree',
                     'jdk.internal.org.objectweb.asm.util'):
            exports += ['--add-exports', 'java.base/' + name + '=ALL-UNNAMED']
        out = run.root / 'inspector-classes'
        need(out.is_dir() and out.resolve(strict=True) == out, 'original inspector output directory')
        java = f['tools']['java']
        run.command('compile-semantic-inspector', [java, '-m', 'jdk.compiler/com.sun.tools.javac.Main',
                    *exports, '-d', out, v.INSPECTOR])
        before = run.command('inspect-actual034', [java, *exports, '-cp', out, 'LifecycleBytecodeAudit035',
                             f['parent']['compiled_jar']['path'], 'before'])
        after = run.command('inspect-actual035', [java, *exports, '-cp', out, 'LifecycleBytecodeAudit035',
                            b['compiled_jar']['path'], 'after'])
        candidate = p.zip_items(inputs.read(b['compiled_jar'], 32 * 1024 * 1024))
        audit = v.q.qualify_methods(before, after, f['classes'], candidate)
        need(inputs.read(b['functional_method_proof']) == p.encoded(audit), 'original method proof replay')
        audit.update(parent=v.q.ref(f['parent']['compiled_jar']), candidate=v.q.ref(b['compiled_jar']),
                     inspector=v.q.ref(p.file_id(v.INSPECTOR)))
        expected = run.root / 'METHOD-DELTA.json'
        need(qualification['method_delta']['path'] == str(expected)
             and inputs.read(qualification['method_delta']) == p.encoded(audit), 'original method delta bytes')
        return expected

    original = v.inspect_methods
    replayed = {'build_result': EXPECTED['build_result']}
    try:
        v.inspect_methods = observed_methods
        v.artifacts(p, inputs, replay, f, b, replayed)
    finally:
        v.inspect_methods = original
    need(replay.next == len(replay.rows), 'complete original verifier replay')
    need(all(k in qualification and type(qualification[k]) is type(value)
             and qualification[k] == value for k, value in replayed.items()),
         'original qualification fields equal complete replay')
    return replayed


def verify_actual035(request):
    need(not sys.flags.optimize, 'assertions enabled')
    need(type(EXPECTED) is dict and set(EXPECTED) == REQUEST_KEYS
         and type(VERIFICATION) is dict and type(SOURCES) is dict
         and set(SOURCES) == {'contract', 'packager', 'verifier', 'signer'}
         and type(COMPLETIONS) is dict and set(COMPLETIONS) == {'build_complete', 'verification_complete'},
         'actual signed references have not been frozen')
    need(type(request) is dict and set(request) == REQUEST_KEYS, 'exact four actual refs')
    for name, row in EXPECTED.items():
        need(fingerprint(request[name]) == row, 'unexpected actual ref ' + name)
    q = load_source('contract')
    v = load_source('verifier')
    need(q.VERSION == VERSION and q.VERSION_NAME == VERSION_NAME and q.SCOPE == SCOPE
         and str(v.contract_path) == SOURCES['contract']['path']
         and v.CONTRACT_SHA == SOURCES['contract']['sha256']
         and v.PACKAGER_SHA == SOURCES['packager']['sha256'], 'fixed 035 implementation scope')
    p = q.load(q.BUILDER027, q.BUILDER027_SHA, 'original027_support035_readonly')
    inputs = p.Inputs()
    for row in SOURCES.values():
        inputs.check(row)
    gate_ref = fingerprint(p.file_id(Path(__file__).resolve()))
    inputs.check(gate_ref)
    raw = {k: inputs.read(row, 512 * 1024 * 1024) for k, row in EXPECTED.items()}
    b, s, cfg = (p.parse(raw[k]) for k in ('build_result', 'sign_result', 'signing_input'))
    qualification = p.parse(inputs.read(VERIFICATION))
    need(b['schema'] == 'hepta035.actual034-functional-successor-build.v1' and b['passed'] is True
         and b['version_code'] == VERSION and b['version_name'] == VERSION_NAME and b['package_scope'] == SCOPE
         and b['unsigned_apk_built'] is True and b['signed'] is False and b['installed'] is False
         and b['phone_operations'] == 0, 'actual completed unsigned 035 build')
    need(fingerprint(b['builder']) == SOURCES['packager'] and fingerprint(b['input_contract']) == SOURCES['contract'],
         'build source linkage')
    need(qualification['schema'] == 'hepta035.actual034-independent-verification.v1'
         and qualification['passed'] is True and qualification['build_result'] == EXPECTED['build_result']
         and qualification['candidate_apk'] == fingerprint(b['apk'])
         and qualification['candidate_jar'] == fingerprint(b['compiled_jar'])
         and qualification['verifier'] == SOURCES['verifier'] and qualification['package_scope'] == SCOPE
         and qualification['version_code'] == VERSION and qualification['phone_operations'] == 0,
         'actual independent verification linkage')
    for obj in (b, qualification):
        for key in ('business_phone_qualified', 'source_restoration_claimed', 'general_foundation_completion_claimed',
                    'new_model_capability_claimed'):
            need(obj[key] is False, 'HOST scope ' + key)
    for row in b['observed_inputs'] + qualification['observed_inputs']:
        inputs.check(row)
    f = q.preflight(p, inputs)
    need(inputs.read(b['functional_delivery']) == p.encoded(f['delivery'])
         and fingerprint(b['functional_host_regression']) == fingerprint(p.file_id(q.COMPOSITION)),
         'exact qualified combined delivery')
    streams = v.check_commands(p, inputs, f, b)
    need(q.normalize_manifest_tree(streams['manifest-parent-tree'])
         == q.normalize_manifest_tree(streams['manifest-candidate-tree']), 'recorded manifest versions only')
    replay_independent_verifier(p, inputs, v, f, b, qualification)
    unsigned = p.zip_items(inputs.read(b['apk'], 512 * 1024 * 1024))
    identity_raw = unsigned['assets/hepta-build-identity.json']
    need(cfg['schema'] == 'hepta.hcsn035.functional-android-signing-input.v1'
         and cfg['version_code'] == VERSION and cfg['version_name'] == VERSION_NAME
         and cfg['application_id'] == 'org.trillionnium.hepta.local' and cfg['certificate_sha256'] == CERT
         and cfg['qualification_ready'] is True and cfg['package_scope'] == SCOPE
         and cfg['unsigned_apk'] == fingerprint(b['apk'])
         and cfg['evidence']['functional_verification'] == VERIFICATION, 'signing input linkage')
    for row in cfg['evidence'].values():
        inputs.check(row)
    for row in cfg['tools'].values():
        inputs.check(row)
    need(cfg['evidence']['signer_source'] == SOURCES['signer'], 'original signer source')
    need(s['schema'] == 'hepta.hcsn035.functional-signed-apk.v1' and s['passed'] is True and s['signed'] is True
         and s['signer_invocations'] == 1 and s['automatic_retry'] is False and s['phone_operations'] == 0
         and s['credential_values_exported'] is False and s['source_recipe_executed'] is False
         and s['original_payload_unchanged'] is True and s['no_internet_permission'] is True
         and s['business_phone_qualified'] is False and s['certificate_sha256'] == CERT
         and s['input_sha256'] == EXPECTED['signing_input']['sha256'] and s['package_scope'] == SCOPE
         and s['functional_verification'] == VERIFICATION and s['actual_signed_apk'] == EXPECTED['signed_apk'],
         'one original completed signature')
    labels = ['unsigned-alignment', 'unsigned-badging', 'unsigned-permissions', 'key-certificate',
              'sign-once', 'signed-certificate', 'signed-alignment']
    need([c['label'] for c in s['commands']] == labels
         and all(c['returncode'] == 0 and c['network_disabled'] is True
                 and c['credential_values_exported'] is False for c in s['commands']), 'signature command cohort')
    signed = p.zip_items(raw['signed_apk'])
    signature_member = q.q034.original.signature_member
    need(any(signature_member(n) for n in signed)
         and {n: value for n, value in signed.items() if not signature_member(n)} == unsigned,
         'actual signed payload equality')
    pm = fingerprint(cfg['payload_manifest'])
    payload = {n: p.pin(value) for n, value in unsigned.items()}
    need(p.parse(inputs.read(pm)) == payload == qualification['payload_manifest'], 'actual payload manifest')
    bc = p.parse(inputs.read(COMPLETIONS['build_complete']))
    vc = p.parse(inputs.read(COMPLETIONS['verification_complete']))
    need(bc['passed'] is True and fingerprint(bc['result']) == EXPECTED['build_result']
         and fingerprint(bc['apk']) == fingerprint(b['apk']), 'actual build completion')
    need(vc['passed'] is True and fingerprint(vc['report']) == VERIFICATION
         and vc['candidate_apk'] == fingerprint(b['apk']), 'actual verification completion')
    inputs.recheck()
    count_keys = ('unchanged_existing_methods', 'modified_existing_methods', 'added_methods',
                  'new_class_method_count', 'added_methods_existing_classes', 'removed_private_static_migrated_signatures',
                  'public_or_protected_methods_removed', 'changed_class_entries', 'added_class_entries',
                  'unchanged_class_entries', 'candidate_class_count', 'unchanged_apk_payloads', 'candidate_apk_payload_count')
    return {'schema': 'hepta.functional035.readonly-successor-proof.v1', 'passed': True,
        'product': {'package': 'org.trillionnium.hepta.local', 'version_code': VERSION,
                    'version_name': VERSION_NAME, 'apk': p.pin(raw['signed_apk'])},
        'parent_product': copy.deepcopy(f['parent_proof']['product']),
        'actual_refs': {**EXPECTED, 'functional_verification': VERIFICATION},
        'completion_refs': copy.deepcopy(COMPLETIONS), 'unsigned_apk_ref': fingerprint(b['apk']),
        'build_identity_pin': {'entry': 'assets/hepta-build-identity.json', **p.pin(identity_raw)},
        'payload_manifest_pin': pm,
        'functional_scope': {'scope': SCOPE, 'changed_classes': sorted(q.TARGETS), 'added_classes': sorted(q.ADDED),
            **{k: qualification[k] for k in count_keys}, 'main_original_methods_preserved': True,
            'prepared_input_overlays_preserved': True, 'prepared_input_overlay_count': 8,
            'strict_abi_or_accessor_exemptions': 0, 'business_phone_qualified': False,
            'model_weights_and_native_payloads_unchanged': True, 'original034_hia_class_bytes_preserved': True,
            'old_phone_owner_resolved': False},
        'source_refs': copy.deepcopy(SOURCES), 'verification_source': gate_ref,
        'phone_operations': 0, 'controller_created': False, 'new_signer_invocations': 0,
        'new_semantic_inspector_invocations': 0, 'private_key_or_credential_files_read': False,
        'current_phone_idle_verified': False, 'installer_original_live_idle_guards_required': True,
        'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation': True,
        'all_observed_inputs_unchanged': True}
