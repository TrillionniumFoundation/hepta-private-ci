"""HOST-only admission of actual032 installation and the original recovery.

A signed032 APK is a prepared artifact. Missing installation or recovery evidence
remains pending and cannot create a Phone or dispatch an installation/inference.
"""
from pathlib import Path
import sys, types
from operator_common import checked, need
from recovery_protocol import decode
from wireless_transport import validate_transport, SERIAL, BOOT

ROOT = Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1')
MAIN030 = 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'
MAIN032 = '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'
INSTALL_RESULT = {
    'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/install-functional032-r1/RESULT.json',
    'bytes': 207423, 'sha256': 'acafe974f91587f92654cf65a064f5d01cb861e15692cfcfd6e5608bb98a5293'}
SIGNED032 = {
    'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/hepta-local-0.568766032.0-hcsn-local-bg.apk',
    'bytes': 110232224, 'sha256': MAIN032}
SIGN032 = {
    'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/RESULT.json',
    'bytes': 4178, 'sha256': '325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc'}
# These unchanged030 files are reused only for their read-only census/parsers.
OBSERVER = {
    'path': '/home/qq/hepta-razr-d1b5e200-controller030-r1/runtime/controller/ordinary_task_driver030_functional.py',
    'bytes': 440965, 'sha256': 'f0908b2c87b9ddabfbea2fe6d8770fb5c77d26dfa84dfad0ae987ae25e65c845'}
GUARD = {
    'path': '/home/qq/hepta-razr-d1b5e200-controller030-r1/runtime/controller/deps/admission/CURRENT_DOMAIN_GUARD.py',
    'bytes': 29368, 'sha256': 'fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502'}
RECOVERY_ROOT = Path('/home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1/continuation-r4')
RECOVERY_CONSUMER = {
    'path': str(RECOVERY_ROOT / 'calculator030_emergency_continuation_r4.py'),
    'bytes': 40974, 'sha256': '4148f7c4072e29e764593f320d8fc9ce1d8e12dae5c06ebba2aeef6b8c67f4a6'}
RECOVERY_RESULT = {
    'path': str(RECOVERY_ROOT / 'ARCHIVE-RESULT.json'),
    'bytes': 55979, 'sha256': '1c0ac8c7312fc15f37ebcf5147971e4b7e1d217b31401672db5f26e9432d9ea7'}
TASK = '4691460428fa49019072b74e5685cc16'
GEN = 'a77fd68b-04ff-4e20-9291-e1306ef522b2'
ONCE = 'f21164bae212f0eb87ad1fbdb5dc1dd07ddc13024085cd5cc3cdb1ce8e1ae071'

class AdmissionPending(RuntimeError):
    pass

def required_reference(cfg, key):
    value = cfg.get(key)
    if value is None:
        raise AdmissionPending('PENDING_ACTUAL_EVIDENCE: ' + key)
    need(type(value) is dict and set(value) == {'path', 'bytes', 'sha256'},
         'actual immutable reference required: ' + key)
    return value

def emergency_proof(cfg):
    ref = required_reference(cfg, 'latest_release')
    need(ref == RECOVERY_RESULT,
         'only the actual final original Calculator archive result is admissible')
    need(cfg.get('emergency_consumer') == RECOVERY_CONSUMER,
         'exact independently reviewed original emergency consumer required')
    raw = checked(RECOVERY_CONSUMER)
    name = 'hepta_original_calculator030_emergency_for_numeric032'
    module = types.ModuleType(name)
    module.__file__ = RECOVERY_CONSUMER['path']
    sys.modules[name] = module
    exec(compile(raw, module.__file__, 'exec'), module.__dict__)
    proof = module.verify_emergency_recovery030(ref)
    need(proof.get('passed') is True and proof.get('hardware_serial') == SERIAL
         and proof.get('phone_boot') == BOOT and proof.get('version_code') == 568766030
         and proof.get('apk_sha256') == MAIN030 and proof.get('task_id') == TASK
         and proof.get('generation') == GEN and proof.get('once_id') == ONCE,
         'actual original030 emergency identity')
    for key in ('resources_released', 'journal_retired', 'cleanup_known', 'old_failures_preserved'):
        need(proof.get(key) is True, 'complete original emergency proof: ' + key)
    need(proof.get('ordinary_original_cleanup_succeeded') is False
         and proof.get('npu_latch_touched') is False and proof.get('business_goal_verified') is False
         and type(proof.get('physical_inputs')) is int and proof['physical_inputs'] == 0,
         'original failure retained and no business authority inferred')
    return proof

def install032(cfg):
    ref = required_reference(cfg, 'main_install_result')
    need(ref == INSTALL_RESULT, 'exact actual completed032 installation receipt')
    transition = decode(checked(ref), maximum=4 * 1024 * 1024)
    need(transition.get('schema') == 'hepta.hcsn.package-upgrade-result.v1'
         and transition.get('passed') is True and transition.get('installed') is True
         and transition.get('install_attempted') is True and transition.get('mode') == 'install-once'
         and transition.get('install_outcome') == 'PACKAGE_IDENTITY_OBSERVED',
         'actual completed032 installation required; signed artifacts are insufficient')
    for label, version, digest in (('identity_before', 568766030, MAIN030),
                                   ('identity_after', 568766032, MAIN032)):
        value = transition[label]
        need(value['serial'] == SERIAL and value['boot_id'] == BOOT
             and value['version_code'] == version and value['sha256'] == digest,
             'observed030 to032 transition: ' + label)
    need(transition.get('signed_apk') == SIGNED032, 'exact actual signed032 APK')
    checked(SIGNED032)
    for key in ('main_screen_observation_preserved', 'other_preferences_preserved',
                'accessibility_settings_preserved', 'accessibility_binding_verified',
                'runtime_config_preserved', 'selection_preserved'):
        need(transition.get(key) is True, 'actual032 preservation: ' + key)
    for key in ('android_inputs', 'activity_launches', 'task_deletions', 'old_model_files_deleted'):
        need(type(transition.get(key)) is int and transition[key] == 0,
             'actual032 installation scope: ' + key)
    for key in ('runtime_migrated', 'runtime_migration_attempted', 'automatic_retry', 'package_data_cleared'):
        need(transition.get(key) is False, 'actual032 mutation refused: ' + key)
    return transition

def admit(cfg):
    need(cfg.get('schema') == 'hepta.same-owner-qualification-operator032-wireless.v1'
         and cfg.get('root') == str(ROOT) and cfg.get('main_apk_sha256') == MAIN032,
         'dedicated actual032 numeric operator contract')
    validate_transport(cfg)
    required_reference(cfg, 'main_install_result')
    required_reference(cfg, 'latest_release')
    authority = decode(checked(required_reference(cfg, 'actual032_authority')), maximum=2097152)
    need(authority.get('schema') == 'hepta.same-owner-qualification-authority032-wireless.v1'
         and authority.get('main_apk_sha256') == MAIN032, 'reviewed actual032 authority')
    for key in ('main_install_result', 'latest_release', 'controller', 'guard',
                'transport', 'emergency_consumer'):
        need(authority[key] == cfg[key], 'actual032 authority reference differs: ' + key)
    need(cfg['controller'] == OBSERVER and cfg['guard'] == GUARD,
         'unchanged read-only observation code and original parser bounds')
    checked(OBSERVER)
    checked(GUARD)
    proof = emergency_proof(cfg)
    transition = install032(cfg)
    return authority, proof, transition
