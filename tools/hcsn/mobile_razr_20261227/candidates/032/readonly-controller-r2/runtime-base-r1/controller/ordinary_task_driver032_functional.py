#!/usr/bin/env python3
"""Explicit ordinary Hepta owner UI on a new isolated virtual display for each goal.
The host only opens/configures Hepta and presses reviewed owner controls. Business
App actions belong to Hepta's internal local model/tools. Import/--help do not
access a phone. Start is one-use and asynchronous preparation is reconciled.
"""
import argparse
import base64
from xml.etree import ElementTree as ET
import errno
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import time
import traceback
import types
import uuid

sys.dont_write_bytecode = True
PKG = 'org.trillionnium.hepta.local'
COMPONENT = PKG + '/' + PKG + '.BackgroundControlActivity'
SERIAL = 'ZY22LS7WZT'
DEX_SHA = 'c418464c4b9ed7ac55c9d444ca6428c0e7a3cc22bb05a238d6ea447cc377a489'


LOCK = Path('/home/qq/.local/state/hepta/razr-operation.lock')
ADB = ['/usr/lib/android-sdk/platform-tools/adb', '-H', '127.0.0.1', '-P', '5037', '-s', SERIAL]
MAINCLASS = 'org.trillionnium.hepta.displayprobe.VirtualDisplayProbe'
SCHEMA = 'hepta.ordinary-owned-ui.v1'
PHYSICAL_OBSERVATION_POLICY = 'hepta.ordinary-physical-observation.v2'
BUSY = ('libhepta_local_runner.so', 'BackgroundDisplayBroker', 'libhepta_ui_venus',
        'libhepta_mobi', 'libhepta_minicpm5_moe15b_runner.so', 'libhepta_local_vlm_runner.so', MAINCLASS)
RECOVERY_LABELS = {'清理上一次通用任务', '清理上一次后台空间', '确认中断并开始新会话', '确认并核验', '暂不确认'}
MODULE_PINS = {'policy_transport.py': {'bytes': 21585, 'sha256': 'bb5a1393fbdaef0ee83af5140b0d427bcdca1f6fbe2557dc67318058803cae1a'}, 'owned_session.py': {'bytes': 24251, 'sha256': 'f066455de2ee7e235971733e8b70cf50ffe142e1c26a45a2cde7949945bc3aca'}, 'physical_power.py': {'bytes': 11169, 'sha256': '6455eb0e6c0d93d2d3902a30de1643eb21e12faaae84619c236a050f9890f872'}, 'ui_common.py': {'bytes': 419, 'sha256': '06ce5cec1572437883d064c6e07cae69e92f53785339ddebf18d28285cd6901e'}, 'fresh_observation.py': {'bytes': 27894, 'sha256': '47918730fb16a8c35abadb24a10e43229ab5caf0b163f77e0118345f34e138e5'}, 'wire_cohort.py': {'bytes': 4097, 'sha256': 'b5a2b5b5cfe4982c4659bbcdb17726d709cb88a2d1d574d8c5a01c72002a20ed'}}


def need(value, message):
    if not value:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def put(path, raw):
    with Path(path).open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def regular(path, maximum=32 * 1024 * 1024):
    path = Path(path)
    a = path.lstat()
    need(path.is_absolute() and path.resolve() == path and stat.S_ISREG(a.st_mode)
         and a.st_nlink == 1 and 0 <= a.st_size <= maximum, 'canonical bounded regular file required')
    raw = path.read_bytes()
    b = path.lstat()
    keys = ('st_dev', 'st_ino', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    need(all(getattr(a, k) == getattr(b, k) for k in keys) and len(raw) == a.st_size,
         'file changed while being read')
    return raw


def reference(path):
    raw = regular(path)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}


def reference_bytes(path):
    """One original bounded, stable read returns both its reference and bytes."""
    raw = regular(path)
    return {'path': str(path), 'bytes': len(raw), 'sha256': sha(raw)}, raw


def read_reference(row):
    need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}, 'exact file reference required')
    raw = regular(row['path'])
    need(len(raw) == row['bytes'] and sha(raw) == row['sha256'], 'referenced file changed')
    return raw


def load_protocol():
    global p, owned, transport, helper_api, wire_cohort
    root = Path(__file__).resolve().parent / 'protocol'
    for name, pin in MODULE_PINS.items():
        raw = regular(root / name)
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'original protocol source changed: ' + name)
    sys.path.insert(0, str(root))
    import fresh_observation as runtime_observation
    import owned_session
    import policy_transport
    import wire_cohort
    from PIL import Image
    p, owned, transport = runtime_observation, owned_session, policy_transport
    owned.attach(p)
    helper_api = types.SimpleNamespace(PKG=PKG, sha=sha, encoded=encoded, put=put, Image=Image, io=io,
        reference=reference, reference_bytes=reference_bytes, read_reference=read_reference, persist=persist)



EXPLICIT_READONLY_PIN = {'bytes': 98293, 'sha256': '0372346dcae938940c3fc1a146074f75d62a25a738a7e7feccc0eb824ecb1fc3'}
_explicit_readonly_module = None



_CONTACTS_MODEL_READ_PIN = {'bytes': 74581, 'sha256': '524d80be936fa116c9e474c1523e4eb054db57607b3bd67f296f95dd7631ee08'}
_contacts_model_read_module = None
def contacts_model_read_api():
    global _contacts_model_read_module
    if _contacts_model_read_module is None:
        path=Path(__file__).resolve().parent/'ordinary_contacts_model_read.py'
        raw=regular(path,98304)
        need(len(raw)==_CONTACTS_MODEL_READ_PIN['bytes'] and sha(raw)==_CONTACTS_MODEL_READ_PIN['sha256'],
             'Contacts model-read consumer source changed')
        value=types.ModuleType('hepta_contacts_model_read_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(explicit_readonly_api(),native_tool_receipts_api())
        _contacts_model_read_module=value
    return _contacts_model_read_module

def explicit_readonly_api():
    global _explicit_readonly_module
    if _explicit_readonly_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_explicit_readonly.py'
        raw = regular(path, 98304)
        need(len(raw) == EXPLICIT_READONLY_PIN['bytes'] and sha(raw) == EXPLICIT_READONLY_PIN['sha256'],
             'explicit readonly consumer source changed')
        value = types.ModuleType('hepta_explicit_readonly_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        _explicit_readonly_module = value
    return _explicit_readonly_module


def explicit_readonly_context():
    return types.SimpleNamespace(put=put, encoded=encoded, reference=reference,
        read_reference=read_reference, regular=regular, physical=physical, p=p)


XIAOMI_READONLY_PIN = {'bytes': 20697, 'sha256': 'f18e5bef36af24ea06835816a4740f10d88e94ae54b2d8eda5085c48d78bba25'}
# Final full-JAR/signed-installation inputs are bound only by the future publisher.
# This preparation deliberately refuses activation while the field is None.
XIAOMI_REPLAY_INPUTS_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/xiaomi/ACTUAL-REPLAY-INPUTS.json', 'bytes': 53731, 'sha256': 'a0793780d5ed3493d79ef704d8c2e9e7b094cad3492233e07d68a281f0312c44'}
_xiaomi_readonly_module = None
def xiaomi_readonly_api():
    global _xiaomi_readonly_module
    if _xiaomi_readonly_module is None:
        path=Path(__file__).resolve().parent/'ordinary_xiaomi_home_readonly.py'
        raw=regular(path,32768)
        need(len(raw)==XIAOMI_READONLY_PIN['bytes'] and sha(raw)==XIAOMI_READONLY_PIN['sha256'],'Xiaomi readonly consumer changed')
        value=types.ModuleType('hepta_xiaomi_readonly_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        _xiaomi_readonly_module=value
    return _xiaomi_readonly_module
def xiaomi_readonly_context():
    return types.SimpleNamespace(PKG=PKG,put=put,encoded=encoded,reference=reference,read_reference=read_reference,
        regular=regular,require_idle=require_idle,replay_inputs_pin=XIAOMI_REPLAY_INPUTS_PIN)

ACTIVATION_CONSUMER_SHA = 'beeaada77c97208b78bac51845bb6c18d4bc5226a6838b8f5a1ce263f3ac3cf8'
_activation_module = None


def activation_api():
    global _activation_module
    if _activation_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_activation_consumer032_functional.py'
        raw = regular(path)
        need(sha(raw) == ACTIVATION_CONSUMER_SHA, 'ordinary activation consumer source changed')
        value = types.ModuleType('hepta_ordinary_activation_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        need(value.DEX_SHA == DEX_SHA, 'driver/activation DEX pins differ')
        _activation_module = value
    return _activation_module


START_REFUSAL_PIN = {'bytes': 102927, 'sha256': '5f56a7cf262b7b2146aecfac919e694cdf7ddc0143250a258be8b63d491f2b46'}
HTP316_START_PREPARATION_PIN = {'bytes': 49079, 'sha256': 'fa9da8dce903fda9e8b79d602301d89e85f1581ec6d6784b20ef2fb9f3992a28'}
_start_refusal_module = None

def start_refusal_api():
    global _start_refusal_module
    if _start_refusal_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_start_refusal032_functional.py'
        pin = START_REFUSAL_PIN
        raw = regular(path,pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'edit1 GPU Start source changed')
        value = types.ModuleType('hepta_027_edit1gpu_start_pinned')
        value.__file__ = str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        _start_refusal_module = edit1gpu_scope_api().bind_start_consumer(value,HTP316_PRODUCT_BINDING)
    return _start_refusal_module


NOTALLY_WORKFLOW_PIN = {'bytes': 176693, 'sha256': 'abc5b7347b65694ec7debe0349479a705d350bbf51c440c54ff52a5921c4085a'}
_notally_workflow_module = None


MOTO_NOTES_PIN = {'bytes': 60797, 'sha256': 'a980f2d2b9960cde87abf569812a50c2e17f37ca2267b8af05da91d430f0fe37'}
_moto_notes_module = None
def moto_notes_api():
    global _moto_notes_module
    if _moto_notes_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_moto_notes.py'
        raw = regular(path, MOTO_NOTES_PIN['bytes'])
        need(len(raw) == MOTO_NOTES_PIN['bytes'] and sha(raw) == MOTO_NOTES_PIN['sha256'],
             'Moto public Notes consumer source changed')
        value = types.ModuleType('hepta_moto_public_notes_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure(notally_workflow_api(), general_read_result_api())
        _moto_notes_module = value
    return _moto_notes_module

def notally_workflow_api():
    global _notally_workflow_module
    if _notally_workflow_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_notally_workflow.py'
        raw = regular(path, NOTALLY_WORKFLOW_PIN['bytes'])
        need(len(raw) == NOTALLY_WORKFLOW_PIN['bytes'] and sha(raw) == NOTALLY_WORKFLOW_PIN['sha256'],
             'Notally completion consumer source changed')
        value = types.ModuleType('hepta_notally_completion_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_mini5_receipts(mini5_cleanup_api())
        value.configure_note_targets(note_target_declared)
        _notally_workflow_module = value
    return _notally_workflow_module


PRODUCT_WORKFLOW_PIN = {'bytes': 285234, 'sha256': '1bd4cdaae0dbac2b1768ed1da584cbe59b3e7f4bd6ea8e83963b796c978d4513'}
_product_workflow_module = None


FLIGHT_CALENDAR_PIN = {'bytes': 327180, 'sha256': 'b5f8c2fe2c4c14f354de6d4e0619780d95be32d7ca5be0655f8920db0cda69f1'}
_flight_calendar_module = None
FLIGHT_ARRIVAL_PIN = {'bytes': 23410, 'sha256': '22370836cf823609e7251323b064e2f5cc8afea920b8c971258cfac844e73303'}
FLIGHT_ARRIVAL_INPUTS_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/flight-arrival/ARRIVAL-HOST-INPUTS.json', 'bytes': 1401, 'sha256': '57aa4faf2d05fcb11eba56d2dbc23a8c00f9194a6271a4763cf359b07e909517'}
_flight_arrival_module = None
def flight_arrival_api():
    global _flight_arrival_module
    if _flight_arrival_module is None:
        path=Path(__file__).resolve().parent/'ordinary_flight_arrival.py'
        raw=regular(path,FLIGHT_ARRIVAL_PIN['bytes'])
        need(len(raw)==FLIGHT_ARRIVAL_PIN['bytes'] and sha(raw)==FLIGHT_ARRIVAL_PIN['sha256'],
             'Flight arrival proof source changed')
        value=types.ModuleType('ordinary_flight_arrival_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(FLIGHT_ARRIVAL_INPUTS_PIN)
        _flight_arrival_module=value
    return _flight_arrival_module

def flight_calendar_api():
    global _flight_calendar_module
    if _flight_calendar_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_flight_calendar.py'
        raw = regular(path, FLIGHT_CALENDAR_PIN['bytes'])
        need(len(raw) == FLIGHT_CALENDAR_PIN['bytes'] and sha(raw) == FLIGHT_CALENDAR_PIN['sha256'],
             'Calendar flight consumer source changed')
        value = types.ModuleType('hepta_calendar_flight_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_native_receipts(native_tool_receipts_api())
        value.configure_grounding(general_read_result_api())
        value.configure_arrival(flight_arrival_api())
        _flight_calendar_module = value
    return _flight_calendar_module

def product_workflow_api():
    global _product_workflow_module
    if _product_workflow_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_product_workflow.py'
        raw = regular(path, PRODUCT_WORKFLOW_PIN['bytes'])
        need(len(raw) == PRODUCT_WORKFLOW_PIN['bytes'] and sha(raw) == PRODUCT_WORKFLOW_PIN['sha256'],
             'Product completion consumer source changed')
        value = types.ModuleType('hepta_product_completion_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_native_receipts(native_tool_receipts_api())
        _product_workflow_module = value
    return _product_workflow_module


LITERT_CLEANUP_PIN = {'bytes': 17780, 'sha256': '87831fa96896350b13c153f5b3fd0ac3ed1ffb37fd433c214bf7f3e48b72b1b7'}
_litert_cleanup_module = None

def litert_cleanup_api():
    global _litert_cleanup_module
    if _litert_cleanup_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_litert_cleanup.py'
        raw = regular(path, 65536)
        need(len(raw) == LITERT_CLEANUP_PIN['bytes'] and sha(raw) == LITERT_CLEANUP_PIN['sha256'],
             'LiteRT cleanup consumer source changed')
        value = types.ModuleType('hepta_litert_cleanup_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        _litert_cleanup_module = value
    return _litert_cleanup_module

MINI5_CLEANUP_PIN = {'bytes': 92006, 'sha256': '760a0168d8293d8d53f5536bfcd74a5bee38c684454d8454c4b98354fda92d1f'}
_mini5_cleanup_module = None


def mini5_cleanup_api():
    global _mini5_cleanup_module
    if _mini5_cleanup_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_mini5_cleanup.py'
        raw = regular(path, MINI5_CLEANUP_PIN['bytes'])
        need(len(raw) == MINI5_CLEANUP_PIN['bytes'] and sha(raw) == MINI5_CLEANUP_PIN['sha256'],
             'Mini5 cleanup consumer source changed')
        value = types.ModuleType('hepta_mini5_cleanup_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_product(activation_api())
        _mini5_cleanup_module = value
    return _mini5_cleanup_module


def collect_mini5_originals(phone, state, data, capture, out, label):
    def inventory(task, generation):
        need(task == state.get('general_task_id') and re.fullmatch(r'[0-9a-f]{32}', task)
             and re.fullmatch(r'[0-9a-f]{32}', generation) and generation != task,
             'Mini5 late inventory requires the same original task and worker')
        base = 'files/runs/' + generation
        q = shlex.quote(base)
        script = ('if [ -d ' + q + ' ] && [ ! -L ' + q + ' ]; then\n'
                  'for item in ' + q + '/minicpm5-moe15b-late-recovery-*.json; do\n'
                  '[ -e "$item" ] || [ -L "$item" ] || continue\n'
                  '[ -f "$item" ] && [ ! -L "$item" ] || exit 41\n'
                  'printf \'%s\\n\' "$item"\n'
                  'done\n'
                  'elif [ -e ' + q + ' ] || [ -L ' + q + ' ]; then exit 41; fi')
        phone.scripts.add(script)
        _, raw = phone.command(['run-as', PKG, 'sh', '-c', script], 'general-mini5-owned-recovery-list')
        need(len(raw) <= 8192, 'Mini5 original recovery inventory exceeds bound')
        paths = raw.decode('ascii', 'strict').splitlines()
        pattern = re.escape(base) + r'/minicpm5-moe15b-late-recovery-[0-9a-f]{32}\.json'
        need(len(paths) <= 16 and len(paths) == len(set(paths))
             and all(re.fullmatch(pattern, path) for path in paths), 'Mini5 original recovery inventory differs')
        local = out / (label + '-mini5-recovery-inventory.txt')
        put(local, raw)
        data['mini5_late_recovery_inventory'] = {'bytes': len(raw), 'sha256': sha(raw),
            'original_ascii': raw.decode('ascii'), 'source': reference(local)}
        return paths
    mini5_cleanup_api().collect(state, data, capture, inventory)


def reconcile_mini5_runtime(data, state, terminal, control):
    if terminal is None or not mini5_cleanup_api().is_profile(state):
        return
    summary = terminal.get('model_cleanup')
    if type(summary) is dict and summary.get('cleanup_known') is False:
        try:
            control['mini5_original_unknown_cleanup'] = mini5_cleanup_api().diagnose_unknown(summary,
                state.get('general_task_id'), data, state)
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_mini5:
            control['mini5_original_unknown_cleanup_error'] = str(invalid_mini5)
        # Neither a diagnostic nor a late resource receipt can replace the
        # independent original GeneralApp journal/absence or business proof.






NPU_BUSINESS_PINS = {'hcsn_npu_business_receipts.py': {'bytes': 35696, 'sha256': '3d98bbd2db94d6091668b20b89ecdfc21e67775422b432acadff6ad7c02a10a6'}, 'ordinary_hcsn_npu_note_workflow.py': {'bytes': 35503, 'sha256': '551652598c5576c91dc8183dd8eb7438d9a608686f6efd7a607106bd2fa10a81'}}
_npu_business_module = None
_npu_note_module = None
# Explicit successor route. None placeholders cannot authorize Phone or lock I/O.
CONTROLLER_PROTOCOL = 'hepta.ordinary-owned-ui.edit1gpu-032-functional.cohort1.v1'
CONTROLLER_EVIDENCE_ROUTE = 'hepta.edit1gpu.jd-ctrip-032-functional-cohort1-evidence-route.v1'
HTP316_PROFILE = 'hepta-leased-stem-htp-fp32-f64-state316-notally'
HTP316_BUILD_BINDING = {'build_evidence': {'artifact_manifest': {'bytes': 2087, 'sha256': '507eb77856deeb1cf47a7df6d67f7502a3b3a96fd4c159f1163258081d3ae1d7'}, 'build_identity': {'bytes': 205325, 'sha256': 'e4697184503a96951c73a56a8c9f83dcfb4538ef78a322fd77d75a2b4d899dcc'}, 'jni': {'bytes': 229560, 'sha256': '5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca'}, 'jni_qnn_payloads': {'bytes': 2690, 'sha256': '05f3325230a1e2096c1c57a8cc7e57494172dc06767e34728ea8874aff1e820f'}, 'native_build_complete': {'bytes': 1256, 'sha256': 'f41cbc39c8de403750e19588872e6d1d4502898e5a744b42b2ac12add8fb961a'}, 'signed_apk_payloads': {'bytes': 8238, 'sha256': 'a5de48fee2f560ac659f4203e5fb32e5a72a631e73d627b58c32db236c489b6a'}, 'unsigned_apk_payloads': {'bytes': 8238, 'sha256': 'a5de48fee2f560ac659f4203e5fb32e5a72a631e73d627b58c32db236c489b6a'}, 'unsigned_build_complete': {'bytes': 978, 'sha256': '094d007a401215472d8def821447dce5152dcb502b9fa205f01c4c1e201d2d7d'}, 'unsigned_build_result': {'bytes': 219125, 'sha256': '96a5faec3b08391f974b9a28857e6404b9963b0da70007da6b1d1ed13dfd0350'}}, 'business_success_claimed': False, 'controller_evidence_route': 'hepta.htp316.controller-evidence-route.v1', 'controller_protocol': 'hepta.ordinary-owned-ui.htp316-032-functional.cohort1.v1', 'deployment': {'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905', 'app_uid': 10481, 'artifact_manifest_sha256': '507eb77856deeb1cf47a7df6d67f7502a3b3a96fd4c159f1163258081d3ae1d7', 'jni_sha256': '5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca', 'process_name': 'org.trillionnium.hepta.local'}, 'installation_observed': False, 'model_payloads': {'leased-stem-java-f64.bin': {'bytes': 151768, 'sha256': '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'}, 'phone-readout-edited.f32le': {'bytes': 7952, 'sha256': '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'}}, 'phone_execution_observed': False, 'product': {'package': 'org.trillionnium.hepta.local', 'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg', 'apk': {'bytes': 110232224, 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}}, 'schema': 'hepta.032-functional-controller-product-binding.v1', 'signature_verification': {'stdout': {'bytes': 969, 'sha256': 'b659b045920b36231d53cc2391b47a753401c5a91f8088862c8a47c405563b53'}, 'stderr': {'bytes': 0, 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}, 'exit_code': 0, 'timed_out': False, 'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905', 'tool': {'bytes': 1034092, 'sha256': 'eefdd6aed9db9fb849e4c98a50d8741e19d1b674ba6547220bcb9c3ed152123a'}}, 'source_requirements': {'java_source_manifest': {'bytes': 14912, 'sha256': 'f8f37b14ed4f8d53b8df05a64824553cd37c1300ac50cdafad5e7375d9becd42'}, 'proposal': {'bytes': 40506, 'sha256': '113d0462d7e63299eb06148884c394437e7912095db4a58eeb7012d306422286'}}, 'functional_successor': {'schema': 'hepta.032-functional-native-inheritance.v1', 'parent_native_product': {'apk': {'bytes': 110207648, 'sha256': '7a465f43e4a677e1f1f563c0eeb3a5204182affc8d82c21c0ef34d738c873e50'}, 'package': 'org.trillionnium.hepta.local', 'version_code': 568766027, 'version_name': '0.568766027.0-hcsn-local-bg'}, 'parent_binding_sha256': '40cc7e808c5d1ee5a56a2a5cf331450836fbb02cc68ced0eff86e91e29edc835', 'parent028_apk': {'bytes': 110207648, 'sha256': 'dd2848d9c394215dfc5b36f700cd287d63047f77d4f6b2959fbffd125a15d6c8'}, 'parent029_apk': {'bytes': 110207648, 'sha256': '6ebcc7a230780d3477c1f94565c68c01d211fcb4c9077f3379d9445b355fd1f4'}, 'parent030_apk': {'bytes': 110211744, 'sha256': 'ea52b9b2f5628439a23918e371bb3275d4bce68a83a4e161bd45e1213649176e'}, 'build_parent031_apk': {'bytes': 110215840, 'sha256': 'bfae992185e38318809f70cf5a29f9c5eefe6339e4ca6df7c204858a8da7f6da'}, 'native_build_evidence_is_inherited': True, 'proof': {'schema': 'hepta.functional032.readonly-successor-proof.v1', 'passed': True, 'product': {'package': 'org.trillionnium.hepta.local', 'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg', 'apk': {'bytes': 110232224, 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}}, 'actual_refs': {'build_result': {'bytes': 219125, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/BUILD-RESULT.json', 'sha256': '96a5faec3b08391f974b9a28857e6404b9963b0da70007da6b1d1ed13dfd0350'}, 'sign_result': {'bytes': 4178, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/RESULT.json', 'sha256': '325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc'}, 'signing_input': {'bytes': 10009, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/SIGNING-INPUT.json', 'sha256': '35767c1cc234efaedb05a0397f587c41b2f7d3fc76eb19b2fd0f84d75e2bf07d'}, 'signed_apk': {'bytes': 110232224, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/hepta-local-0.568766032.0-hcsn-local-bg.apk', 'sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}, 'functional_verification': {'bytes': 229700, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/verify-r1/VERIFICATION.json', 'sha256': '9ed8f255d38b0014215c48badb392e6f14d16b3ce9fc21d89f454f441c321be4'}, 'compiled_jar': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-032-classes.jar', 'bytes': 8368658, 'sha256': '185f8321ce35b252e9f5163237f61330c987753ce71f7c282b68a1efc0e97378'}, 'production_dex': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/dex/classes.dex', 'bytes': 8899632, 'sha256': '9808f9e2c1376f8ff0f8e8bc7a1088927cf00a6220e43683baf53f955994d6ee'}, 'class_delta': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/CLASS-DELTA.json', 'bytes': 6000, 'sha256': 'f0509a8ab5e737cfadbceba6ee876a856914364226e4fd85012d6631cf187ac1'}, 'class_abi_closure': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/CLASS-ABI-CLOSURE.json', 'bytes': 231123, 'sha256': '645f6cf236ab06df9cb8e8fc669b1126aca6ba082a28896bf546207aae888131'}, 'dex_hia_closure': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/DEX-HIA-CLOSURE.json', 'bytes': 1488, 'sha256': '46807f1742f5a268162f70c3126afdbc469096ace9cbd2f9b13882ffabc6c880'}, 'json_abi_jar': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/JSON-ABI-JAR.json', 'bytes': 5782449, 'sha256': '811c6beea36e548ae7a326d60c5034a935512b680d25d8d18df8635ca2284c16'}, 'json_abi_apk': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/JSON-ABI-APK.json', 'bytes': 5803512, 'sha256': 'b903cb7fc9996bbd2bcd5c18c7008ed4b21fe102032e87d7895f8112ee60a04e'}, 'apk_payload_delta': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/APK-PAYLOAD-DELTA.json', 'bytes': 1383, 'sha256': '24555d29696108f0773fa99a827a131b5aaca02cf3bff00c24a673da49d32baa'}, 'manifest_source': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/AndroidManifest.xml', 'bytes': 4894, 'sha256': '6ccfd242fe922372661c058ee78b8d9166822d676dd8bb0ceea9475f2b97e614'}, 'parent031_proof': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/PARENT031-PROOF.json', 'bytes': 16348, 'sha256': '1c2451a7fa7998ccd50cab19ef8d1d46a2b4f8b40cbe462e7f07c1b0801e7abf'}, 'functional_delivery': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/FUNCTIONAL-DELIVERY.json', 'bytes': 8288, 'sha256': '0956db319a23b37dd910c26ad9db338802561b84802a04a675dd1af034735883'}, 'functional_method_proof': {'path': '/home/qq/hepta-razr-d1b5e200-readonly032-combined-r1/merge-r1/DELIVERY.json', 'bytes': 19024, 'sha256': '7c83228fc9ea884d17cf62d1c84ac7cb3d4f0dc2f7cd64e34f71ced25e945993'}, 'functional_host_regression': {'path': '/home/qq/hepta-razr-d1b5e200-readonly032-custody-r1/test-r4/RESULT.json', 'bytes': 14335, 'sha256': 'fb9034abf9aded9c035b2dd02d19480020230c68ab2c968eb8831822acf9c718'}, 'method_delta': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/verify-r1/METHOD-DELTA.json', 'bytes': 11755, 'sha256': '37b3f3d853f0d672da192f95ac9dd5b2245bdf495d41b16c90e3acbe0cebf29d'}, 'build_complete': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/BUILD-COMPLETE.json', 'bytes': 978, 'sha256': '094d007a401215472d8def821447dce5152dcb502b9fa205f01c4c1e201d2d7d'}, 'verification_complete': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/verify-r1/VERIFICATION-COMPLETE.json', 'bytes': 772, 'sha256': 'a6a40407e5a059a84a69a58e7a51cdb85eb336d3ec9a9e7318c5bcb93910ffcb'}}, 'unsigned_apk_ref': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/build-r1/hepta-local-0.568766032.0-hcsn-local-bg-unsigned.apk', 'bytes': 110218281, 'sha256': 'bf0150d4c6ea22545de0760790fba5e8f8872a4aad8f8dfa88417e45ac656f14'}, 'build_identity_pin': {'entry': 'assets/hepta-build-identity.json', 'bytes': 205325, 'sha256': 'e4697184503a96951c73a56a8c9f83dcfb4538ef78a322fd77d75a2b4d899dcc'}, 'payload_manifest_pin': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/APK-PAYLOAD.json', 'bytes': 8238, 'sha256': 'a5de48fee2f560ac659f4203e5fb32e5a72a631e73d627b58c32db236c489b6a'}, 'signature_metadata_entries': ['META-INF/HEPTA-LO.RSA', 'META-INF/HEPTA-LO.SF', 'META-INF/MANIFEST.MF'], 'signature_verification': {'evidence_source': 'actual_passed_functional032_signer_signed-certificate_command', 'new_verification_invocation': False, 'sign_result_ref': {'bytes': 4178, 'path': '/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/sign-r1/RESULT.json', 'sha256': '325629b120aad81592f81e387b901980736344820bf144d2fcee8a575f2453cc'}, 'tool': {'path': '/home/qq/hepta-razr-final-e20-20261229/release568766013-r1/tools/apksigner.jar', 'bytes': 1034092, 'sha256': 'eefdd6aed9db9fb849e4c98a50d8741e19d1b674ba6547220bcb9c3ed152123a'}, 'java': {'path': '/home/qq/hepta-razr-final-e20-20261229/app-candidate013/toolchain/jdk/bin/java', 'bytes': 16320, 'sha256': 'c561f8faf179d99738edff775993c5363f9d5166778831fef7d362c7936dd70f'}, 'stdout': {'bytes': 969, 'sha256': 'b659b045920b36231d53cc2391b47a753401c5a91f8088862c8a47c405563b53'}, 'stderr': {'bytes': 0, 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}, 'exit_code': 0, 'timed_out': False, 'certificate_sha256': '202d00f853589c753069189086e0c76cb308d11745c33e70200985e4de3129d5', 'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}, 'functional_scope': {'scope': 'FUNCTIONAL_EXPLICIT_READONLY_CUSTODY_AND_ERROR_EVIDENCE', 'changed_classes': ['org/trillionnium/hepta/background/BackgroundDisplayBroker.class', 'org/trillionnium/hepta/background/ProfileDisplayCustody.class', 'org/trillionnium/hepta/background/RetainedProfileCleanupAttempt.class', 'org/trillionnium/hepta/local/ExplicitReadOnlyRecoveryClient.class', 'org/trillionnium/hepta/local/ExplicitReadOnlySession$Run.class', 'org/trillionnium/hepta/local/ExplicitReadOnlySession.class'], 'changed_class_entries': 6, 'added_classes': ['org/trillionnium/hepta/background/BackgroundDisplayBroker$ExplicitUnlaunchedProbe032.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$1.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$ApiEntry.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Probe.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$Proof.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup$State.class', 'org/trillionnium/hepta/background/ExplicitReadOnlyUnlaunchedDisplayCleanup.class', 'org/trillionnium/hepta/background/RetainedProfileCleanupAttempt$ExplicitUnlaunchedWork032.class', 'org/trillionnium/hepta/local/ExplicitReadOnlyErrorEvidence.class'], 'added_class_entries': 9, 'removed_class_entries': 0, 'unchanged_class_entries': 2824, 'modified_existing_methods': 11, 'added_methods': 28, 'unchanged_existing_methods': 367, 'new_class_method_count': 65, 'main028_class_preserved': True, 'main028_sha256': '685bb49fe960db60db9e9dd3134ea476ddc6c46b94a73cdd22efc756ccc4dd16', 'prepared_input_overlays_preserved': True, 'prepared_input_overlay_count': 8, 'strict_abi_or_accessor_exemptions': 0, 'changed_payload_entries': ['AndroidManifest.xml', 'assets/hepta-build-identity.json', 'classes.dex'], 'unchanged_payload_entries': 51, 'added_payload_entries': 0, 'removed_payload_entries': 0, 'signed_unsigned_payloads_equal': True, 'compiled_manifest_only_version_changed': True, 'model_weights_and_native_payloads_unchanged': True, 'old029_async_scope_preserved': True, 'old030_monitor_completion_preserved': True, 'old031_current_history_preserved': True, 'original_deadlines_and_watchdogs_preserved': True, 'old_phone_owner_resolved': False, 'business_phone_qualified': False, 'phone_qualification_inherited_as_new_pass': False, 'new_model_or_HIA_capability_claimed': False}, 'source_refs': {'contract': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-r1/product032_contract.py', 'bytes': 16102, 'sha256': 'f19a00a65a20d968c0fd613918da376d72042560cdff745b3ff0a035ccf8960c'}, 'packager': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-r1/package032.py', 'bytes': 14041, 'sha256': '2ca28c12f629aa325a0086c1b2dd06927e83a428f8ac6e5612101de0a70c89d6'}, 'verifier': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-verifier-r1/verify_package032.py', 'bytes': 19530, 'sha256': '0facc77ab1636217d64db7d11b9cdb0ad3dd87edbe1e35f307b8c2e83802115c'}, 'signer': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-signing-r1/sign_hcsn_candidate032.py', 'bytes': 13589, 'sha256': '23a511498fcb1671a674975364da9a5b4b0eb041a9e7ab10808f0fb6d93ed3d4'}, 'preparer': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-signing-r1/prepare_signing032.py', 'bytes': 6606, 'sha256': '07edf28c681f2d771934d6e0c172fee36190b9c4bb0411df4e51b21995b1bf24'}}, 'verification_source': {'path': '/home/qq/hepta-razr-daf91a-20261231/release022/product032-readonly-lifecycle-r1/source-gate-r1/controller_factory_functional_gate032.py', 'bytes': 15299, 'sha256': '48a64aebf3768298248e8fde05254e859ce2444165345348894a77183889c2b2'}, 'phone_operations': 0, 'controller_created': False, 'new_signer_invocations': 0, 'new_semantic_inspector_invocations': 0, 'private_key_or_credential_files_read': False, 'current_phone_idle_verified': False, 'installer_original_live_idle_guards_required': True, 'instrumentation_unknown_cleanup_latch_must_be_absent_before_phone_mutation': True, 'all_observed_inputs_unchanged': True}}}
HTP316_BUILD_BINDING_SHA256 = 'ec2b4c260bbacab5047edbeb75c73b9d1c3a64fa31a7f6f649831106d64ff07f'
HTP316_PRODUCT_BINDING = {'version_code': 568766032, 'version_name': '0.568766032.0-hcsn-local-bg', 'apk_sha256': '7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905'}
HTP316_SUPPORT_PIN = {'bytes': 13003, 'sha256': 'f453934650a84716d36c87895e3114cfedd4cdae1a0a6a52e9411ecdd7c01f39'}
HTP316_ROUTE_PIN = {'bytes': 3458, 'sha256': '5fa51f4d908fcb1f966f04fe6910e8ac47a0c5c1acf2827eedb6cc79bf564d37'}
HTP316_PAYLOAD_PINS = {'leased-stem-java-f64.bin': {'bytes': 151768, 'sha256': '101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6'}, 'phone-readout-edited.f32le': {'bytes': 7952, 'sha256': '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929'}}
_htp316_support_module = None
_htp316_route_module = None
_htp316_contract_module = None
_htp316_note_module = None
_htp316_note_configured = False


EDIT1GPU_SCOPE_PIN = {'bytes': 6510, 'sha256': '10f2bb3f3c6f9ad0260377d102df1cd804d92bc4135b2412c3bebc7e22f3a243'}
_edit1gpu_scope_module = None

def edit1gpu_scope_api():
    global _edit1gpu_scope_module
    if _edit1gpu_scope_module is None:
        path = Path(__file__).resolve().parent / 'edit1gpu032_functional_scope.py'
        pin = EDIT1GPU_SCOPE_PIN
        raw = regular(path,pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'edit1 GPU scope source changed')
        value = types.ModuleType('hepta_027_edit1gpu_scope_pinned')
        value.__file__ = str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        need(value.PROTOCOL == CONTROLLER_PROTOCOL and value.ROUTE == CONTROLLER_EVIDENCE_ROUTE
             and value.PRODUCT == HTP316_PRODUCT_BINDING
             and value.PRODUCT_SOURCE_SHA == HTP316_BUILD_BINDING_SHA256
             and value.RUNTIME == hcsn_common_api().RUNTIME, 'edit1 GPU source/product/route differ')
        _edit1gpu_scope_module = value
    return _edit1gpu_scope_module


def htp316_support_api():
    global _htp316_support_module
    if _htp316_support_module is None:
        path = Path(__file__).resolve().parent / 'htp316_controller_support032_functional.py'
        pin = HTP316_SUPPORT_PIN
        raw = regular(path, pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 controller support source changed')
        value = types.ModuleType('hepta_027_htp_controller_support_pinned')
        value.__file__ = str(path)
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        need(value.PROTOCOL == HTP316_BUILD_BINDING['controller_protocol']
             and value.ROUTE == HTP316_BUILD_BINDING['controller_evidence_route'],
             '027 controller support domain differs')
        _htp316_support_module = value
    return _htp316_support_module


def htp316_require_build():
    value = htp316_support_api().binding(HTP316_BUILD_BINDING, HTP316_BUILD_BINDING_SHA256)
    need(HTP316_PRODUCT_BINDING == htp316_support_api().product(value, HTP316_BUILD_BINDING_SHA256),
         '027 driver and actual signed product binding differ')
    return value


def htp316_require_state(state):
    # Retain the independently pinned installed APK source binding. GPU model
    # and business evidence are separately checked by the edit1 consumers.
    htp316_require_build()
    edit1gpu_scope_api().require_state(state)


def htp316_contract_api():
    global _htp316_route_module, _htp316_contract_module, _htp316_note_module
    if _htp316_contract_module is None:
        root = Path(__file__).resolve().parent / 'htp316'
        path = root / 'htp316_route.py'
        pin = HTP316_ROUTE_PIN
        raw = regular(path, pin['bytes'])
        need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 HTP route loader source changed')
        value = types.ModuleType('hepta_027_htp_route_pinned')
        value.__file__ = str(path)
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        need(value.ROUTE == CONTROLLER_EVIDENCE_ROUTE, '027 route domain differs')
        contract, workflow = value.load_modules(root)
        need(contract.PROFILE == HTP316_PROFILE and workflow.c is contract, '027 typed HTP dependency differs')
        _htp316_route_module, _htp316_contract_module, _htp316_note_module = value, contract, workflow
    return _htp316_contract_module


def htp316_selected(state):
    return (type(state) is dict and state.get('controller_protocol') == CONTROLLER_PROTOCOL
            and state.get('controller_evidence_route') == CONTROLLER_EVIDENCE_ROUTE
            and state.get('expected_profile') == HTP316_PROFILE
            and htp316_contract_api().selected(state))


def htp316_note_api():
    global _htp316_note_configured
    contract = htp316_contract_api()
    build = htp316_require_build()
    if not _htp316_note_configured:
        payload = Path(__file__).resolve().parent.parent / 'deps' / 'htp316'
        files = []
        for name in ('leased-stem-java-f64.bin', 'phone-readout-edited.f32le'):
            pin = HTP316_PAYLOAD_PINS[name]
            raw = regular(payload / name, pin['bytes'])
            need(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], '027 fixed model payload changed')
            files.append(raw)
        model = contract.load_model(*files)
        # Phone.installed verifies this independently bound APK and UID before
        # evidence collection. A task receipt cannot choose these values.
        deployment = contract.Deployment(**build['deployment'])
        _htp316_note_module.configure(notally_workflow_api(), model, general_journal_identity, deployment)
        _htp316_note_configured = True
    need(_htp316_note_module.c is contract, '027 HTP workflow contract changed')
    return _htp316_note_module


def hcsn_profile_admitted(profile,compute,package,user,mode):
    return edit1gpu_scope_api().admitted(profile,compute,package,user,mode)


def htp316_readiness_visible(node, state):
    return htp316_support_api().readiness(node, state, HTP316_BUILD_BINDING,
                                        HTP316_BUILD_BINDING_SHA256, htp316_selected)






def npu_business_api():
    global _npu_business_module
    if _npu_business_module is None:
        name='hcsn_npu_business_receipts.py';pin=NPU_BUSINESS_PINS[name]
        path=Path(__file__).resolve().parent/name;raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'NPU business consumer source changed')
        value=types.ModuleType('hepta_npu_business_receipts_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__);_npu_business_module=value
    return _npu_business_module

def hcsn_npu_note_api():
    global _npu_note_module
    if _npu_note_module is None:
        name='ordinary_hcsn_npu_note_workflow.py';pin=NPU_BUSINESS_PINS[name]
        path=Path(__file__).resolve().parent/name;raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'NPU Notes consumer source changed')
        value=types.ModuleType('hepta_npu_note_completion_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(notally_workflow_api(),npu_business_api());_npu_note_module=value
    return _npu_note_module

HCSN_NOTE_PIN = {'bytes': 36814, 'sha256': '439d662b09646541bac69b5c9fb1f624f7f2b14b4f5f3459c7b8eb3de350cd1a'}
_hcsn_note_module = None
def hcsn_note_api():
    global _hcsn_note_module
    if _hcsn_note_module is None:
        path=Path(__file__).resolve().parent/'ordinary_hcsn_note_workflow.py'
        raw=regular(path,HCSN_NOTE_PIN['bytes'])
        need(len(raw)==HCSN_NOTE_PIN['bytes'] and sha(raw)==HCSN_NOTE_PIN['sha256'], 'HCSN receipt consumer source changed')
        value=types.ModuleType('hepta_hcsn_note_completion_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(notally_workflow_api())
        _hcsn_note_module=value
    return _hcsn_note_module


HCSN_READONLY_PINS = {'hcsn_receipt_common.py': {'bytes': 9761, 'sha256': '433d98d7f0014ab861df9c93859404a10412d7eb49cee57ffba902f045a7192b'}, 'hcsn_input_read_proof.py': {'bytes': 1712, 'sha256': 'ed59d5edc7cf7ef85f0a1cef8f3c8a7737ee86bbb68a7f6f728e8b744ff0a32f'}, 'ordinary_hcsn_flight_workflow.py': {'bytes': 89471, 'sha256': '21766f2da4a0c338c02788252e412f7238aa11868de033cf08f7c7107aa2b512'}}
_hcsn_common_module = None
_hcsn_input_read_module = None
_hcsn_flight_module = None

def hcsn_common_api():
    global _hcsn_common_module
    if _hcsn_common_module is None:
        need('hcsn_receipt_common' not in sys.modules, 'unowned HCSN common import already exists')
        path=Path(__file__).resolve().parent/'hcsn_receipt_common.py'
        pin=HCSN_READONLY_PINS[path.name]
        raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'HCSN common consumer source changed')
        value=types.ModuleType('hcsn_receipt_common');value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        sys.modules['hcsn_receipt_common']=value
        _hcsn_common_module=value
    need(sys.modules.get('hcsn_receipt_common') is _hcsn_common_module, 'HCSN common import identity changed')
    return _hcsn_common_module

def hcsn_input_read_proof_api():
    global _hcsn_input_read_module
    hcsn_common_api()
    if _hcsn_input_read_module is None:
        need('hcsn_input_read_proof' not in sys.modules, 'unowned HCSN input-read import already exists')
        path=Path(__file__).resolve().parent/'hcsn_input_read_proof.py'
        pin=HCSN_READONLY_PINS[path.name]
        raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'HCSN input-read consumer source changed')
        value=types.ModuleType('hcsn_input_read_proof');value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        sys.modules['hcsn_input_read_proof']=value
        _hcsn_input_read_module=value
    need(sys.modules.get('hcsn_input_read_proof') is _hcsn_input_read_module, 'HCSN input-read import identity changed')
    return _hcsn_input_read_module

def hcsn_flight_api():
    global _hcsn_flight_module
    hcsn_input_read_proof_api()
    if _hcsn_flight_module is None:
        path=Path(__file__).resolve().parent/'ordinary_hcsn_flight_workflow.py'
        pin=HCSN_READONLY_PINS[path.name]
        raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'], 'HCSN flight consumer source changed')
        value=types.ModuleType('hepta_hcsn_flight_completion_pinned');value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(flight_calendar_api())
        _hcsn_flight_module=value
    return _hcsn_flight_module

def hcsn_flight_selected(state):
    return (type(state) is dict and state.get('selection_mode')=='general'
        and state.get('expected_profile')=='hepta-hcsn-razr-edit1-gles'
        and state.get('expected_compute')=='gpu' and state.get('target_user')==10
        and state.get('target_package')=='ctrip.android.view')

def hcsn_flight_domain(terminal,state):
    return (hcsn_flight_selected(state) and type(terminal) is dict
        and terminal.get('model_profile')=='hepta-hcsn-razr-edit1-gles')

def hcsn_terminal_read_limit(state):
    if htp316_selected(state):return 4194304
    if (type(state) is dict and state.get('selection_mode') == 'general'
            and state.get('expected_profile') == 'hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business'
            and state.get('expected_compute') == 'npu'
            and type(state.get('target_user')) is int and state['target_user'] == 10
            and state.get('target_package') == 'com.philkes.notallyx'):
        return 4194304
    # Existing private transport and general_json retain the same 4 MiB ceiling.
    # Only the selected HCSN GPU Notally terminal joins those existing limits.
    if hcsn_jd_selected(state):return hcsn_jd_api().MAX_RECORD_BYTES
    if hcsn_flight_selected(state):return hcsn_flight_api().MAX_RECORD_BYTES
    if (type(state) is dict and state.get('selection_mode') == 'general'
            and state.get('expected_profile') == 'hepta-hcsn-razr-edit1-gles'
            and state.get('expected_compute') == 'gpu'
            and type(state.get('target_user')) is int and state['target_user'] == 10
            and state.get('target_package') == 'com.philkes.notallyx'):
        return 4194304
    return 262144
def collect_hcsn_flight_originals(terminal,state,data,capture):
    api=hcsn_flight_api();task=state.get('general_task_id')
    api.need(api.applies(terminal,state),'ORIGINAL_HCSN_FLIGHT_TERMINAL_REQUIRED')
    seen=set();total=0
    for expansion in range(8):
        bound=api.bind_paths(terminal,state,data)
        linked=api.paths_for(terminal,task,data)
        api.need(type(bound) is list and type(linked) is list and set(bound)==set(linked)
            and len(linked)<=api.MAX_LINKED_FILES,'FIXED_ORIGINAL_PATH_CLOSURE')
        pending=[p for p in linked if p not in seen]
        if not pending:break
        for relative in pending:
            api.need(api.allowed_path(relative,state),'EXACT_HCSN_FLIGHT_PATH_REQUIRED')
            seen.add(relative)
            api.need(len(seen)<=api.MAX_LINKED_FILES,'HCSN_FLIGHT_LINK_COUNT_BOUND')
            record=data['files'].get(relative)
            if record is None:record=capture(relative,hcsn_flight_original=True)
            if record is not None:
                total+=record['bytes']
                api.need(total<=api.MAX_LINKED_BYTES,'HCSN_FLIGHT_LINK_BYTE_BOUND')
    final=api.bind_paths(terminal,state,data)
    api.need(set(final).issubset(seen),'HCSN_FLIGHT_LINK_EXPANSION_INCOMPLETE')
    data['hcsn_flight_collection']={'linked_count':len(seen),'linked_bytes':total,
        'closure_complete':True,'business_success_claimed':False,'model_generation':state.get('hcsn_flight_model_generation')}


HCSN_JD_PINS = {'hcsn_jd_result_verifier.py': {'bytes': 8252, 'sha256': '86e14256f3081b13cc439a4ba237874974871689dbc59844d71f6872482bc54d'}, 'ordinary_hcsn_jd_workflow.py': {'bytes': 97714, 'sha256': 'ab86f0283a1094951ca501a253d38d1b55fccb4c100c0a8561628dbbd0917fca'}}
_hcsn_jd_result_module = None
_hcsn_jd_module = None

def hcsn_jd_result_api():
    global _hcsn_jd_result_module
    hcsn_input_read_proof_api()
    if _hcsn_jd_result_module is None:
        need('hcsn_jd_result_verifier' not in sys.modules,'unowned HCSN JD result import already exists')
        path=Path(__file__).resolve().parent/'hcsn_jd_result_verifier.py'
        pin=HCSN_JD_PINS[path.name];raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'HCSN JD result source changed')
        value=types.ModuleType('hcsn_jd_result_verifier');value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        sys.modules['hcsn_jd_result_verifier']=value;_hcsn_jd_result_module=value
    need(sys.modules.get('hcsn_jd_result_verifier') is _hcsn_jd_result_module,'HCSN JD result import identity changed')
    return _hcsn_jd_result_module

def hcsn_jd_api():
    global _hcsn_jd_module
    hcsn_jd_result_api()
    if _hcsn_jd_module is None:
        path=Path(__file__).resolve().parent/'ordinary_hcsn_jd_workflow.py'
        pin=HCSN_JD_PINS[path.name];raw=regular(path,pin['bytes'])
        need(len(raw)==pin['bytes'] and sha(raw)==pin['sha256'],'HCSN JD consumer source changed')
        value=types.ModuleType('hepta_hcsn_jd_completion_pinned');value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(flight_calendar_api());_hcsn_jd_module=value
    return _hcsn_jd_module

def hcsn_jd_selected(state):
    return (type(state) is dict and state.get('selection_mode')=='general'
        and state.get('expected_profile')=='hepta-hcsn-razr-edit1-gles'
        and state.get('expected_compute')=='gpu' and state.get('target_user')==10
        and state.get('target_package')=='com.jingdong.app.mall')

def hcsn_jd_domain(terminal,state):
    return (hcsn_jd_selected(state) and type(terminal) is dict
        and terminal.get('model_profile')=='hepta-hcsn-razr-edit1-gles')

def collect_hcsn_jd_originals(terminal,state,data,capture):
    api=hcsn_jd_api();task=state.get('general_task_id')
    api.need(api.applies(terminal,state),'ORIGINAL_HCSN_JD_TERMINAL_REQUIRED')
    seen=set();total=0
    for expansion in range(8):
        bound=api.bind_paths(terminal,state,data);linked=api.paths_for(terminal,task,data)
        api.need(type(bound) is list and type(linked) is list and set(bound)==set(linked)
            and len(linked)<=api.MAX_LINKED_FILES,'JD_FIXED_ORIGINAL_PATH_CLOSURE')
        pending=[p for p in linked if p not in seen]
        if not pending:break
        for relative in pending:
            api.need(api.allowed_path(relative,state) and not api.binary_path(relative),'EXACT_HCSN_JD_JSON_PATH_REQUIRED')
            seen.add(relative);api.need(len(seen)<=api.MAX_LINKED_FILES,'HCSN_JD_LINK_COUNT_BOUND')
            record=data['files'].get(relative)
            if record is None:record=capture(relative,hcsn_jd_original=True)
            if record is not None:
                api.need(type(record) is dict and api.integer(record.get('bytes'))
                    and 0<record['bytes']<=api.MAX_RECORD_BYTES,'HCSN_JD_LINK_RECORD_BOUND')
                total+=record['bytes'];api.need(total<=api.MAX_LINKED_BYTES,'HCSN_JD_LINK_BYTE_BOUND')
    final=api.bind_paths(terminal,state,data)
    api.need(set(final).issubset(seen),'HCSN_JD_LINK_EXPANSION_INCOMPLETE')
    data['hcsn_jd_collection']={'linked_count':len(seen),'linked_bytes':total,'closure_complete':True,
        'business_success_claimed':False,'model_generation':state.get('hcsn_jd_model_generation')}

def tool_workflow_consumer(terminal):
    need(type(terminal) is dict and terminal.get('model_profile') == HTP316_PROFILE
         and htp316_note_api().applies(terminal), '027 terminal cannot fall back to a retired or foreign model')
    return htp316_note_api()

def start_refusal_context():
    return types.SimpleNamespace(put=put, encoded=encoded, reference=reference,
        read_reference=read_reference, require_idle=require_idle,
        runtime_configuration=runtime_configuration, main_worker_census=main_worker_census,
        monotonic=time.monotonic)


def persist(session, state):
    raw = encoded(state)
    pending = session / ('STATE.' + uuid.uuid4().hex + '.tmp')
    put(pending, raw)
    os.replace(pending, session / 'STATE.json')
    fd = os.open(session, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


GENERAL_START_HOST_QUIET_SECONDS = 30.0

def general_start_quiet_record(state):
    attempted=state.get('general_start_dispatch_attempted',False)
    need(type(attempted) is bool,'exact General Start dispatch marker required')
    value=state.get('general_start_host_quiet')
    if not attempted:
        need(value is None,'quiet record without original General Start dispatch')
        return None
    need(state.get('selection_mode')=='general' and state.get('start_attempted') is True,
         'quiet wait only belongs to the original General Start')
    if value is None:return None
    identity={k:state.get(k) for k in ('session_id','host_boot','instruction_sha256','generation','display_id')}
    need(type(value) is dict and value.get('schema')==SCHEMA+'.general-start-host-quiet.v1'
         and value.get('subject')==identity and value.get('duration_seconds')==GENERAL_START_HOST_QUIET_SECONDS
         and type(value.get('started_host_monotonic')) in (int,float)
         and math.isfinite(value['started_host_monotonic'])
         and type(value.get('deadline_host_monotonic')) in (int,float)
         and math.isfinite(value['deadline_host_monotonic'])
         and value['deadline_host_monotonic']==value['started_host_monotonic']+GENERAL_START_HOST_QUIET_SECONDS
         and value.get('reason') in ('INPUT_COMMAND_RETURNED_ZERO','UNKNOWN_DISPATCH_OUTCOME','RESUME_UNRECORDED_OUTCOME')
         and type(value.get('completed')) is bool and value.get('automatic_retry') is False
         and value.get('input_authority_extended') is False,'original General Start quiet record differs')
    now=time.monotonic()
    need(now>=value['started_host_monotonic'],'HOST quiet clock reversed')
    if value['completed']:
        ended=value.get('finished_host_monotonic')
        need(type(ended) in (int,float) and math.isfinite(ended)
             and value['deadline_host_monotonic']<=ended<=now,'HOST quiet completion is premature')
    else:need(value.get('finished_host_monotonic') is None,'unfinished quiet has completion time')
    return value

def begin_general_start_quiet(state,session,reason):
    existing=general_start_quiet_record(state)
    need(state.get('general_start_dispatch_attempted') is True,'no original General Start dispatch to observe')
    if existing is not None:return existing
    need(reason in ('INPUT_COMMAND_RETURNED_ZERO','UNKNOWN_DISPATCH_OUTCOME','RESUME_UNRECORDED_OUTCOME'),
         'known General Start ACK outcome required')
    started=time.monotonic()
    value=dict(schema=SCHEMA+'.general-start-host-quiet.v1',
        subject={k:state.get(k) for k in ('session_id','host_boot','instruction_sha256','generation','display_id')},
        duration_seconds=GENERAL_START_HOST_QUIET_SECONDS,started_host_monotonic=started,
        deadline_host_monotonic=started+GENERAL_START_HOST_QUIET_SECONDS,reason=reason,
        completed=False,finished_host_monotonic=None,automatic_retry=False,input_authority_extended=False)
    state['general_start_host_quiet']=value
    persist(session,state)
    return value

def wait_general_start_quiet(state,session):
    value=general_start_quiet_record(state)
    if not state.get('general_start_dispatch_attempted'):return
    if value is None:value=begin_general_start_quiet(state,session,'RESUME_UNRECORDED_OUTCOME')
    if value['completed']:return
    while True:
        remaining=value['deadline_host_monotonic']-time.monotonic()
        if remaining<=0:break
        time.sleep(min(0.25,remaining))
    value['completed']=True;value['finished_host_monotonic']=time.monotonic()
    persist(session,state)
    general_start_quiet_record(state)

def require_general_start_phone_quiet_finished(state):
    value=general_start_quiet_record(state)
    if state.get('general_start_dispatch_attempted'):
        need(value is not None and value['completed'] is True,
             'General Start HOST quiet forbids Phone operations until the original30seconds finish')


def complete_process_census(phone, raw, label, deadline):
    """Complete only ambiguous Content rows using bounded original proc bytes."""
    started = time.monotonic()
    need(type(deadline) in (int, float) and started < deadline <= started + 20.0,
         'complete process collection deadline is unavailable')
    phone.lock_check()
    original = main_worker_census(raw.decode('utf-8', 'strict'), phone.state,
                                  require_owned_helper=False)
    targets = [r for r in original['busy'] if r['uid'] == 0
               and re.match(r'^app_process(?:32|64)? /system/bin '
                            r'com\.android\.commands\.content\.Content(?: |$)', r['argv'])]
    if not targets:
        return raw
    need(len(targets) <= 8, 'too many ambiguous Content records')
    need(len({r['pid'] for r in targets}) == len(targets), 'duplicate Content PID')
    directory = phone.out / ('complete-process-census-%04d' % phone.n)
    directory.mkdir(mode=0o700)
    put(directory / 'original-ps.txt', raw)
    nonce = uuid.uuid4().hex
    fields = [('BOOT_A', '/proc/sys/kernel/random/boot_id', 37)]
    for row in targets:
        pid = row['pid']
        need(type(pid) is int and 0 < pid <= 4194304, 'finite observed process PID')
        fields.append((str(pid) + '_PRESENT_A', '/proc/%d' % pid, 8))
        for suffix, leaf, cap in (
                ('STAT_A', 'stat', 8192), ('STATUS_A', 'status', 8192),
                ('CMD_A', 'cmdline', 65536), ('CMD_B', 'cmdline', 65536),
                ('STATUS_B', 'status', 8192), ('STAT_B', 'stat', 8192)):
            fields.append((str(pid) + '_' + suffix, '/proc/%d/%s' % (pid, leaf), cap))
        fields.append((str(pid) + '_PRESENT_B', '/proc/%d' % pid, 8))
    fields.append(('BOOT_B', '/proc/sys/kernel/random/boot_id', 37))
    # Paths and caps are generated only from the numeric current census.
    script = (
        "set -u\n"
        "emit() {\n"
        "  printf 'B_" + nonce + "_%s\\n' \"$1\" || exit 99\n"
        "  ( if [ \"$4\" = presence ]; then\n"
        "      if [ -d \"$2\" ]; then printf 'PRESENT\\n'; "
        "elif [ ! -e \"$2\" ] && [ ! -L \"$2\" ]; then printf 'ABSENT\\n'; "
        "else printf 'UNKNOWN\\n'; fi\n"
        "    else head -c \"$3\" \"$2\"; fi\n"
        "    r=$?; printf '\\000RC_" + nonce + "_%s\\n' \"$r\" ) | base64 || exit 99\n"
        "  printf '\\nE_" + nonce + "_%s\\n' \"$1\" || exit 99\n"
        "}\n"
        "emit BOOT_A /proc/sys/kernel/random/boot_id 38 file\n"
        "for p in " + ' '.join(str(row['pid']) for row in targets) + "; do\n"
        "  emit \"$p\"_PRESENT_A \"/proc/$p\" 9 presence\n"
        "  emit \"$p\"_STAT_A \"/proc/$p/stat\" 8193 file\n"
        "  emit \"$p\"_STATUS_A \"/proc/$p/status\" 8193 file\n"
        "  emit \"$p\"_CMD_A \"/proc/$p/cmdline\" 65537 file\n"
        "  emit \"$p\"_CMD_B \"/proc/$p/cmdline\" 65537 file\n"
        "  emit \"$p\"_STATUS_B \"/proc/$p/status\" 8193 file\n"
        "  emit \"$p\"_STAT_B \"/proc/$p/stat\" 8193 file\n"
        "  emit \"$p\"_PRESENT_B \"/proc/$p\" 9 presence\n"
        "done\n"
        "emit BOOT_B /proc/sys/kernel/random/boot_id 38 file\n"
    )
    phone.scripts.add(script)
    left = deadline - time.monotonic()
    need(left > 0, 'complete process collection deadline expired')
    _, wire = phone.command(['run-as', PKG, 'su', '-c', script],
                            label + '-complete-proc', timeout=min(20.0, left))
    put(directory / 'proc-wire.txt', wire)
    need(time.monotonic() < deadline and len(wire) <= 2 * 1024 * 1024,
         'complete process wire exceeds time/byte bound')
    lines = wire.split(b'\n')
    need(lines and lines[-1] == b'', 'complete process frame lacks final newline')
    lines.pop()
    index = 0
    evidence = {}
    statuses = {}
    original_refs = {}
    for name, path, cap in fields:
        header = ('B_' + nonce + '_' + name).encode()
        trailer = ('E_' + nonce + '_' + name).encode()
        need(index < len(lines) and lines[index] == header, 'complete process frame header')
        index += 1
        encoded_lines = []
        while index < len(lines) and lines[index] != trailer:
            encoded_lines.append(lines[index])
            index += 1
        need(index < len(lines) and encoded_lines and encoded_lines[-1] == b'',
             'complete process frame trailer')
        index += 1
        encoded_lines.pop()
        need(encoded_lines and all(re.fullmatch(rb'[A-Za-z0-9+/=]+', x)
                                   for x in encoded_lines), 'complete process base64 rows')
        decoded = base64.b64decode(b''.join(encoded_lines), validate=True)
        marker = ('\x00RC_' + nonce + '_').encode()
        need(decoded.count(marker) == 1, 'complete process command status marker')
        body, rc = decoded.split(marker)
        put(directory / (name + '.original'), body)
        original_refs[name] = reference(directory / (name + '.original'))
        need(re.fullmatch(rb'[0-9]+\n', rc), 'complete process read status is unavailable')
        statuses[name] = int(rc)
        need(len(body) <= cap, 'complete process original exceeds bound: ' + name)
        evidence[name] = body
    need(index == len(lines), 'unexpected complete process wire data')
    boot = (phone.state['phone_boot'] + '\n').encode()
    need(statuses['BOOT_A'] == statuses['BOOT_B'] == 0
         and evidence['BOOT_A'] == evidence['BOOT_B'] == boot,
         'process evidence belongs to another boot')

    def identity(pid, suffix):
        stat_raw = evidence[str(pid) + '_STAT_' + suffix]
        status_raw = evidence[str(pid) + '_STATUS_' + suffix]
        stat_text = stat_raw.decode('utf-8', 'strict')
        status = status_raw.decode('utf-8', 'strict')
        end = stat_text.rfind(') ')
        need(stat_text.startswith(str(pid) + ' (') and end > 0
             and '\x00' not in stat_text and '\x00' not in status,
             'complete process stat shape')
        tail = stat_text[end + 2:].split()
        need(len(tail) >= 20 and re.fullmatch(r'[0-9]+', tail[1])
             and re.fullmatch(r'[0-9]+', tail[19]), 'complete process stat numbers')
        uid = re.findall(r'(?m)^Uid:\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$', status)
        gid = re.findall(r'(?m)^Gid:\s+(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*$', status)
        ppid = re.findall(r'(?m)^PPid:\s+(\d+)\s*$', status)
        need(len(uid) == len(gid) == len(ppid) == 1
             and tuple(map(int, uid[0])) == (0, 0, 0, 0)
             and int(ppid[0]) == int(tail[1]) and int(tail[19]) > 0,
             'complete process UID/PPID/start identity')
        return dict(pid=pid, ppid=int(tail[1]), start_ticks=int(tail[19]),
                    uid=list(map(int, uid[0])), gid=list(map(int, gid[0])),
                    comm=stat_text[len(str(pid)) + 2:end])

    replacements = {}
    checked = []
    exited = []
    for row in targets:
        pid = row['pid']
        prefix = str(pid) + '_'
        need(statuses[prefix + 'PRESENT_A'] == statuses[prefix + 'PRESENT_B'] == 0
             and evidence[prefix + 'PRESENT_A'] in (b'PRESENT\n', b'ABSENT\n')
             and evidence[prefix + 'PRESENT_B'] in (b'PRESENT\n', b'ABSENT\n'),
             'process presence is unknown')
        if evidence[prefix + 'PRESENT_B'] == b'ABSENT\n':
            exited.append(dict(pid=pid, original_ps_row=row,
                presence_before=evidence[prefix + 'PRESENT_A'].decode().strip(),
                presence_after='ABSENT', old_argv_completed=False))
            continue
        need(evidence[prefix + 'PRESENT_A'] == b'PRESENT\n'
             and all(statuses[prefix + suffix] == 0 for suffix in
                     ('STAT_A', 'STATUS_A', 'CMD_A', 'CMD_B', 'STATUS_B', 'STAT_B')),
             'complete process read failed or process identity became unknown')
        before, after = identity(pid, 'A'), identity(pid, 'B')
        need(before == after and before['ppid'] == row['ppid'],
             'complete process identity changed')
        cmdline = evidence[str(pid) + '_CMD_A']
        need(cmdline == evidence[str(pid) + '_CMD_B'] and cmdline.endswith(b'\x00')
             and not cmdline.endswith(b'\x00\x00'), 'complete stable NUL argv required')
        args = [part.decode('utf-8', 'strict') for part in cmdline[:-1].split(b'\x00')]
        need(len(args) == 32 and all(args), 'complete typed notification argument count')
        canonical_argv0 = {
            'app_process': 'app_process', 'app_process32': 'app_process32',
            'app_process64': 'app_process64',
            '/system/bin/app_process': 'app_process',
            '/system/bin/app_process32': 'app_process32',
            '/system/bin/app_process64': 'app_process64',
        }.get(args[0])
        need(canonical_argv0 is not None
             and args[1:10] == ['/system/bin', 'com.android.commands.content.Content',
                 'call', '--uri', 'content://com.topjohnwu.magisk.provider',
                 '--user', '0', '--method', 'notify'],
             'actual notification executable and Java main class')
        need([canonical_argv0] + args[1:3] == row['argv'].split()[:3],
             'ps/proc main class differs')
        need(args[10::2] == ['--extra'] * 11, 'actual typed notification option positions')
        values = args[11::2]
        need(re.fullmatch(r'from\.uid:i:[1-9][0-9]*', values[0])
             and values[1] == 'to.uid:i:0'
             and re.fullmatch(r'pid:i:[1-9][0-9]*', values[2])
             and values[3:7] == ['policy:i:2', 'target:i:-1', 'context:s:', 'gids:s:']
             and values[7].startswith('command:s:')
             and 1 <= len(values[7][10:].encode()) <= 32768
             and values[8:] == ['legacy_cmd:b:false', 'notify:b:false', 'log:b:true'],
             'actual complete typed notification fields and tail')
        text = ' '.join(''.join('?' if ord(ch) < 32 or ord(ch) == 127 else ch
                               for ch in value) for value in ([canonical_argv0] + args[1:]))
        replacements[pid] = '%d %d %d %s' % (row['uid'], pid, row['ppid'], text)
        checked.append(dict(identity=before, original_ps_argv_sha256=sha(row['argv'].encode()),
                            complete_cmdline_sha256=sha(cmdline),
                            original_argv0=args[0], canonical_argv0=canonical_argv0,
                            argv0_normalized=args[0] != canonical_argv0,
                            kernel_executable_identity_claimed=False,
                            command_data_used_for_execution=False,
                            typed_tail_observed_in_original_NUL_argv=True))
    if exited:
        # Exactly one new whole census; an exited old row is never completed.
        left = deadline - time.monotonic()
        need(left > 0 and not getattr(phone, '_complete_census_resampling', False),
             'whole census resample is not available')
        phone._complete_census_resampling = True
        try:
            _, fresh = phone.command(['ps', '-A', '-o', 'UID,PID,PPID,ARGS'],
                                      label + '-after-exit-ps', timeout=min(20.0, left))
        finally:
            phone._complete_census_resampling = False
        put(directory / 'after-exit-ps.txt', fresh)
        now = main_worker_census(fresh.decode('utf-8', 'strict'), phone.state,
                                 require_owned_helper=False)
        current_pids = {int(line.split(None, 3)[1]) for line in
                        fresh.decode('utf-8', 'strict').splitlines()[1:] if line.strip()}
        need(all(row['pid'] not in current_pids for row in exited),
             'exited process PID returned or was reused')
        need(not now['busy'], 'fresh whole census still has unknown/busy processes')
        put(directory / 'complete-census.txt', fresh)
        put(directory / 'RESULT.json', encoded(dict(
            schema='hepta.complete-process-census.original-proc.v1',
            original_ps=reference(directory / 'original-ps.txt'),
            proc_wire=reference(directory / 'proc-wire.txt'), originals=original_refs,
            read_statuses=statuses, observed_exited_targets=exited,
            fresh_whole_ps=reference(directory / 'after-exit-ps.txt'),
            complete_census=reference(directory / 'complete-census.txt'),
            whole_ps_resamples=1, old_missing_rows_never_completed=True,
            original_classifier_changed=False, no_tail_inferred=True,
            phone_inputs=0, signals=0, only_classification_not_input_authority=True)))
        phone.lock_check()
        need(time.monotonic() < deadline, 'whole census resample exceeded original window')
        return fresh
    new_lines = []
    for index, line in enumerate(raw.decode('utf-8', 'strict').splitlines()):
        if index == 0 or not line.strip():
            new_lines.append(line)
            continue
        parts = line.split(None, 3)
        pid = int(parts[1])
        new_lines.append(replacements.get(pid, line))
    completed = ('\n'.join(new_lines) + '\n').encode()
    classified = main_worker_census(completed.decode(), phone.state, require_owned_helper=False)
    ambient = {row['pid']: row for row in classified['ambient_apps']}
    need(all(pid in ambient and ambient[pid].get('classification') == 'MAGISK_NOTIFY_DATA_ONLY'
             for pid in replacements), 'original typed notification classifier still refuses')
    put(directory / 'complete-census.txt', completed)
    put(directory / 'RESULT.json', encoded(dict(
        schema='hepta.complete-process-census.original-proc.v1',
        original_ps=reference(directory / 'original-ps.txt'),
        proc_wire=reference(directory / 'proc-wire.txt'), originals=original_refs,
        complete_census=reference(directory / 'complete-census.txt'),
        identities=checked, read_statuses=statuses, completed_rows=len(replacements),
        whole_ps_resamples=0, observed_exited_targets=[],
        original_classifier_changed=False, original_ps_modified=False,
        no_tail_inferred=True, no_path_exemption=True,
        all_other_rows_preserved=True, phone_inputs=0, signals=0,
        remaining_busy=classified['busy'], only_classification_not_input_authority=True)))
    phone.lock_check()
    need(time.monotonic() < deadline, 'complete process collection deadline expired')
    return completed


INSTRUMENTATION_UNKNOWN_CLEANUP = Path('/home/qq/hepta-razr-d1b5e200-npu-groups-r1/INSTRUMENTATION-UNKNOWN-CLEANUP.json')


def require_instrumentation_cleanup_known():
    try:
        INSTRUMENTATION_UNKNOWN_CLEANUP.lstat()
    except FileNotFoundError:
        return
    raise RuntimeError('INSTRUMENTATION_UNKNOWN_CLEANUP_HARD_LOCK')


class Phone:
    def __init__(self, out, fd, state):
        self.out, self.fd, self.state = out, fd, state
        self.n = 0
        self.outer_display = state.get('display_id')
        self.scripts = set()
        self.input_token = None
        self.input_deadline = None
        self.env = {**os.environ, 'LC_ALL': 'C', 'LANG': 'C'}
        (out / 'commands').mkdir(mode=0o700)

    def lock_check(self):
        require_instrumentation_cleanup_known()
        a, b = LOCK.lstat(), os.fstat(self.fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_uid == a.st_gid == 1000
             and stat.S_IMODE(a.st_mode) == 0o600 and
             (a.st_dev, a.st_ino, a.st_uid, a.st_gid, a.st_mode, a.st_nlink) ==
             (b.st_dev, b.st_ino, b.st_uid, b.st_gid, b.st_mode, b.st_nlink), 'shared operation mutex changed')
        need(Path('/proc/sys/kernel/random/boot_id').read_text().strip() == self.state['host_boot'], 'host rebooted')

    def wire(self, argv, label, timeout=20, allowed=(0,), deadline=None, *, input_ack_wait=False, observation_audit=False):
        need(type(observation_audit) is bool, 'typed observation audit option required')
        if observation_audit:
            need(not input_ack_wait and argv[:2] == ['shell', '-T']
                 and (label.endswith('-request-response-identity-clock')
                      or label == 'final-ax-request-response'),
                 'durable cohort is only for the original read-only observation wire')
        if not (input_ack_wait and getattr(self, "general_start_original_dispatch", False)):
            require_general_start_phone_quiet_finished(self.state)
        if not (input_ack_wait and getattr(self, "general_recovery_original_dispatch", False)):
            require_general_recovery_phone_quiet_finished(self.state)
        self.lock_check()
        if deadline is not None:
            timeout = min(timeout, deadline - time.monotonic())
        need(timeout > 0, 'operation deadline expired')
        self.n += 1
        start = time.monotonic()
        if input_ack_wait:
            # This is the original HOST dispatch-admission deadline.
            # Only the ACK wait changes; no second command or new permit exists.
            need(type(deadline) in (int, float) and math.isfinite(deadline)
                 and start < deadline, 'original HOST input admission deadline expired')
            timeout = 10.0
        try:
            value = subprocess.run(ADB + argv, stdin=subprocess.DEVNULL, env=self.env,
                                   capture_output=True, timeout=timeout)
            rc, stdout, stderr = value.returncode, value.stdout, value.stderr
        except subprocess.TimeoutExpired as error:
            rc, stdout, stderr = None, error.stdout or b'', error.stderr or b''
        stem = self.out / 'commands' / ('%04d-' % self.n + re.sub('[^a-zA-Z0-9-]', '-', label)[:60])
        if observation_audit:
            command_record = {'argv': ADB + argv, 'exit_code': rc,
                'host_started_monotonic': start, 'host_finished_monotonic': time.monotonic(),
                'automatic_retry': False,
                'audit_storage': wire_cohort.SCHEMA,
                'host_finished_monotonic_semantics': 'process-return-before-cohort-durability'}
            receipt = wire_cohort.persist(stem, stdout, stderr, encoded(command_record))
            if not hasattr(self, '_observation_wire_diagnostics'):
                self._observation_wire_diagnostics = []
            self._observation_wire_diagnostics.append(receipt)
        else:
            put(stem.with_suffix('.stdout'), stdout)
            put(stem.with_suffix('.stderr'), stderr)
            command_record = {'argv': ADB + argv, 'exit_code': rc,
                'host_started_monotonic': start, 'host_finished_monotonic': time.monotonic(),
                'automatic_retry': False}
            if input_ack_wait:
                command_record.update(input_admission_deadline_host_monotonic=deadline,
                    input_admission_kind='HOST_BEFORE_ADB_SPAWN', input_ack_wait_seconds=10.0,
                    same_subprocess_only=True, device_final_dispatch_deadline_enforced=False)
            put(stem.with_suffix('.json'), encoded(command_record))
        need(rc in allowed, label + ': return=' + str(rc) + '; no automatic retry')
        need(len(stdout) <= 20 * 1024 * 1024, 'complete command output exceeds bound')
        self.lock_check()
        return rc, stdout

    def allow(self, cmd):
        need(type(cmd) is list and cmd and all(type(v) is str and '\x00' not in v for v in cmd), 'invalid argv')
        remote = self.state['remote']
        if cmd[0] == 'input':
            activation_api().input_admission(self.state, self.outer_display)
            need(self.outer_display == self.state['display_id'] > 1
                 and cmd == self.input_token and cmd[:3] == ['input', '-d', str(self.outer_display)]
                 and len(cmd) >= 4, 'input must use one reviewed owned-display token')
            if cmd[3] == 'tap':
                need(len(cmd) == 6, 'owned tap argv differs')
            elif cmd[3] == 'swipe':
                record = self.state.get('last_input', {})
                need(record.get('kind') in ('SETTINGS_LIST_SCROLL', 'HEPTA_MAIN_DIAGNOSTIC_SCROLL',
                                            'EXPLICIT_APP_CATALOGUE_SCROLL', 'GENERAL_APP_CATALOGUE_SCROLL', 'WEB_HELPER_CATALOGUE_SCROLL')
                     and record.get('duration_ms') == 250
                     and record.get('dispatch_outcome') == 'UNKNOWN_UNTIL_COMMAND_COMPLETES'
                     and not self.state.get('start_attempted'),
                     'swipe requires the current single-use exact Hepta scroll receipt')
                if record['kind'] == 'WEB_HELPER_CATALOGUE_SCROLL':
                    expected = web_scroll_admission(self.state, record)
                elif record['kind'] in ('EXPLICIT_APP_CATALOGUE_SCROLL', 'GENERAL_APP_CATALOGUE_SCROLL'):
                    general = record['kind'] == 'GENERAL_APP_CATALOGUE_SCROLL'
                    need(record.get('target', {}).get('dialog_title') ==
                         ('选择工作资料应用的方式' if general else '选择后台查看的应用')
                         and (not general or self.state.get('selection_mode') == 'general'),
                         'catalogue swipe kind/title/original selection mode differs')
                    need(type(self.state.get('target_user')) is int and self.state['target_user'] == 10
                         and type(self.state.get('target_package')) is str
                         and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+',
                                          self.state['target_package'])
                         and not self.state.get('physical_change_latched')
                         and not self.state.get('explicit_readonly_attempt'),
                         'catalogue swipe requires the original idle work-profile owner')
                    reviewed = record.get('inspection')
                    used = self.state.get('used_inspections')
                    need(type(reviewed) is dict and type(reviewed.get('sha256')) is str
                         and re.fullmatch('[0-9a-f]{64}', reviewed['sha256'])
                         and self.state.get('latest_inspection') is None
                         and type(used) is list and used and used[-1] == reviewed['sha256']
                         and used.count(reviewed['sha256']) == 1,
                         'catalogue swipe requires its just-consumed original inspection')
                    expected = apps_swipe_command(self.state, record.get('target'), record.get('direction'))
                    coordinates = [record.get(k) for k in ('x', 'y', 'end_x', 'end_y')]
                    need(all(type(v) is int for v in coordinates)
                         and coordinates == list(map(int, expected[4:8])),
                         'catalogue swipe coordinates differ from the exact derived geometry')
                else:
                    swipe = settings_swipe_command if record['kind'] == 'SETTINGS_LIST_SCROLL' else main_swipe_command
                    expected = swipe(self.state, record.get('target'), record.get('direction'),
                                     record.get('x'), record.get('y'), record.get('end_x'), record.get('end_y'))
                need(cmd == expected, 'swipe differs from the exact reviewed Hepta scroll gesture')
            else:
                raise RuntimeError('only owned taps and the two exact Hepta scroll kinds are admitted')
            self.input_token = None
        elif cmd[0] == 'am':
            need(cmd == launch_command(self.state), 'only a new explicit Hepta ordinary prefill launch is allowed')
        elif cmd[0] == 'touch':
            need(cmd in [['touch', remote + '/' + name] for name in ('observe', 'stop')], 'foreign marker')
        elif cmd[0] == 'mkdir':
            need(cmd == ['mkdir', '-m', '700', remote] or cmd == ['mkdir', '-m', '700', self.state.get('capability_remote')], 'only this fresh helper or capability directory may be made')
        elif cmd[:2] == ['sh', '-c']:
            need(len(cmd) == 3 and cmd[2] in self.scripts, 'unregistered helper/read script')
        elif cmd[:2] == ['run-as', PKG]:
            proc = [['run-as', PKG, 'su', '-c', shlex.join(['cat', '/proc/' + str(self.state.get('pid')) + '/' + name])]
                    for name in ('stat', 'status', 'cmdline')]
            need(cmd == ['run-as', PKG, 'id', '-u'] or cmd in proc or
                 len(cmd) == 5 and cmd[2:4] in (['su', '-c'], ['sh', '-c']) and cmd[4] in self.scripts,
                 'unregistered app/root operation')
        else:
            need(cmd[0] in ('getprop', 'cat', 'head', 'dumpsys', 'ps', 'sha256sum', 'pm', 'cmd'),
                 'operation is outside explicit reads or owned helper actions')

    def command(self, cmd, label, timeout=20, allowed=(0,), *, deadline=None):
        self.allow(cmd)
        prefix = '[ "$(getprop ro.serialno)" = ' + shlex.quote(SERIAL) + ' ] || exit 97; '
        if self.state.get('phone_boot'):
            prefix += '[ "$(cat /proc/sys/kernel/random/boot_id)" = ' + shlex.quote(self.state['phone_boot']) + ' ] || exit 98; '
        if deadline is not None:
            budget = self.state.get('helper_create_receipt_budget')
            need(type(budget) is dict and budget.get('schema') == SCHEMA + '.helper-create-receipt-budget.v1'
                 and budget.get('session_id') == self.state.get('session_id')
                 and budget.get('helper_dex_sha256') == DEX_SHA
                 and budget.get('seconds') == 25.0
                 and type(budget.get('started_host_monotonic')) in (int, float)
                 and 0 <= budget['started_host_monotonic'] <= time.monotonic()
                 and type(deadline) in (int, float) and math.isfinite(deadline)
                 and deadline == budget.get('deadline_host_monotonic')
                 and deadline == budget['started_host_monotonic'] + 25.0
                 and self.state.get('helper_launch_attempted') is True
                 and not self.state.get('generation') and not self.state.get('display_id')
                 and not self.state.get('ui_launch_attempted') and not self.state.get('start_attempted'),
                 'deadline is not this original fresh helper creation')
            need((label == 'read-created' and cmd == ['cat', self.state['remote'] + '/created.json'])
                 or (label == 'start-owned-helper' and cmd == ['run-as', PKG, 'su', '-c', owned_helper_script(self.state)]),
                 'helper receipt deadline cannot authorize another command')
        if cmd[0] == 'input':
            deadline = self.input_deadline
        complete_ps = cmd == ['ps', '-A', '-o', 'UID,PID,PPID,ARGS'] and not getattr(self, '_complete_census_resampling', False)
        ps_end = time.monotonic() + min(float(timeout), 20.0) if complete_ps else None
        rc, raw = self.wire(['shell', '-T', prefix + 'exec ' + shlex.join(cmd)], label, timeout, allowed, deadline,
                            input_ack_wait=(cmd[0] == 'input'))
        if complete_ps and rc == 0:
            raw = complete_process_census(self, raw, label, ps_end)
        return rc, raw

    def private(self, relative, optional=False, *, notally_origin=None, native_tool_origin=None, moto_note_origin=None):
        fixed = ('files/control-session.json', 'files/control-session.interrupted.json',
                 'files/background-session.active.json', 'files/web-helper.active.json',
                 'files/background-permission-interrupted.json', 'files/qualification-scope.json',
                 'files/local-tool-benchmark-pending.json',
                 'files/model/runtime-config.json', 'shared_prefs/background-ui-choice-v1.xml',
                 'shared_prefs/background-auto-targets-v1.xml')
        allowed_task = self.state.get('business_task_id') or self.state.get('observed_control_task_id')
        task_path = 'files/control-tasks/' + str(allowed_task) + '/result.json'
        need(sum(x is not None for x in (notally_origin,native_tool_origin,moto_note_origin))<=1,'one original read origin required')
        moto_note_read = False
        if moto_note_origin is not None:
            moto_note_read = moto_notes_api().consume_native_receipt_read(relative,self.state,moto_note_origin)
        native_tool_read = False
        if native_tool_origin is not None:
            native_tool_read = native_tool_receipts_api().consume(relative,self.state,native_tool_origin)
        native_note_read = False
        if notally_origin is not None:
            native_note_read = notally_workflow_api().consume_native_receipt_read(relative, self.state, notally_origin)
        need(relative in fixed or general_read_path_allowed(relative, self.state) or native_note_read or native_tool_read or moto_note_read or (type(allowed_task) is str and re.fullmatch('[0-9a-f]{32}', allowed_task)
             and relative == task_path), 'private read is outside current App/session scope')
        maximum = (owner_preselection_api().read_limit(relative, self.state)
                   if owner_preselection_api().allowed_path(relative, self.state)
                   else 262144 if note_selection_read_path(relative, self.state)
                   else native_tool_origin.maximum if native_tool_read else 262144 if moto_note_read
                   else htp316_support_api().read_limit(relative, self.state, htp316_note_api())
                   if htp316_selected(self.state) and htp316_note_api().allowed_path(relative, self.state)
                   else 4194304)
        quoted = shlex.quote(relative)
        script = ('if [ -f ' + quoted + ' ] && [ ! -L ' + quoted + ' ]; then head -c ' + str(maximum+1) + ' ' + quoted +
                  '; elif [ -e ' + quoted + ' ] || [ -L ' + quoted + ' ]; then exit 41; else exit 40; fi')
        self.scripts.add(script)
        rc, raw = self.command(['run-as', PKG, 'sh', '-c', script], 'private-read', allowed=(0, 40) if optional else (0,))
        need(rc == 40 or len(raw) <= maximum, 'private read incomplete')
        need(relative != 'files/local-tool-benchmark-pending.json' or rc != 40 or raw == b'', 'benchmark marker absence is unknown')
        return None if rc == 40 else raw

    def installed(self):
        _, boot = self.command(['cat', '/proc/sys/kernel/random/boot_id'], 'phone-boot')
        current_boot = boot.decode().strip()
        need(re.fullmatch('[0-9a-f-]{36}', current_boot), 'phone boot unavailable')
        if not self.state.get('phone_boot'):
            self.state['phone_boot'] = current_boot
        need(current_boot == self.state['phone_boot'], 'phone epoch changed')
        _, raw = self.command(['pm', 'path', PKG], 'installed-path')
        rows = raw.decode().splitlines()
        need(len(rows) == 1 and re.fullmatch(r'package:/data/app/[^\r\n]+/base\.apk', rows[0]), 'one actual base APK required')
        path = rows[0][8:]
        _, raw = self.command(['sha256sum', path], 'installed-apk')
        need(raw.decode().split()[0] == self.state['apk_sha256'], 'installed expected APK differs')
        _, version_raw = self.command(['dumpsys', 'package', PKG], 'installed-version')
        versions = re.findall(rb'(?m)^\s*versionCode=(\d+)\b', version_raw)
        need(len(versions) == 1 and int(versions[0]) == self.state['version_code'], 'installed version code differs')
        names = re.findall(rb'(?m)^\s*versionName=([^\s]+)\s*$', version_raw)
        need(len(names) == 1 and names[0].decode() == self.state['version_name'], 'installed version name differs')
        _, raw = self.command(['run-as', PKG, 'id', '-u'], 'installed-uid')
        need(raw.strip() == b'10481', 'Hepta UID differs')
        return {'serial': SERIAL, 'phone_boot': current_boot, 'apk_sha256': self.state['apk_sha256'], 'uid': 10481, 'apk_path': path, 'version_code': self.state['version_code'], 'version_name': self.state['version_name']}


def preferences(raw):
    need(raw is not None and len(raw) <= 65536 and b'<!DOCTYPE' not in raw and b'<!ENTITY' not in raw,
         'plain bounded App preferences required')
    root = ET.fromstring(raw)
    need(root.tag == 'map', 'preference root differs')
    values = {}
    for node in root:
        key = node.get('name')
        need(key and key not in values, 'duplicate preference key')
        if node.tag == 'boolean':
            need(node.get('value') in ('true', 'false'), 'invalid boolean preference')
            values[key] = node.get('value') == 'true'
        elif node.tag == 'string':
            values[key] = node.text or ''
    return values


def require_idle(observation):
    control = observation.get('control')
    need(type(control) is dict and control.get('running') is False and control.get('pending') is False
         and control.get('blocked') is False and control.get('cleanup_known') is True,
         'App is not truly idle with known cleanup')
    need(control.get('background_lease_unreleased') is not True and control.get('web_helper_lease_unreleased') is not True,
         'App lease remains unresolved')
    need(not observation.get('markers'), 'App has an active lease, interruption, permission or diagnostic scope marker')
    general = observation.get('general_status')
    if general is not None:
        need(general.get('start_observed') is not True or general.get('cleanup_known') is True,
             'GeneralApp current task has not completed verified cleanup')
    return control


def require_same_task(control, state, local_required=True):
    need(type(control) is dict and control.get('task_id') == state.get('business_task_id')
         and control.get('origin') == 'user_button' and control.get('instruction_sha256') == state['instruction_sha256'],
         'current task is not this ordinary instruction')
    if local_required:
        need(control.get('external_model') is False, 'current task is not proven local-model-only')
    return control


GEMMA_GPU_CONTEXTS = {'gemma4-e2b-litert021-gpu-text':4096, 'gemma4-e2b-litert021-gpu-text-2k':2048}
GENERAL_CONTEXT_BY_PROFILE = dict(GEMMA_GPU_CONTEXTS, **{'gui-owl-1.5-2b-instruct-i1-q4_0-q8-projector':4096})


def runtime_configuration(value):
    try:
        return edit1gpu_scope_api().runtime_configuration(value)
    except ValueError as error:
        need(False,str(error))

def runtime_tools_mode(value):
    runtime_configuration(value)
    return True



def profile_wire_identity(wire):
    need(type(wire) is str and re.fullmatch('[A-Za-z0-9_-]+', wire)
         and len(wire) % 4 != 1, 'profile target wire must be unpadded URL-safe Base64')
    raw = base64.b64decode(wire + '=' * ((-len(wire)) % 4), altchars=b'-_', validate=True)
    need(base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii') == wire,
         'profile target wire encoding is not canonical')
    cursor = 0
    def number(size):
        nonlocal cursor
        need(cursor + size <= len(raw), 'profile target wire is truncated')
        value = int.from_bytes(raw[cursor:cursor + size], 'big', signed=True)
        cursor += size
        return value
    def text_field():
        nonlocal cursor
        length = number(2)
        need(0 <= length <= 8192 and cursor + length <= len(raw), 'profile target string is truncated')
        value = raw[cursor:cursor + length].decode('utf-8')
        cursor += length
        return value
    need(text_field() == 'hepta.profile-target.v1', 'profile target schema differs')
    user, serial, parent_user = number(4), number(8), number(4)
    user_type, full_uid, package, component_name = text_field(), number(4), text_field(), text_field()
    need(user > 0 and serial >= 0 and parent_user == 0 and user_type == 'android.os.usertype.profile.MANAGED'
         and full_uid // 100000 == user and component_name.startswith(package + '/'),
         'saved managed target identity differs')
    return {'user': user, 'serial': serial, 'parent_user': parent_user, 'uid': full_uid, 'package': package,
            'component': component_name, 'wire_bytes_sha256': sha(raw)}



# GeneralApp has its own preferences, selection and task journal. These bounded
# readers do not create a legacy background scope or grant App input authority.
def general_json(raw, maximum=4194304):
    need(type(raw) is bytes and 0 < len(raw) <= maximum, 'bounded GeneralApp document required')
    def pairs(rows):
        value = {}
        for key, item in rows:
            need(key not in value, 'duplicate GeneralApp JSON key')
            value[key] = item
        return value
    value = json.loads(raw.decode('utf-8', 'strict'), object_pairs_hook=pairs,
                       parse_constant=lambda _: need(False, 'nonfinite GeneralApp JSON'))
    need(type(value) is dict, 'GeneralApp document must be an object')
    return value


class GeneralWire:
    """Canonical read-only Java DataOutput wire; never an installation capability."""
    def __init__(self, wire, maximum=32768):
        need(type(wire) is str and 0 < len(wire) <= maximum and re.fullmatch('[A-Za-z0-9_-]+', wire)
             and len(wire) % 4 != 1, 'GeneralApp canonical wire required')
        self.raw = base64.b64decode(wire + '=' * ((-len(wire)) % 4), altchars=b'-_', validate=True)
        need(base64.urlsafe_b64encode(self.raw).rstrip(b'=').decode('ascii') == wire, 'GeneralApp wire is noncanonical')
        self.position = 0

    def number(self, count):
        need(self.position + count <= len(self.raw), 'GeneralApp wire truncated')
        raw = self.raw[self.position:self.position + count]
        self.position += count
        return int.from_bytes(raw, 'big', signed=True)

    def text(self):
        count = self.number(2)
        need(0 <= count <= 32767 and self.position + count <= len(self.raw), 'GeneralApp string truncated')
        raw = self.raw[self.position:self.position + count]
        self.position += count
        # Java modified UTF-8 encodes UTF-16 surrogate pairs separately.
        decoded = raw.decode('utf-8', 'surrogatepass').encode('utf-16-be', 'surrogatepass').decode('utf-16-be', 'strict')
        units = decoded.encode('utf-16-be')
        canonical = bytearray()
        for pos in range(0, len(units), 2):
            code = int.from_bytes(units[pos:pos + 2], 'big')
            if 1 <= code <= 127:
                canonical.append(code)
            elif code <= 2047:
                canonical.extend((192 | (code >> 6), 128 | (code & 63)))
            else:
                canonical.extend((224 | (code >> 12), 128 | ((code >> 6) & 63), 128 | (code & 63)))
        need(bytes(canonical) == raw and '\x00' not in decoded, 'GeneralApp modified UTF encoding differs')
        return decoded

    def end(self):
        need(self.position == len(self.raw), 'GeneralApp wire has trailing data')


def general_profile_prefix(reader, schema):
    need(reader.text() == schema, 'GeneralApp installation domain differs')
    result = {'schema': schema, 'user': reader.number(4), 'serial': reader.number(8),
              'parent_user': reader.number(4), 'user_type': reader.text(),
              'uid': reader.number(4), 'package': reader.text(), 'component': reader.text(),
              'version_code': reader.number(8)}
    package = result['package']
    need(result['user'] == 10 and result['serial'] >= 0 and result['parent_user'] == 0
         and result['user_type'] == 'android.os.usertype.profile.MANAGED'
         and result['uid'] // 100000 == 10 and 10000 <= result['uid'] % 100000 < 90000
         and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', package)
         and not package.startswith('org.trillionnium.hepta')
         and result['component'].startswith(package + '/') and len(result['component']) <= 512
         and re.fullmatch(r'[A-Za-z_$][A-Za-z0-9_.$]*', result['component'][len(package) + 1:])
         and result['version_code'] > 0, 'GeneralApp exact work-profile installation identity differs')
    return result


def general_choice_identity(wire):
    wrapper = GeneralWire(wire)
    need(wrapper.text() == 'hepta.general-app-target.v1', 'GeneralApp target wrapper differs')
    kind, target_wire, choice_wire = wrapper.text(), wrapper.text(), wrapper.text()
    wrapper.end()
    need(kind in ('profile-v1', 'explicit-v2'), 'GeneralApp target kind differs')
    schema = 'hepta.profile-target.v1' if kind == 'profile-v1' else 'hepta.explicit-profile-target.v2'
    reader = GeneralWire(target_wire, 16384)
    target = general_profile_prefix(reader, schema)
    known = ('ctrip.android.view', 'com.xiaomi.shop', 'com.motorola.stylus')
    need((target['package'] in known) == (kind == 'profile-v1')
         and target['package'] not in ('com.android.shell', 'com.google.android.permissioncontroller',
                                      'com.android.permissioncontroller'), 'GeneralApp target domain/package differs')
    count = reader.number(4)
    need(1 <= count <= 32, 'GeneralApp APK set bound differs')
    apks = []
    for _ in range(count):
        key, digest = reader.text(), reader.text()
        need((key == 'base' or re.fullmatch(r'split:[A-Za-z0-9_.-]{1,128}', key))
             and re.fullmatch('[0-9a-f]{64}', digest), 'GeneralApp APK identity differs')
        apks.append((key, digest))
    need(apks == sorted(apks) and len(dict(apks)) == len(apks) and 'base' in dict(apks),
         'GeneralApp APK set is noncanonical')
    count = reader.number(4)
    need(1 <= count <= 4, 'GeneralApp signer count differs')
    signers = [reader.text() for _ in range(count)]
    need(signers == sorted(set(signers)) and all(re.fullmatch('[0-9a-f]{64}', x) for x in signers),
         'GeneralApp signers are noncanonical')
    reader.end()
    target.update(wire_bytes_sha256=sha(reader.raw), apk_hashes=dict(apks), signer_sha256=signers)
    if kind == 'profile-v1':
        need(choice_wire == '', 'legacy profile cannot adopt an additional catalogue choice')
        label = {'ctrip.android.view':'携程','com.motorola.stylus':'Moto笔记','com.xiaomi.shop':'小米商城'}[target['package']]
    else:
        choice = GeneralWire(choice_wire, 4096)
        prefix = general_profile_prefix(choice, 'hepta.explicit-profile-choice.v2')
        label = choice.text()
        choice.end()
        need(0 < len(label.encode('utf-16-be')) // 2 <= 200
             and not any(ord(c) < 32 or 127 <= ord(c) <= 159 for c in label),
             'GeneralApp catalogue label differs')
        need(all(prefix[key] == target[key] for key in prefix if key != 'schema'),
             'GeneralApp catalogue choice and installation differ')
    return {'kind': kind, 'choice_wire': wire, 'target_wire': target_wire, 'target': target,
            'target_sha256': target['wire_bytes_sha256'], 'selected_label': label}



GENERAL_TASK_BUDGETS = {
    'standard_5m_20r': (300000, 20),
    'extended_10m_40r': (600000, 40),
}
GENERAL_BUDGET_LABELS = {
    '任务时限：5分钟 · 最多20轮': 'standard_5m_20r',
    '任务时限：10分钟 · 最多40轮': 'extended_10m_40r',
}


def general_task_budget(budget_id):
    need(type(budget_id) is str and budget_id in GENERAL_TASK_BUDGETS,
         'GeneralApp budget id is not one of the two initial task choices')
    ttl, rounds = GENERAL_TASK_BUDGETS[budget_id]
    domain = 'hepta.general-app-budget.v1'
    digest = sha((domain + '\n' + budget_id + '\n' + str(ttl) + '\n' + str(rounds)).encode('utf-8'))
    return {'schema': domain, 'budget_id': budget_id, 'budget_sha256': digest,
            'lease_ttl_ms': ttl, 'max_model_rounds': rounds}


def general_budget_for_seconds(seconds):
    need(type(seconds) is int and seconds in (300, 600),
         'GeneralApp business seconds must select exactly 300 or 600')
    return general_task_budget('standard_5m_20r' if seconds == 300 else 'extended_10m_40r')


def general_budget_preferences(raw):
    values = {} if raw is None else preferences(raw)
    if raw is not None:
        nodes = [n for n in ET.fromstring(raw) if n.get('name') == 'budget_id']
        need(len(nodes) <= 1 and all(n.tag == 'string' for n in nodes),
             'GeneralApp saved budget id must be one string preference')
    return general_task_budget(values.get('budget_id', 'standard_5m_20r'))


def general_record_budget(value, state, journal=False):
    need(type(value) is dict, 'GeneralApp budget record must be an object')
    saved = state.get('start_settings', {})
    need(type(saved) is dict, 'GeneralApp frozen Start settings malformed')
    expected = saved.get('task_budget')
    present = ('budget_id' in value, 'budget_sha256' in value)
    if not any(present):
        legacy_limits = ('lease_ttl_ms' in value, 'max_model_rounds' in value)
        if any(legacy_limits):
            need(all(legacy_limits) and type(value.get('lease_ttl_ms')) is int
                 and type(value.get('max_model_rounds')) is int
                 and value['lease_ttl_ms'] == 300000 and value['max_model_rounds'] == 20,
                 'GeneralApp legacy record must retain its exact original five-minute/20-round limits')
        need(expected is None, 'GeneralApp new Start cannot adopt a legacy unbudgeted record')
        return None
    need(all(present), 'GeneralApp budget id and hash must both be present')
    budget = general_task_budget(value['budget_id'])
    need(value['budget_sha256'] == budget['budget_sha256'],
         'GeneralApp budget hash differs from its canonical initial choice')
    if not journal:
        need(type(value.get('lease_ttl_ms')) is int and type(value.get('max_model_rounds')) is int
             and value['lease_ttl_ms'] == budget['lease_ttl_ms']
             and value['max_model_rounds'] == budget['max_model_rounds'],
             'GeneralApp record duration/round limit differs from its budget hash')
    if expected is not None:
        need(expected == budget, 'GeneralApp task budget differs from the frozen Start choice')
    return budget


def general_intent_sha256(owner_sha256, budget):
    if budget is None:
        return sha(('hepta.general-app-intent.v1\n' + owner_sha256).encode('utf-8'))
    return sha(('hepta.general-app-intent.v2\n' + owner_sha256 + '\n'
                + budget['budget_sha256']).encode('utf-8'))


def require_business_admission(state, settings, seconds, now=None):
    if state.get('selection_mode') == 'web-helper':
        need(seconds == 480, 'original Web 480-second task budget required')
    need(type(seconds) is int, 'business duration must be integer seconds')
    budget = None
    if state.get('selection_mode') == 'general':
        declared = general_budget_for_seconds(seconds)
        need(type(settings) is dict and settings.get('task_budget') == declared,
             'business seconds differ from the App saved initial task budget')
        budget = declared
    else:
        need(1 <= seconds <= 600, 'business seconds outside original range')
    now = time.monotonic() if now is None else now
    remaining = 900 - (now - state['host_started_monotonic'])
    need(remaining > seconds + 120,
         'original helper lifetime lacks the selected task plus cleanup budget; release and create a fresh outer UI')
    return budget


def general_journal_identity(journal, state):
    fields = {'schema', 'capability', 'task_id', 'generation', 'owner_uid', 'boot_count',
        'created_elapsed_ms', 'expires_elapsed_ms', 'choice_wire', 'target_wire', 'target_sha256',
        'scope_wire', 'scope_sha256', 'state', 'spawn_attempted', 'launch_attempted', 'display_id',
        'last_response', 'retained_nonce_sha256', 'owner_instruction', 'owner_sha256', 'intent_sha256',
        'authorization_sha256', 'model_begin_attempted', 'model_cleanup'}
    need(type(journal) is dict, 'GeneralApp journal must be an object')
    v2 = journal.get('schema') == 'hepta.general-app-session.v2'
    need(set(journal) == fields | ({'budget_id', 'budget_sha256'} if v2 else set())
         and journal.get('schema') in ('hepta.general-app-session.v1', 'hepta.general-app-session.v2')
         and journal['capability'] == 'selected_owned_app_agent.v1', 'GeneralApp journal domain differs')
    budget = general_record_budget(journal, state, journal=True)
    need((budget is not None) == v2, 'GeneralApp journal schema and budget presence differ')
    owner = state['instruction_sha256']
    need(journal['owner_instruction'] == state['instruction'] and journal['owner_sha256'] == owner
         and sha(state['instruction'].encode()) == owner
         and journal['intent_sha256'] == general_intent_sha256(owner, budget),
         'GeneralApp journal belongs to another instruction')
    need(re.fullmatch('[0-9a-f]{32}', str(journal['task_id']))
         and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', str(journal['generation']))
         and type(journal['owner_uid']) is int and journal['owner_uid'] == 10481
         and type(journal['boot_count']) is int and journal['boot_count'] >= 0
         and type(journal['display_id']) is int and (journal['display_id'] == -1 or journal['display_id'] > 1)
         and journal['state'] in ('RESERVED', 'STARTING', 'ACTIVE', 'CLOSING', 'CLEANUP_UNKNOWN', 'RELEASED'),
         'GeneralApp journal task/owner/display identity differs')
    created, expires = journal['created_elapsed_ms'], journal['expires_elapsed_ms']
    need(type(created) is int and type(expires) is int and created >= 0 and expires - created == (300000 if budget is None else budget['lease_ttl_ms']),
         'GeneralApp original task lifetime differs')
    need(all(type(journal[key]) is bool for key in ('spawn_attempted', 'launch_attempted', 'model_begin_attempted'))
         and (not journal['launch_attempted'] or journal['spawn_attempted'] and journal['display_id'] > 1)
         and all(re.fullmatch('[0-9a-f]{64}', str(journal[key]))
                 for key in ('authorization_sha256', 'retained_nonce_sha256', 'scope_sha256'))
         and (journal['model_cleanup'] is None or type(journal['model_cleanup']) is dict),
         'GeneralApp journal flags/digests differ')
    selected = general_choice_identity(journal['choice_wire'])
    need(selected['target_wire'] == journal['target_wire'] and selected['target_sha256'] == journal['target_sha256'],
         'GeneralApp journal installation wire/hash differs')
    scope = GeneralWire(journal['scope_wire'], 16384)
    need(scope.text() == 'hepta.public-own-group.scope.v1', 'GeneralApp independent scope domain differs')
    wanted = [journal['task_id'], owner, journal['generation'], selected['target_sha256']]
    need([scope.text() for _ in range(4)] == wanted
         and [scope.number(4) for _ in range(3)] == [10481, 10, journal['boot_count']]
         and [scope.number(8) for _ in range(2)] == [created, expires], 'GeneralApp independent scope identity differs')
    scope.end()
    need(sha(scope.raw) == journal['scope_sha256'], 'GeneralApp independent scope hash differs')
    reply = journal['last_response']
    need(reply is None or type(reply) is dict, 'GeneralApp broker response differs')
    if reply is not None:
        need(reply.get('generation') == journal['generation']
             and reply.get('profile_target_wire') == selected['target_wire']
             and reply.get('display_scope_sha256') == journal['scope_sha256']
             and (journal['display_id'] == -1 or reply.get('display_id') == journal['display_id']),
             'GeneralApp broker response belongs to another scope')
    return {'task_id': journal['task_id'], 'generation': journal['generation'],
            'target_wire': selected['target_wire'], 'target': selected['target'],
            'choice_wire': journal['choice_wire'], 'owner_sha256': owner, 'scope_sha256': journal['scope_sha256'],
            'state': journal['state'], 'display_id': journal['display_id'], 'task_budget': budget, 'selected_label': selected['selected_label']}




CONTROLLER_HANDOFF_PIN = {'bytes': 22541, 'sha256': 'c1af812beb523814f80c95799f7813150b4ba2164523b3623a88ec5d9bf6ce28'}
_controller_handoff_module = None

def controller_handoff_api():
    global _controller_handoff_module
    if _controller_handoff_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_controller_handoff.py'
        raw = regular(path, CONTROLLER_HANDOFF_PIN['bytes'])
        need(len(raw) == CONTROLLER_HANDOFF_PIN['bytes'] and sha(raw) == CONTROLLER_HANDOFF_PIN['sha256'],
             'Controller runtime handoff reader source changed')
        value = types.ModuleType('ordinary_controller_handoff')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_identity_reader(general_journal_identity)
        _controller_handoff_module = value
    return _controller_handoff_module

OWNER_PRESELECTION_PIN = {'bytes': 32585, 'sha256': '5518dece50308f719b5fe0bb0998766895d53241f45ed7f93d0ea83b924af97d'}
_owner_preselection_module = None

def owner_preselection_api():
    global _owner_preselection_module
    if _owner_preselection_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_owner_preselection.py'
        raw = regular(path, OWNER_PRESELECTION_PIN['bytes'])
        need(len(raw) == OWNER_PRESELECTION_PIN['bytes'] and sha(raw) == OWNER_PRESELECTION_PIN['sha256'],
             'Owner preselection reader source changed')
        value = types.ModuleType('ordinary_owner_preselection')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_legacy_reader(controller_handoff_api())
        _owner_preselection_module = value
    return _owner_preselection_module

GENERAL_READ_RESULT_PIN = {'bytes': 77069, 'sha256': 'aec3c0f6fc7ef635b6ac3bb68518d94966b21cdad4c3e87e1027896e4d0c8231'}
_general_read_result_module = None

def general_read_result_api():
    global _general_read_result_module
    if _general_read_result_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_general_read.py'
        raw = regular(path, GENERAL_READ_RESULT_PIN['bytes'])
        need(len(raw) == GENERAL_READ_RESULT_PIN['bytes'] and sha(raw) == GENERAL_READ_RESULT_PIN['sha256'],
             'General literal read result consumer source changed')
        value = types.ModuleType('ordinary_general_read')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        value.configure_identity_reader(general_journal_identity)
        value.configure_grounding_notes(notally_workflow_api())
        _general_read_result_module = value
    return _general_read_result_module


SHOPPING_TRANSACTION_PIN = {'bytes': 40325, 'sha256': 'd2e7ccafa1170b43e1bd6db536223b410abc85a6da8c371a031b16a0b7a2537a'}
_shopping_transaction_module = None

def shopping_transaction_api():
    global _shopping_transaction_module
    if _shopping_transaction_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_shopping_transaction.py'
        raw = regular(path, 65536)
        need(len(raw) == SHOPPING_TRANSACTION_PIN['bytes'] and sha(raw) == SHOPPING_TRANSACTION_PIN['sha256'],
             'Shopping transaction consumer source changed')
        value = types.ModuleType('ordinary_shopping_transaction')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        _shopping_transaction_module = value
    return _shopping_transaction_module



SHOPPING_PREVIEW_PIN = {'bytes': 79031, 'sha256': '53004712c2ea0cbc2ec47b8e0644e58932fb93749cb348643c422a262030a8d9'}
_shopping_preview_module = None

def shopping_preview_api():
    global _shopping_preview_module
    if _shopping_preview_module is None:
        path = Path(__file__).resolve().parent / 'ordinary_shopping_preview.py'
        raw = regular(path, SHOPPING_PREVIEW_PIN['bytes'])
        need(len(raw) == SHOPPING_PREVIEW_PIN['bytes'] and sha(raw) == SHOPPING_PREVIEW_PIN['sha256'],
             'Shopping preview consumer source changed')
        value = types.ModuleType('ordinary_shopping_preview_pinned')
        exec(compile(raw, str(path), 'exec'), value.__dict__)
        _shopping_preview_module = value
    return _shopping_preview_module


def reconcile_shopping_preview(data, state, identity, owner, terminal, control, validate_runtime):
    """Business reconstruction only; original runtime/cleanup evidence is unchanged."""
    if terminal is None or not shopping_preview_api().applies(terminal, state):
        return
    control['goal_verified'] = False
    control['shopping_preview_proof'] = None
    control['shopping_preview_proof_error'] = None
    if validate_runtime:
        try:
            proof = shopping_preview_api().validate(data, state, identity, owner, terminal, control,
                                                    general_read_result_api())
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_preview:
            control['shopping_preview_proof_error'] = str(invalid_preview)
        else:
            control['shopping_preview_proof'] = proof
            control['goal_verified'] = proof.get('verified') is True
    else:
        control['shopping_preview_proof_error'] = 'not evaluated during cleanup-only runtime observation'


def collect_shopping_preview_originals(state, data, terminal, capture):
    """Expand only typed current-task receipts, then their three original PNGs."""
    api = shopping_preview_api()
    seen = set()
    total = 0
    for expansion in range(3):
        linked = api.paths_for(terminal, state['general_task_id'], data)
        pending = [path for path in linked if path not in seen]
        if not pending:
            break
        for relative in pending:
            api.need(api.allowed_path(relative, state), 'COLLECT_SAME_TASK_PATH')
            binary = api.binary_path(relative)
            record = data['files'].get(relative)
            if record is None or ('original_base64' if binary else 'original_utf8') not in record:
                record = capture(relative, shopping_preview_original=True, general_read_original=not binary)
            api.need(type(record) is dict and type(record.get('bytes')) is int and record['bytes'] > 0,
                     'COLLECT_ORIGINAL_MISSING')
            api.need(record['bytes'] <= (api.MAX_BINARY_BYTES if binary else api.MAX_RECORD_BYTES),
                     'COLLECT_ORIGINAL_BOUND')
            seen.add(relative)
            total += record['bytes']
            api.need(len(seen) <= api.MAX_FILES and total <= api.MAX_LINKED_BYTES, 'COLLECT_TOTAL_BOUND')
    api.need(set(api.paths_for(terminal, state['general_task_id'], data)) <= seen,
             'COLLECT_LINK_EXPANSION_INCOMPLETE')


SINGLE_AX_PIN = {'bytes': 41918, 'sha256': '3fd7eae999af8ff66786a637766eae8cfd31df77aa4ce698c9cf59e325f193ff'}
SINGLE_AX_MINI_PIN = {'bytes': 96158, 'sha256': '960bdb32bec3160b72afd1f167c86ed433d8ad024658f6ae6cd10201bea74b7c'}
SINGLE_AX_MINI_INPUT_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/mini/ACTUAL-INPUTS.json', 'bytes': 292501, 'sha256': '734b87367ba75d1bae953c1601edf5bb80ce3e7e14c1476b4de9d3cea0ee880c'}
_single_ax_module = None
_single_ax_mini_module = None
def single_ax_read_api():
    global _single_ax_module
    if _single_ax_module is None:
        path=Path(__file__).resolve().parent/'ordinary_single_ax_read.py'
        raw=regular(path,SINGLE_AX_PIN['bytes'])
        need(len(raw)==SINGLE_AX_PIN['bytes'] and sha(raw)==SINGLE_AX_PIN['sha256'],'Single AX consumer source changed')
        value=types.ModuleType('ordinary_single_ax_read_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        native=native_tool_receipts_api()
        value.configure(general_read_result_api(),native,litert_cleanup_api())
        native.configure_single_ax(value)
        _single_ax_module=value
    return _single_ax_module

def single_ax_mini_api():
    global _single_ax_mini_module
    if _single_ax_mini_module is None:
        pin=SINGLE_AX_MINI_INPUT_PIN
        need(type(pin) is dict and set(pin)=={'path','bytes','sha256'},'Single AX Mini actual installed binding pending')
        config_raw=regular(Path(pin['path']),292501)
        need(len(config_raw)==pin['bytes'] and sha(config_raw)==pin['sha256'],'Single AX Mini fixed artifact input changed')
        inputs=general_json(config_raw,292501)
        path=Path(__file__).resolve().parent/'ordinary_single_ax_mini.py'
        raw=regular(path,SINGLE_AX_MINI_PIN['bytes'])
        need(len(raw)==SINGLE_AX_MINI_PIN['bytes'] and sha(raw)==SINGLE_AX_MINI_PIN['sha256'],'Single AX Mini original bridge changed')
        value=types.ModuleType('ordinary_single_ax_mini_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(single_ax_read_api(),inputs)
        value.configure_grounding(general_read_result_api())
        general_read_result_api().configure_mini_receipts(value)
        single_ax_read_api().configure(general_read_result_api(),mini=value)
        _single_ax_mini_module=value
    return _single_ax_mini_module

def collect_single_ax_originals(phone,state,data,terminal,out,label,capture):
    api=single_ax_read_api()
    api.context(data,state,terminal,collect=True)
    seen=set();total=0
    for expansion in range(3):
        paths=api.paths_for(data,state,terminal)
        pending=[p for p in paths if p not in seen]
        if not pending:break
        for relative in pending:
            api.need(api.allowed_path(relative,state),'SINGLE_AX_SAME_TASK_TYPED_PATH')
            record=data['files'].get(relative)
            if record is None or 'original_utf8' not in record:
                record=capture(relative,general_read_original=True)
            api.need(record is not None,'SINGLE_AX_ORIGINAL_MISSING')
            seen.add(relative);total+=record['bytes']
            api.need(len(seen)<=api.MAX_FILES and total<=api.MAX_LINKED_BYTES,'SINGLE_AX_LINKED_BOUND')
    api.need(set(api.paths_for(data,state,terminal))<=seen,'SINGLE_AX_LINK_EXPANSION_INCOMPLETE')
    for row in api.rows(terminal,state['general_task_id']):
        api.source(data,state,terminal,row['model_run_id'],collect=True)
    if state['expected_profile'] in ('qwen3.5-4b-q4_0','lfm3-1.7b-qad-q4_0'):
        native=native_tool_receipts_api();run=api.rows(terminal,state['general_task_id'])[-1]['model_run_id'];count=0
        for relative in native.native_paths(data,state,terminal,[run]):
            origin=native.origin(data,state,terminal,relative)
            record=capture(relative,native_tool_origin=origin);native.finish(origin,record)
            count+=record['bytes'];native.need(count<=native.MAX_LINKED_BYTES,'SINGLE_AX_NATIVE_BYTES_BOUND')
    elif state['expected_profile']=='minicpm47-35b-a3b-mobi047':
        single_ax_mini_api().collect(phone,state,data,terminal,out,label)


# Optional HOST acceptance for one un-named note task. This is never an App
# selection command, input authorization, or a rewritten STATE.target_package.
NOTE_TARGET_PACKAGES = ('com.motorola.stylus', 'com.philkes.notallyx')
NOTE_TARGET_RUNTIME = {'schema':'hepta.local-runtime.v2','model_profile':'qwen3.5-4b-q4_0',
                       'compute':'npu','context_tokens':8192,'threads':4}

def note_target_json(raw, maximum=65536):
    need(type(raw) is bytes and 0 < len(raw) <= maximum, 'note declaration/original byte bound')
    def pairs(items):
        value = {}
        for key, item in items:
            need(key not in value, 'duplicate note declaration/original key')
            value[key] = item
        return value
    def invalid(value):
        raise ValueError('nonfinite note declaration/original number')
    value = json.loads(raw.decode('utf-8','strict'), object_pairs_hook=pairs, parse_constant=invalid)
    need(type(value) is dict, 'note declaration/original object required')
    return value

def note_target_reference(ref, maximum=262144):
    need(type(ref) is dict and set(ref) == {'path','bytes','sha256'}
         and type(ref['bytes']) is int and 0 < ref['bytes'] <= maximum
         and re.fullmatch('[0-9a-f]{64}', str(ref['sha256'])), 'bounded exact note source pin')
    raw = regular(ref['path'], maximum)
    need(len(raw) == ref['bytes'] and sha(raw) == ref['sha256'], 'note source pin changed')
    return raw

def note_target_declaration(value, state, sources=False):
    need(type(value) is dict and set(value) == {'schema','owner_sha256','phone_boot','apk_sha256','targets'}
         and value['schema'] == 'hepta.ordinary-note-target-declaration.v1'
         and value['owner_sha256'] == state['instruction_sha256'] == sha(state['instruction'].encode())
         and value['apk_sha256'] == state['apk_sha256']
         and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',str(value['phone_boot']))
         and state.get('phone_boot') in (None,value['phone_boot'])
         and state.get('selection_mode') == 'general' and state.get('target_user') == 10
         and state.get('target_package') in NOTE_TARGET_PACKAGES
         and state.get('expected_profile') == 'qwen3.5-4b-q4_0' and state.get('expected_compute') == 'npu',
         'exact original note owner, boot, APK and Qwen expectation required')
    rows = value['targets']
    need(type(rows) is list and len(rows) == 2, 'exact two declared note installations required')
    result = []
    for row in rows:
        need(type(row) is dict and set(row) == {'choice_wire','source','source_field'}, 'closed note installation row')
        selected = general_choice_identity(row['choice_wire'])
        need(selected['target']['package'] in NOTE_TARGET_PACKAGES, 'only the two declared note packages')
        need(row['source_field'] in ('choice_wire','selection_wire'), 'only original installation fields')
        if sources:
            origin = note_target_json(note_target_reference(row['source']),262144)
            need(origin.get(row['source_field']) == row['choice_wire']
                 and (row['source_field'] == 'choice_wire' and origin.get('schema') in
                      ('hepta.general-app-session.v1','hepta.general-app-session.v2')
                      or row['source_field'] == 'selection_wire' and origin.get('schema') == 'hepta.general-app-preference.v1')
                 and origin.get('target_sha256') == selected['target_sha256'],
                 'declaration must retain the exact original installation wire/hash')
        result.append(selected)
    need(tuple(row['target']['package'] for row in result) == NOTE_TARGET_PACKAGES
         and len({row['target']['uid'] for row in result}) == 2
         and len({row['target_sha256'] for row in result}) == 2,
         'ordered distinct Moto and Notally full installation identities required')
    return result

def freeze_note_target_set(path, state, session):
    need(not state.get('start_attempted') and not state.get('business_start_observed')
         and state.get('business_task_id') is None and state.get('note_target_set') is None,
         'note acceptance may only be declared during new create before Start')
    raw = regular(path,65536)
    declaration = note_target_json(raw)
    rows = note_target_declaration(declaration,state,sources=True)
    body = {'schema':'hepta.ordinary-note-target-set.v1','session_id':state['session_id'],
            'owner_sha256':state['instruction_sha256'],'host_boot':state['host_boot'],
            'apk_sha256':state['apk_sha256'],'created_host_monotonic':state['host_started_monotonic'],
            'declaration_source':{'path':str(path),'bytes':len(raw),'sha256':sha(raw)},
            'declaration':declaration,'installations':rows,'frozen_before_start':True,
            'changes_app_selection':False,'grants_action_authority':False}
    destination = session / 'NOTE-TARGET-SET.json'
    put(destination,encoded(body))  # Create only. The original declared source remains evidence.
    state['note_target_set'] = reference(destination)

def note_target_set(state, require_started=False, sources=False):
    ref = state.get('note_target_set')
    if ref is None:
        return None
    body = note_target_json(note_target_reference(ref,65536))
    need(set(body) == {'schema','session_id','owner_sha256','host_boot','apk_sha256','created_host_monotonic',
                      'declaration_source','declaration','installations','frozen_before_start',
                      'changes_app_selection','grants_action_authority'}
         and body['schema'] == 'hepta.ordinary-note-target-set.v1'
         and body['session_id'] == state['session_id'] and body['owner_sha256'] == state['instruction_sha256']
         and body['host_boot'] == state['host_boot'] and body['apk_sha256'] == state['apk_sha256']
         and body['created_host_monotonic'] == state['host_started_monotonic']
         and body['frozen_before_start'] is True and body['changes_app_selection'] is False
         and body['grants_action_authority'] is False, 'same create-frozen note acceptance owner required')
    rows = note_target_declaration(body['declaration'],state,sources=sources)
    need(rows == body['installations'], 'declared note identity projection changed')
    if require_started:
        saved = state.get('start_settings')
        need(state.get('start_attempted') is True and state.get('released') is not True
             and type(saved) is dict and saved.get('note_target_set') == ref
             and saved.get('general_automatic') is True and saved.get('current_runtime') == NOTE_TARGET_RUNTIME
             and state.get('phone_boot') == body['declaration']['phone_boot'],
             'the original Start must have frozen this automatic Qwen note set')
    return body

def note_target_declared(state, package):
    # Callback for the two pinned consumers. It only admits their existing
    # same-task evidence reads; their original native origin object stays intact.
    if state.get('note_target_set') is None:
        return state.get('target_package') == package
    body = note_target_set(state,require_started=True)
    return package in NOTE_TARGET_PACKAGES and any(row['target']['package'] == package for row in body['installations'])

def note_selected_identity(state, identity):
    body = note_target_set(state,require_started=True)
    need(body is not None and type(identity) is dict, 'declared note identity required')
    matches = [row for row in body['installations'] if row['choice_wire'] == identity.get('choice_wire')
               and row['target_wire'] == identity.get('target_wire') and row['target'] == identity.get('target')]
    need(len(matches) == 1, 'selected note installation is outside the original complete set')
    return matches[0]

def note_selection_original(data, relative):
    record = data['files'].get(relative)
    need(type(record) is dict and type(record.get('original_utf8')) is str, 'complete original note selection record required')
    raw = record['original_utf8'].encode('utf-8','strict')
    need(record.get('bytes') == len(raw) and record.get('sha256') == sha(raw), 'note selection original bytes/hash differ')
    value = note_target_json(raw,262144)
    need(value == record.get('value'), 'note selection original/value join differs')
    return value, {'path':relative,'bytes':len(raw),'sha256':sha(raw)}

def note_selection_compact(value):
    # Android libcore JSONStringer escapes every solidus and retains U+2028/2029.
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('/','\\/')

def note_selection_prompt(owner,owner_sha,selection_id,catalogue_sha,candidates):
    compact=[]
    for row in candidates:
        item={k:row[k]for k in ('candidate_id','label','package')}
        if row['structured_tools']:item['structured_tools']=row['structured_tools']
        compact.append(item)
    return note_selection_compact({'schema':'hepta.general-app-selection-prompt.v2','selection_id':selection_id,
        'original_user_instruction':owner,'owner_sha256':owner_sha,'catalogue_sha256':catalogue_sha,
        'work_profile_user':10,'candidate_scope':'complete_catalogue','catalogue_candidate_count':len(candidates),
        'candidates':compact,'selection_only_no_app_opened':True}).encode()

def note_selection_grammar(selection_id, ids):
    def literal(s):return '"'+s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')+'"'
    # DecisionGrammar.jsonText is deliberately distinct from platform JSONObject.
    def j(s):return literal(json.dumps(s,ensure_ascii=False,separators=(',',':')).replace('\u2028','\\u2028').replace('\u2029','\\u2029'))
    def field(k,v):return j(k)+' ws '+literal(':')+' ws '+v
    comma=' ws '+literal(',')+' ws '
    start=literal('{')+' ws '+field('selection_id',j(selection_id))+comma
    end=comma+field('reason','reason-string')+' ws '+literal('}')
    return ('root ::= ws (selected | unselected) ws\n'
        +'selected ::= '+start+field('status',j('selected'))+comma+field('candidate_id','('+' | '.join(j(x)for x in ids)+')')+end+'\n'
        +'unselected ::= '+start+field('status','('+j('ambiguous')+' | '+j('unavailable')+')')+comma+field('candidate_id',literal('null'))+end+'\n'
        +'reason-string ::= '+literal('"')+' json-char{1,96} '+literal('"')+'\n'
        +'json-char ::= [^"\\\\\\x00-\\x1F] | '+literal('\\')+' ["\\\\/bfnrt]\n'
        +'ws ::= [ \\t\\n\\r]{0,8}\n')

def validate_note_model_selection(data,state,identity,owner,terminal):
    chosen = note_selected_identity(state,identity)
    task = state['general_task_id'];prefix = 'files/general-app-routing-v1/'+task+'/'
    offer, op = note_selection_original(data,prefix+'OFFER.json')
    model, mp = note_selection_original(data,prefix+'MODEL.json')
    need(type(owner) is dict and type(terminal) is dict and owner.get('task_id') == terminal.get('task_id') == task
         and owner.get('owner') == state['instruction'] and owner.get('owner_sha256') == state['instruction_sha256']
         and owner.get('target_wire') == identity['target_wire'] and owner.get('model_profile') == 'qwen3.5-4b-q4_0'
         and owner.get('compute') == 'npu', 'original note owner and actual target must agree')
    sid=offer.get('selection_id');catalogue=offer.get('candidates')
    need(offer.get('schema') == 'hepta.general-app-selection-offer.v1' and offer.get('task_id') == task
         and re.fullmatch('[0-9a-f]{32}',str(sid)) and offer.get('owner') == state['instruction']
         and offer.get('owner_sha256') == state['instruction_sha256']
         and offer.get('runtime_generation') == owner.get('runtime_generation') == terminal.get('runtime_generation')
         and offer.get('runtime_config_sha256') == owner.get('runtime_config_sha256') == state['start_settings']['files']['runtime']['sha256']
         and offer.get('catalogue_source') == 'installed_work_profile_launcher_catalogue'
         and offer.get('model_or_screen_selected_target') is False and offer.get('grants_action_authority') is False
         and type(catalogue) is list and 2 <= len(catalogue) <= 128,
         'complete original current-owner catalogue required')
    need(sha(note_selection_compact(catalogue).encode()) == offer.get('catalogue_sha256'), 'complete catalogue hash differs')
    compact=[];seen=set()
    for index,row in enumerate(catalogue):
        need(type(row) is dict and set(row) == {'candidate_id','label','package','user_id','component','uid','version_code',
                    'catalogue_identity_sha256','structured_tools','capability_installation_sha256'}
             and row['candidate_id'] == 'a%03d'%index and row['user_id'] == 10
             and type(row['uid']) is int and row['uid']//100000 == 10
             and type(row['label']) is str and 0 < len(row['label'].encode('utf-16-be'))//2 <= 200
             and (row['package'],row['component']) not in seen, 'canonical complete catalogue rows required')
        seen.add((row['package'],row['component']))
        tools=row['structured_tools']
        need(type(tools) is list and len(tools)==len(set(tools)) and all(x in ('write_note','calculate','search_flights','search_products')for x in tools), 'catalogue tool values differ')
        item={k:row[k]for k in ('candidate_id','label','package')}
        if tools:item['structured_tools']=tools
        compact.append(item)
    declared=note_target_set(state,require_started=True)['installations'];selected_row=None
    for expected in declared:
        target=expected['target'];matched=[row for row in catalogue if row['package']==target['package'] and row['component']==target['component']]
        need(len(matched)==1,'declared note App is missing or duplicated in actual complete catalogue')
        row=matched[0];reader=GeneralWire(expected['choice_wire']);reader.text();reader.text();reader.text();additional=reader.text();reader.end()
        catalogue_identity=target['wire_bytes_sha256'] if expected['kind']=='profile-v1' else sha(GeneralWire(additional,4096).raw)
        need(row['uid']==target['uid'] and row['version_code']==target['version_code']
             and row['catalogue_identity_sha256']==catalogue_identity and row['capability_installation_sha256']==target['wire_bytes_sha256']
             and row['structured_tools']==['write_note'],'current catalogue must identify both fully registered note installations')
        if expected['choice_wire']==chosen['choice_wire']:selected_row=row
    prompt_raw=note_selection_prompt(state['instruction'],state['instruction_sha256'],sid,offer['catalogue_sha256'],catalogue)
    grammar=note_selection_grammar(sid,[r['candidate_id']for r in catalogue]).encode()
    need(model.get('schema')=='hepta.general-app-routing-model.v1' and model.get('task_id')==task and model.get('selection_id')==sid
         and re.fullmatch('[0-9a-f]{32}',str(model.get('model_run_id'))) and model.get('runtime_generation')==owner['runtime_generation']
         and model.get('runtime_config_sha256')==owner['runtime_config_sha256'] and model.get('model_profile')=='qwen3.5-4b-q4_0'
         and model.get('compute')=='npu' and model.get('grammar_schema')=='hepta.general-app-selection.v1'
         and model.get('grammar_sha256')==sha(grammar) and model.get('prompt_sha256')==sha(prompt_raw)
         and model.get('prompt_utf8_bytes')==len(prompt_raw) and len(prompt_raw)<=32768
         and model.get('image_captured') is False and model.get('external_model_used') is False and model.get('grants_action_authority') is False,
         'original local routing model must bind the complete un-named instruction prompt and grammar')
    raw=model.get('raw');ws=r'[ \t\r\n]{0,8}';reason=r'"(?:[^"\\\x00-\x1f\x7f]|\\["\\/bfnrt]){1,96}"'
    pattern=ws+r'\{'+ws+r'"selection_id"'+ws+':'+ws+r'"[0-9a-f]{32}"'+ws+','+ws+r'"status"'+ws+':'+ws+r'"selected"'+ws+','+ws+r'"candidate_id"'+ws+':'+ws+r'"a[0-9]{3}"'+ws+','+ws+r'"reason"'+ws+':'+ws+reason+ws+r'\}'+ws
    need(type(raw)is str and len(raw.encode())<=16384 and re.fullmatch(pattern,raw),'one exact selected model proposal required')
    proposal=note_target_json(raw.encode());selected=owner.get('application_selection')
    need(proposal['selection_id']==sid and proposal['candidate_id']==selected_row['candidate_id']
         and terminal.get('application_selection')==selected
         and type(selected)is dict and selected=={'schema':'hepta.general-app-model-selection.v1','task_id':task,
          'owner_sha256':state['instruction_sha256'],'selection_id':sid,'catalogue_sha256':offer['catalogue_sha256'],
          'candidate_id':selected_row['candidate_id'],'selection_wire':chosen['choice_wire'],'target_sha256':chosen['target_sha256'],
          'selected_user':10,'model_run_id':model['model_run_id'],'model_response_sha256':mp['sha256'],
          'model_or_screen_selected_target':True,'selection_source':'local_model_catalogue_proposal',
          'semantic_selection_independently_verified':False,'manual_preference_changed':False,
          'personal_or_physical_fallback':False,'external_model_used':False,'grants_action_authority':False},
         'original model proposal, application selection and actual declared lease must agree')
    return {'schema':'hepta.ordinary-unnamed-note-selection-proof.v1','declaration':state['note_target_set'],
            'task_id':task,'owner_sha256':state['instruction_sha256'],'target_sha256':chosen['target_sha256'],
            'package':chosen['target']['package'],'model_run_id':model['model_run_id'],'offer':op,'model':mp,
            'selected_from_complete_catalogue':True,'both_declared_installations_present':True,
            'state_target_package_unchanged':True,'changes_app_selection':False,'grants_action_authority':False,
            'native_hardware_execution_independently_verified':False}


def note_selection_read_path(relative, state):
    if state.get('note_target_set') is None:
        return False
    task = state.get('general_task_id')
    if (state.get('selection_mode') != 'general' or state.get('start_attempted') is not True
            or type(task) is not str or re.fullmatch('[0-9a-f]{32}', task) is None):
        return False
    note_target_set(state, require_started=True)
    return relative in tuple('files/general-app-routing-v1/' + task + '/' + name
                             for name in ('OFFER.json', 'MODEL.json'))


def general_read_path_allowed(relative, state):
    if state.get('selection_mode') != 'general':
        return False
    if general_detached_history_api().allowed_path(relative,state):
        return True
    if relative in ('shared_prefs/general-app-ui-v1.xml', 'files/general-app-choice.v1.json',
                    'files/general-app.active.v1.json'):
        return True
    task = state.get('general_task_id')
    if type(task) is not str or not re.fullmatch('[0-9a-f]{32}', task):
        return False
    fixed = tuple('files/general-app-routing-v1/' + task + '/' + name for name in ('REQUEST.json', 'RESULT.json', 'CATALOGUE-CLEANUP.json', 'CATALOGUE-FAILURE.json'))
    fixed += tuple('files/general-app-v1/' + task + '/' + name
                   for name in ('task-owner.json', 'RESULT.json', 'RESOURCE-RESULT.json', 'final-journal.json'))
    if relative in fixed or note_selection_read_path(relative, state):
        return True
    if owner_preselection_api().allowed_path(relative, state):
        return True
    for request in state.get('general_recovery_ids', []):
        if type(request) is str and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', request):
            prefix = 'files/general-app-v1/' + task + '/recovery-' + request + '/'
            if relative in tuple(prefix + name for name in ('original-journal.json', 'RESULT.json',
                    'absence-proof.json', 'completed-broker-origin.json', 'retired-owner-origin.json', 'before-retire.json', 'cleanup-attempt.json')):
                return True
    if (any(type(x) is str and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', x)
            for x in state.get('general_recovery_ids', []))
            and relative in tuple('files/general-app-v1/' + task + '/' + name for name in
                ('GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'))):
        return True
    if htp316_selected(state):
        return (htp316_note_api().allowed_path(relative,state)
                or controller_handoff_api().allowed_path(relative,state))
    if hcsn_jd_selected(state):
        return (hcsn_jd_api().allowed_path(relative,state)
                or controller_handoff_api().allowed_path(relative,state))
    if hcsn_flight_selected(state):
        return (hcsn_flight_api().allowed_path(relative,state)
                or controller_handoff_api().allowed_path(relative,state))
    return (moto_notes_api().allowed_path(relative, state)
            or notally_workflow_api().allowed_path(relative, state)
            or hcsn_note_api().allowed_path(relative, state)
            or hcsn_npu_note_api().allowed_path(relative, state)
            or product_workflow_api().allowed_path(relative, state)
            or calculator_workflow_api().allowed_path(relative, task)
            or flight_calendar_api().allowed_path(relative, task)
            or litert_cleanup_api().allowed_path(relative, state)
            or mini5_cleanup_api().allowed_path(relative, state)
            or general_read_result_api().allowed_path(relative, state)
            or single_ax_read_api().allowed_path(relative, state)
            or shopping_preview_api().allowed_path(relative, state)
            or controller_handoff_api().allowed_path(relative, state))

def general_start_settings(phone, state, out, label):
    need(state.get('target_user') == 10 and state.get('expected_profile')
         and state.get('expected_compute') in ('gpu', 'npu'), 'general mode requires explicit work-profile target and local runtime expectations')
    raw = phone.private('shared_prefs/general-app-ui-v1.xml', True)
    settings = {} if raw is None else preferences(raw)
    budget = general_budget_preferences(raw)
    need(settings.get('enabled', True) is True and type(settings.get('automatic_target', True)) is bool,
         'GeneralApp mode is disabled or target mode malformed')
    path = out / (label + '-general-preferences.json' if raw is None else label + '-general-preferences.xml')
    put(path, encoded({'schema': 'hepta.general-app-preferences-absence.v1', 'present': False,
                       'enabled_default': True, 'automatic_target_default': True}) if raw is None else raw)
    refs = {'general': reference(path)}
    active = phone.private('files/general-app.active.v1.json', True)
    need(active is None, 'GeneralApp prior task journal has not retired')
    path = out / (label + '-general-journal-absence.json')
    put(path, encoded({'schema': 'hepta.general-app-journal-absence.v1', 'present': False}))
    refs['general_journal_absence'] = reference(path)
    runtime_raw = phone.private('files/model/runtime-config.json')
    config = runtime_configuration(general_json(runtime_raw, 65536))
    need(hcsn_profile_admitted(config['model_profile'],config['compute'],state.get('target_package'),state.get('target_user'),state.get('selection_mode')) and runtime_tools_mode(config), 'GeneralApp requires its exact admitted local HCSN backend and target')
    need(config['model_profile'] == state['expected_profile'] and config['compute'] == state['expected_compute'],
         'GeneralApp current runtime differs from explicit model/compute expectations')
    maximum = 1600  # Exact CurrentTask owner byte bound; HCSN has no token context.
    need(0 < len(state['instruction'].encode()) <= maximum, 'GeneralApp original instruction exceeds current model contract')
    path = out / (label + '-runtime-config.json')
    put(path, runtime_raw)
    refs['runtime'] = reference(path)
    automatic = settings.get('automatic_target', True)
    need(automatic is False, 'edit1 GPU JD/Ctrip Start requires the original saved manual work-profile target; choose it in the App first')
    selected = None
    if not automatic:
        raw = phone.private('files/general-app-choice.v1.json')
        choice = general_json(raw, 49152)
        need(set(choice) == {'schema', 'selection_wire', 'target_sha256'}
             and choice['schema'] == 'hepta.general-app-preference.v1', 'GeneralApp saved choice domain differs')
        selected = general_choice_identity(choice['selection_wire'])
        need(selected['target']['package'] == state['target_package']
             and selected['target']['user'] == state['target_user']
             and selected['target_sha256'] == choice['target_sha256'], 'GeneralApp saved installation differs from this exact target')
        path = out / (label + '-general-choice.json')
        put(path, raw)
        refs['general_choice'] = reference(path)
    elif config['schema'] == 'hepta.local-runtime.v3':
        need(config['model_profile'] in ('lfm3-vl-2b-qad-q4_0', 'sico-gui-4b-q4_0', 'sico-gui-2b-q4_k_m', 'gui-owl-1.5-2b-instruct-i1-q4_0-q8-projector'),
             'this visual model does not support GeneralApp instruction selection')
    value = {'mode': 'general', 'general_automatic': automatic, 'task_budget': budget,
             'target_package': state['target_package'], 'target_user': state['target_user'],
             'selected_entry': selected,
             'selected_profile_target_wire': None if selected is None else selected['target_wire'],
             'preferred_profile': config['model_profile'], 'preferred_compute': config['compute'],
             'current_runtime': config, 'files': refs,
             'target_resolution': 'App_after_Start_from_current_catalogue' if automatic else 'saved_exact_GeneralApp_choice',
             'App_still_performs_installation_scope_and_runtime_validation': True}
    if state.get('note_target_set') is not None:
        declared = note_target_set(state, sources=True)
        need(automatic is True and config == NOTE_TARGET_RUNTIME
             and state.get('phone_boot') == declared['declaration']['phone_boot'],
             'declared note set requires original automatic Qwen runtime and phone boot')
        value['note_target_set'] = state['note_target_set']
    put(out / (label + '-start-settings.json'), encoded(value))
    return value

def note_general_ui_task(observation, state):
    if state.get('selection_mode') != 'general':
        return
    found = set()
    for node in focused(observation, state):
        text = node.get('text')
        if (node.get('class') == 'android.widget.TextView' and node.get('visible') is True
                and type(text) is str and ('\n任务 · ' in text or text.startswith('任务 · '))):
            found.update(re.findall(r'(?:^|\n)任务 ([0-9a-f]{32})(?:\n|$)', text))
    need(len(found) <= 1, 'multiple GeneralApp task identities visible')
    if not state.get('start_attempted'):
        previous = set(state.get('general_pre_start_task_ids', []))
        need(len(previous | found) <= 8, 'GeneralApp pre-start task identity changed repeatedly')
        state['general_pre_start_task_ids'] = sorted(previous | found)
        return
    fresh = found - set(state.get('general_pre_start_task_ids', []))
    if fresh:
        task = next(iter(fresh))
        need(state.get('general_task_id') in (None, task), 'current GeneralApp UI belongs to another task')
        state['general_task_id'] = task



# GeneralApp post-state is a separate evidence domain. These consumers validate
# the current App's private records and their bindings; they neither recreate a
# legacy control-session nor grant input/cleanup authority from serialized files.

def _general_post_file(data, path, required=False, maximum=8388608):
    record = data['files'].get(path)
    if record is None:
        need(not required, 'GeneralApp required evidence missing: ' + path)
        return None, None
    need(type(record) is dict and type(record.get('value')) is dict
         and type(record.get('bytes')) is int and 0 < record['bytes'] <= maximum
         and type(record.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}', record['sha256']),
         'GeneralApp complete evidence record malformed: ' + path)
    # The collector creates value/bytes/sha256 together from one complete raw
    # phone.private read. These metadata are not an independent signature.
    return record['value'], {'path': path, 'bytes': record['bytes'], 'sha256': record['sha256']}


def _general_post_task(value, task, schema):
    need(type(value) is dict and value.get('schema') == schema and value.get('task_id') == task,
         'GeneralApp task/domain differs')


def _general_post_owner(value, state, raw_owner=True):
    owner = state['instruction_sha256']
    need(type(state['instruction']) is str and sha(state['instruction'].encode()) == owner
         and value.get('owner_sha256') == owner, 'GeneralApp original instruction hash differs')
    budget = general_record_budget(value, state)
    if raw_owner:
        need(value.get('owner') == state['instruction'], 'GeneralApp original instruction differs')
    if raw_owner or budget is not None or 'intent_sha256' in value:
        need(value.get('intent_sha256') == general_intent_sha256(owner, budget),
             'GeneralApp original task intent/budget hash differs')
    return budget


def _general_post_local_flags(value):
    need(type(value.get('physical_input_count')) is int and value['physical_input_count'] == 0
         and value.get('external_model_used') is False, 'GeneralApp physical/external-model evidence differs')


def _general_post_model(value, task, known, data=None, state=None):
    need(type(value) is dict and value.get('task_id') == task
         and all(type(value.get(k)) is bool for k in
                 ('cleanup_known', 'process_started', 'process_exit_observed', 'receipt_valid')),
         'GeneralApp model cleanup identity/flags missing')
    if known:
        need(value['cleanup_known'] is True, 'GeneralApp model exit remains unknown')
        if htp316_selected(state):return htp316_note_api().validate_cleanup(value,task,data,state)
        if type(state) is dict and mini5_cleanup_api().is_profile(state):
            return mini5_cleanup_api().validate(value, task, data, state)
        if value['process_started']:
            if type(state) is dict and litert_cleanup_api().is_profile(state):
                need(value.get('exit_code') is None, 'Binder worker cannot invent java.lang.Process exit status')
                return litert_cleanup_api().validate(value, task, data, state)
            need(value['process_exit_observed'] is True and type(value.get('exit_code')) is int,
                 'GeneralApp started model has no exit')
        else:
            need(value['process_exit_observed'] is False and value.get('exit_code') is None,
                 'GeneralApp nonstarted model has an invented process exit')

def _general_post_journal(value, reference, state, task):
    identity = general_journal_identity(value, state)
    need(identity['task_id'] == task, 'GeneralApp journal belongs to another UI task')
    result = dict(identity)
    result['journal_sha256'] = reference['sha256']
    result['raw_journal'] = value
    return result


def _general_post_same_identity(value, identity, owner=False, scope=False):
    need(value.get('task_id') == identity['task_id']
         and value.get('generation') == identity['generation']
         and value.get('target_sha256') == identity['target']['wire_bytes_sha256'],
         'GeneralApp terminal target/task/generation differs')
    if owner:
        need(value.get('owner_sha256') == identity['owner_sha256'], 'GeneralApp terminal owner differs')
    if scope:
        need(value.get('scope_sha256') == identity['scope_sha256'], 'GeneralApp terminal scope differs')


def _exact_product_runtime_preparation_maximum(state, identity, runtime_handoff):
    """A new product selects its own immutable runtime envelope; old evidence retains its limit."""
    target = identity.get('target') if type(identity) is dict else None
    eligible = (runtime_handoff is True
        and type(state.get('version_code')) is int and state['version_code'] == 568766026
        and state.get('apk_sha256') == '82811c45ad2f9732e2619a6bfe07234b55e53fa9d8bed85ddd1ee31f3e68f6ee'
        and state.get('version_name') == '0.568766026.0-hcsn-local-bg'
        and state.get('target_package') == 'ctrip.android.view'
        and type(state.get('target_user')) is int and state['target_user'] == 10
        and type(target) is dict and target.get('package') == 'ctrip.android.view')
    return 30000 if eligible else 21500

def _general_retired_owner_origin(data, state, identity, origin, origin_ref, terminal, terminal_ref, resource, resource_ref):
    """Same original stopped owner; this record never proves resource absence."""
    task = identity['task_id']
    original = identity['raw_journal']
    true_keys = ('owner_cleanup_requested', 'operation_retired', 'action_claim_drained',
        'cancellation_worker_drained', 'visual_capture_drained', 'permission_worker_drained',
        'model_task_cleanup_known', 'independent_current_absence_required')
    false_keys = ('broker_exit_claimed', 'provides_cleanup_proof', 'business_deadline_extended',
        'historical_cleanup_rewritten', 'grants_action_authority')
    fields = {'schema', 'task_id', 'generation', 'owner_uid', 'target_sha256', 'scope_sha256',
        'journal_sha256', 'runtime_generation', 'model_profile', 'boot_count', 'observed_elapsed_ms',
        'original_expires_elapsed_ms', 'permission_preparation_present', 'original_files'}
    need(type(origin) is dict and set(origin) == fields | set(true_keys) | set(false_keys)
         and all(origin.get(k) is True for k in true_keys)
         and all(origin.get(k) is False for k in false_keys)
         and type(origin['permission_preparation_present']) is bool,
         'GeneralApp retired-owner origin fields or authority differ')
    _general_post_task(origin, task, 'hepta.general-app-retired-owner-origin.v1')
    _general_post_same_identity(origin, identity, scope=True)
    need(origin['journal_sha256'] == identity['journal_sha256']
         and type(origin['owner_uid']) is int and origin['owner_uid'] == original['owner_uid']
         and type(origin['boot_count']) is int and origin['boot_count'] == original['boot_count']
         and type(origin['observed_elapsed_ms']) is int
         and origin['observed_elapsed_ms'] >= original['created_elapsed_ms']
         and type(origin['original_expires_elapsed_ms']) is int
         and origin['original_expires_elapsed_ms'] == original['expires_elapsed_ms']
         and original['state'] == 'CLEANUP_UNKNOWN' and original['spawn_attempted'] is True
         and original['launch_attempted'] is True and type(original['display_id']) is int
         and original['display_id'] > 1, 'GeneralApp retired-owner original lease differs')
    need(type(origin['runtime_generation']) is str and re.fullmatch('[0-9a-f]{32}', origin['runtime_generation'])
         and type(origin['model_profile']) is str and 0 < len(origin['model_profile']) <= 160,
         'GeneralApp retired-owner runtime missing')
    need(terminal is not None and resource is not None and terminal_ref is not None and resource_ref is not None,
         'GeneralApp retired-owner original terminal pair missing')
    _general_post_task(terminal, task, 'hepta.general-app-task-terminal.v1')
    _general_post_same_identity(terminal, identity, owner=True)
    _general_post_task(resource, task, 'hepta.general-app-resource-terminal.v1')
    _general_post_same_identity(resource, identity, scope=True)
    need(terminal.get('cleanup_known') is False and resource.get('cleanup_known') is False
         and terminal.get('cancellation_worker_drained') is True
         and terminal.get('cancellation_worker_failed') is False
         and terminal.get('visual_capture_drained') is True
         and terminal.get('external_model_used') is False
         and resource.get('cancellation_worker_drained') is True
         and terminal.get('runtime_generation') == origin['runtime_generation']
         and terminal.get('model_profile') == origin['model_profile']
         and type(terminal.get('goal_verified')) is bool
         and type(resource.get('business_goal_verified')) is bool
         and terminal['goal_verified'] == resource['business_goal_verified']
         and type(terminal.get('physical_input_count')) is int and terminal['physical_input_count'] == 0
         and type(resource.get('physical_input_count')) is int and resource['physical_input_count'] == 0,
         'GeneralApp retired-owner workers/original business result differ')
    model = terminal.get('model_cleanup')
    model_fields = {'cleanup_known', 'process_started', 'process_exit_observed', 'exit_code',
                    'generation', 'task_id', 'receipt_valid', 'receipt_sha256'}
    need(type(model) is dict and set(model) == model_fields
         and model == resource.get('model_cleanup') == original.get('model_cleanup')
         and (model['generation'] is None or type(model['generation']) is str)
         and (model['receipt_sha256'] is None or type(model['receipt_sha256']) is str
              and re.fullmatch('[0-9a-f]{64}', model['receipt_sha256'])),
         'GeneralApp retired-owner original model cleanup changed')
    _general_post_model(model, task, True, data=data, state=state)
    refs = origin['original_files']
    names = {'RESULT.json', 'RESOURCE-RESULT.json'}
    if origin['permission_preparation_present']:
        names |= {'GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'}
    need(type(refs) is dict and set(refs) == names, 'GeneralApp retired-owner fixed original file set differs')
    consumed = []
    for name, ref in (('RESULT.json', terminal_ref), ('RESOURCE-RESULT.json', resource_ref)):
        need(refs[name] == {'bytes': ref['bytes'], 'sha256': ref['sha256']}
             and type(refs[name].get('bytes')) is int,
             'GeneralApp retired-owner original terminal bytes changed')
    if origin['permission_preparation_present']:
        base = 'files/general-app-v1/' + task + '/'
        values = []
        for name in ('GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'):
            value, ref = _general_post_file(data, base + name, True, 262144)
            need(refs[name] == {'bytes': ref['bytes'], 'sha256': ref['sha256']}
                 and type(refs[name].get('bytes')) is int,
                 'GeneralApp retired-owner permission original bytes changed')
            values.append(value)
            consumed.append(ref)
        start, end = values
        pair = (start.get('schema'), end.get('schema'))
        ordinary = pair == ('hepta.general-app-permission-start.v1', 'hepta.general-app-permission-terminal.v1')
        handoff = pair == ('hepta.general-app-permission-start.runtime-handoff.v1',
                           'hepta.general-app-permission-terminal.runtime-handoff.v1')
        need(ordinary or handoff, 'GeneralApp retired-owner permission schema pair differs')
        if ordinary:
            fields = {'controller_runtime_handoff', 'start_attempt_id', 'start_attempt_request_sha256',
                'runtime_handoff_observed', 'root_handoff_is_pending', 'serialized_evidence_is_authority',
                'runtime_handoff_initial', 'runtime_handoff_latest'}
            need(not (fields & set(start) or fields & set(end)),
                 'GeneralApp retired-owner legacy permission contains a handoff')
        _general_post_task(start, task, pair[0])
        _general_post_task(end, task, pair[1])
        _general_post_same_identity(start, identity, scope=True)
        _general_post_same_identity(end, identity, scope=True)
        need(all(type(start.get(k)) is str and start[k] == end.get(k) for k in
                 ('owner_sha256', 'authorization_sha256', 'owner_goal_sha256', 'preparation_id'))
             and start['owner_sha256'] == identity['owner_sha256']
             and start['authorization_sha256'] == original['authorization_sha256']
             and re.fullmatch('[0-9a-f]{64}', start['owner_goal_sha256'])
             and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', start['preparation_id']),
             'GeneralApp retired-owner permission owner differs')
        began, deadline, finished = start.get('started_elapsed_ms'), start.get('deadline_elapsed_ms'), end.get('finished_elapsed_ms')
        need(all(type(v) is int for v in (began, deadline, finished))
             and original['created_elapsed_ms'] <= began < deadline <= original['expires_elapsed_ms']
             and deadline - began <= _exact_product_runtime_preparation_maximum(state, identity, handoff)
             and type(end.get('started_elapsed_ms')) is int and end['started_elapsed_ms'] == began
             and type(end.get('deadline_elapsed_ms')) is int and end['deadline_elapsed_ms'] == deadline
             and began <= finished <= origin['observed_elapsed_ms'],
             'GeneralApp retired-owner permission original interval differs')
        need(end.get('worker_drained') is True and end.get('retired') is True
             and all(end.get(k) is False for k in ('permission_grant_supported', 'business_model_used',
                 'business_success_claimed', 'grants_action_authority'))
             and all(start.get(k) is False for k in ('permission_grant_supported', 'business_model_used',
                 'automatic_retry', 'controller_locator_is_authority')),
             'GeneralApp retired-owner permission worker not retired')
        if handoff:
            _general_retired_runtime_handoff(start, end, identity, origin, terminal, resource)
    return consumed

def _general_post_absence(proof, receipt, identity, request, state, completed_origin=None, retired_origin=None):
    original = identity['raw_journal']
    completed = completed_origin is not None
    retired = retired_origin is not None
    need(not (completed and retired), 'GeneralApp recovery origin domains mixed')
    schema = 'hepta.general-app-completed-current-absence.v1' if completed else 'hepta.general-app-current-absence.v2'
    if retired:
        schema = 'hepta.general-app-retired-owner-current-absence.v1'
    _general_post_task(proof, identity['task_id'], schema)
    _general_post_same_identity(proof, identity, scope=True)
    need(proof.get('request_id') == request and proof.get('journal_sha256') == identity['journal_sha256']
         and type(proof.get('owner_uid')) is int and proof['owner_uid'] == original['owner_uid']
         and all(proof.get(k) is True for k in
                 ('current_absence_verified', 'physical_device_identity_unchanged', 'cleanup_known'))
         and all(proof.get(k) is False for k in
                 ('historical_cleanup_rewritten', 'automatic_resume', 'grants_action_authority')),
         'GeneralApp recovery binding or authority flags differ')
    started, ended, deadline, boot = (proof.get(k) for k in
        ('request_started_elapsed_ms', 'finished_elapsed_ms', 'deadline_elapsed_ms', 'current_boot_count'))
    need(all(type(v) is int for v in (started, ended, deadline, boot))
         and 0 <= started <= ended < deadline == started + 12000
         and boot >= original['boot_count'], 'GeneralApp recovery original clock interval differs')
    if retired:
        origin, origin_ref = retired_origin
        need(boot == original['boot_count'] and started >= origin['observed_elapsed_ms']
             and proof.get('retired_owner_origin_sha256') == origin_ref['sha256']
             and receipt.get('retired_owner_origin_sha256') == origin_ref['sha256']
             and 'completed_origin_sha256' not in proof and 'completed_origin_sha256' not in receipt,
             'GeneralApp retired-owner independent absence origin differs')
    elif completed:
        origin, origin_ref = completed_origin
        need(boot == original['boot_count']
             and proof.get('completed_origin_sha256') == origin_ref['sha256']
             and receipt.get('completed_origin_sha256') == origin_ref['sha256'],
             'GeneralApp completed recovery origin differs')
    else:
        need(boot != original['boot_count'] or started > original['expires_elapsed_ms'] + 2000,
             'GeneralApp ordinary recovery was not after original expiry')
    controller = proof.get('current_controller')
    need(type(controller) is dict and controller.get('schema') == 'hepta.recovery-controller-installation.v1'
         and controller.get('package') == PKG and type(controller.get('uid')) is int
         and controller['uid'] == original['owner_uid'] and controller.get('user_id') == 0
         and controller.get('source_sha256') == state['apk_sha256']
         and controller.get('version_code') == state['version_code'],
         'GeneralApp recovery belongs to another current App installation')
    samples = []
    for name in ('before', 'after'):
        sample = proof.get(name)
        need(type(sample) is dict and sample.get('model_workers_absent') is True
             and sample.get('model_task_id') == identity['task_id'], 'GeneralApp model absence sample missing')
        begin, finish = sample.get('started_elapsed_ms'), sample.get('finished_elapsed_ms')
        need(type(begin) is int and type(finish) is int and started <= begin <= finish <= ended,
             'GeneralApp recovery sample interval differs')
        process, display, live, recents = (sample.get(k) for k in ('processes', 'displays', 'live', 'recents'))
        need(all(type(v) is dict for v in (process, display, live, recents))
             and process.get('complete') is True and process.get('old_creator_absent') is True
             and all(display.get(k) is True for k in
                     ('complete', 'include_disabled', 'exact_name_absent', 'recorded_id_absent'))
             and live.get('complete') is True and live.get('recorded_display_empty') is True
             and live.get('target_user_id') == identity['target']['user']
             and live.get('target_task_ids') == [] and recents.get('target_absent') is True,
             'GeneralApp complete task/display/process/history absence is missing')
        need(type(sample.get('physical')) is dict and set(sample['physical']) == {'0', '1'}
             and all(type(v) is str and re.fullmatch('[0-9a-f]{64}', v) for v in sample['physical'].values()),
             'GeneralApp physical identity hashes missing')
        samples.append(sample)
    need(samples[0]['finished_elapsed_ms'] <= samples[1]['started_elapsed_ms']
         and samples[0]['physical'] == samples[1]['physical'],
         'GeneralApp independent absence sample ordering/physical identity differs')
    # Full recents/raw-framework parsing remains in the pinned App's Java
    # producer and retirement consumer. This HOST consumer checks its exact
    # private terminal receipt, request/scope binding and complete absence flags.



def _general_catalogue_cleanup_proof(proof, original):
    need(type(proof) is dict and type(original) is dict
         and proof.get('schema') == original.get('schema') == 'hepta.profile-catalogue-failure.v1'
         and type(proof.get('owner_uid')) is int and proof['owner_uid'] == original.get('owner_uid') == 10481
         and proof.get('request_id') == original.get('request_id')
         and type(proof.get('request_id')) is str
         and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', proof['request_id'])
         and proof.get('catalogue_kind') == original.get('catalogue_kind')
         and proof['catalogue_kind'] in ('profile', 'explicit')
         and type(proof.get('root_command_sha256')) is str
         and re.fullmatch('[0-9a-f]{64}', proof['root_command_sha256'])
         and proof['root_command_sha256'] == original.get('root_command_sha256')
         and proof.get('diagnostic_only') is True and proof.get('grants_action_authority') is False
         and proof.get('catalogue_cleanup_known') is True
         and type(proof.get('process_started')) is bool
         and proof['process_started'] == original.get('process_started'),
         'catalogue cleanup does not belong to the original failure/handle')
    for key in ('started_elapsed_ms', 'wait_deadline_elapsed_ms'):
        need(type(proof.get(key)) is int and proof[key] >= 0 and proof[key] == original.get(key),
             'catalogue cleanup changed the original process clock')
    need(proof['wait_deadline_elapsed_ms'] - proof['started_elapsed_ms'] == 25000,
         'catalogue original process wait bound changed')
    if proof['process_started'] is False:
        need(proof.get('process_wait_returned') is False and proof.get('su_process_exit_observed') is False
             and proof.get('process_exit_code') is None, 'unstarted catalogue cannot claim a process exit')
        return
    need(all(proof.get(k) is True for k in ('process_wait_returned', 'su_process_exit_observed',
             'stdout_eof', 'stderr_eof', 'terminal_wait_proof', 'root_app_process_exit_observed',
             'terminal_code_matches_su_exit', 'stderr_protocol_complete'))
         and proof.get('stderr_reader_error_class') is None
         and proof.get('stderr_protocol_invalid') is False and proof.get('stderr_protocol_unfinished') is False
         and proof.get('root_exit_proof_kind') == 'toybox_timeout_reaps_child_then_original_root_shell_waits',
         'catalogue root wait/EOF chain is incomplete')
    wire=proof.get('stderr_protocol_base64')
    need(type(wire) is str and len(wire) <= 5500, 'catalogue control stream bound differs')
    try:
        raw=base64.b64decode(wire,validate=True)
        text=raw.decode('utf-8','strict')
    except (ValueError,UnicodeError):
        raise RuntimeError('catalogue control stream encoding differs')
    need(0 < len(raw) <= 4096 and len(raw) == proof.get('stderr_protocol_captured_bytes')
         and sha(raw) == proof.get('stderr_protocol_sha256') and text.endswith('\n'),
         'catalogue complete control stream bytes/hash differ')
    lines=text.splitlines();starts=[];ends=[];mains=[]
    need(1 <= len(lines) <= 8 and len(lines) == proof.get('stderr_protocol_lines'),
         'catalogue control stream line bound differs')
    uid,request=str(proof['owner_uid']),proof['request_id']
    for line in lines:
        need(0 < len(line.encode()) <= 512, 'catalogue control line bound differs')
        fields=line.split(' ')
        if fields[0] == 'HEPTA_CATALOGUE_PROCESS_V1':
            need(len(fields) in (5,6) and fields[2:4] == [uid,request],
                 'catalogue root terminal owner/request differs')
            if fields[1] == 'START':
                need(len(fields)==5 and not starts and not ends, 'catalogue duplicate/out-of-order START')
                starts.append(fields)
            elif fields[1] == 'EXIT':
                need(len(fields)==6 and len(starts)==1 and not ends, 'catalogue duplicate/out-of-order EXIT')
                ends.append(fields)
            else:
                raise RuntimeError('unknown catalogue root terminal')
        elif fields[0] == 'HEPTA_CATALOGUE_MAIN_V1':
            need(len(fields)==6 and fields[1:3]==[uid,request] and not mains,
                 'catalogue Main owner/request/count differs')
            need(all(re.fullmatch(r'[0-9]{1,18}',v) for v in fields[4:6])
                 and int(fields[5])-int(fields[4])==7000,
                 'catalogue original Main deadline differs')
            mains.append(fields)
        else:
            raise RuntimeError('unexpected catalogue control line')
    need(len(starts)==len(ends)==1 and starts[0][4]==ends[0][4]
         and re.fullmatch(r'[1-9][0-9]{0,9}',starts[0][4])
         and re.fullmatch(r'0|[1-9][0-9]{0,2}',ends[0][5]),
         'catalogue supervisor wait identity missing')
    pid,code=int(starts[0][4]),int(ends[0][5])
    need(pid <= 2147483647 and 0 <= code <= 255 and proof.get('root_supervisor_pid')==pid
         and type(proof.get('process_exit_code')) is int and proof['process_exit_code']==code
         and proof.get('root_supervisor_exit_code')==code,
         'catalogue root/su exit code or supervisor PID differs')
    if mains:
        row=mains[0]
        need(re.fullmatch(r'[1-9][0-9]{0,9}',row[3]) and int(row[3]) <= 2147483647
             and proof.get('root_app_process_pid')==int(row[3])
             and proof.get('main_started_elapsed_ms')==int(row[4])
             and proof.get('main_deadline_elapsed_ms')==int(row[5]),
             'catalogue Main startup identity differs')
    else:
        need(proof.get('root_app_process_pid') is None, 'catalogue Main PID lacks its original marker')


def _general_catalogue_retirement(value, failure_record, failure_ref, request, request_ref,
                                  terminal, terminal_ref, state, task):
    need(type(value) is dict and value.get('schema')=='hepta.general-app-catalogue-cleanup.v1'
         and value.get('task_id')==task and type(value.get('owner_uid')) is int and value['owner_uid']==10481
         and value.get('owner_sha256')==state['instruction_sha256']==request.get('owner_sha256')
         and value.get('intent_sha256')==request.get('intent_sha256')
         and value.get('runtime_generation')==request.get('runtime_generation')
         and value.get('original_request')==request_ref and value.get('original_result')==terminal_ref
         and value.get('original_failure')==failure_ref
         and all(value.get(k) is False for k in ('root_query_reissued','business_result_changed',
                                                'business_success_claimed','grants_action_authority'))
         and value.get('catalogue_cleanup_known') is True
         and type(value.get('other_cleanup_known_at_original_terminal')) is bool,
         'catalogue retirement is not bound to the original task records')
    need(type(value.get('attempt_id')) is str
         and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}',value['attempt_id'])
         and all(type(value.get(k)) is int for k in ('started_elapsed_ms','cleanup_deadline_elapsed_ms','finished_elapsed_ms'))
         and value['started_elapsed_ms']>=0
         and value['cleanup_deadline_elapsed_ms']==value['started_elapsed_ms']+5000
         and value['finished_elapsed_ms']>=value['started_elapsed_ms'],
         'catalogue cleanup observation deadline differs')
    original=terminal.get('catalogue_failure')
    need(type(failure_record) is dict and failure_record.get('schema')=='hepta.general-app-catalogue-failure.v1'
         and failure_record.get('task_id')==task and failure_record.get('owner_sha256')==value['owner_sha256']
         and failure_record.get('intent_sha256')==value['intent_sha256']
         and failure_record.get('runtime_generation')==value['runtime_generation']
         and failure_record.get('catalogue_failure')==original
         and failure_record.get('grants_action_authority') is False
         and failure_record.get('business_success_claimed') is False
         and type(original) is dict and value.get('catalogue_request_id')==original.get('request_id'),
         'catalogue original immutable failure changed')
    _general_catalogue_cleanup_proof(value.get('catalogue_cleanup'),original)
    need(terminal.get('app_resource_created') is False and terminal.get('business_success_claimed') is False
         and terminal.get('cleanup_known') is False,
         'catalogue retirement cannot rewrite a business result or an existing clean terminal')
    if value['other_cleanup_known_at_original_terminal']:
        _general_post_model(terminal.get('model_cleanup'),task,True)
        return True
    return False


def general_reconcile(observation, state, validate_runtime=True):
    data = observation.get('general')
    need(state.get('selection_mode') == 'general' and type(data) is dict
         and type(data.get('files')) is dict and type(data.get('active_present')) is bool,
         'independent GeneralApp observation required')
    task = data.get('task_id')
    need(task == state.get('general_task_id') and (task is None or
         type(task) is str and re.fullmatch('[0-9a-f]{32}', task)), 'GeneralApp UI task binding differs')
    runtime = None
    if validate_runtime:
        runtime = runtime_configuration(data.get('runtime'))
        saved = state.get('start_settings')
        need(type(saved) is dict and saved.get('mode') == 'general'
             and runtime == runtime_configuration(saved['current_runtime'])
             and runtime['model_profile'] == saved['preferred_profile'] == state['expected_profile']
             and runtime['compute'] == saved['preferred_compute'] == state['expected_compute']
             and hcsn_profile_admitted(runtime['model_profile'],runtime['compute'],state.get('target_package'),state.get('target_user'),state.get('selection_mode')) and runtime_tools_mode(runtime), 'GeneralApp current HCSN runtime changed')
    active, active_ref = _general_post_file(data, 'files/general-app.active.v1.json', maximum=196608)
    need((active is not None) == data['active_present'], 'GeneralApp current journal observation is incomplete')
    deferred = data.get('task_details_deferred') is True
    if deferred:
        need(active is not None and set(data['files']) == {'files/general-app.active.v1.json'}
             and data.get('recovery_ids') == [] and data.get('observation_scope') == 'fixed_active_journal_only',
             'deferred GeneralApp detail observation must contain only its current original journal')
    control = {'domain': 'hepta.general-app-controller-state.v1', 'task_id': task,
        'owner_sha256': state['instruction_sha256'], 'phase': 'active_journal_only' if deferred else 'not_started',
        'start_observed': False, 'business_started': False, 'business_launch_attempted': False,
        'active': active is not None, 'cleanup_known': False, 'goal_verified': False,
        'model_reported_complete': False, 'recovered_current_absence': False,
        'runtime_verified': bool(validate_runtime), 'target_verified': False,
        'target': None, 'error': None, 'sources': [], 'legacy_control_synthesized': False,
        'tool_workflow_claimed_complete': False, 'tool_workflow_complete': False,
        'tool_workflow_proof': None, 'tool_workflow_proof_error': None}
    control.update(single_ax_read_goal_verified=False,single_ax_read_proof=None,single_ax_read_proof_error=None)
    if task is None:
        need(active is None, 'GeneralApp current task lacks its bound UI identity')
        return control
    need(task not in state.get('general_pre_start_task_ids', []), 'historical GeneralApp UI task cannot prove a new Start')
    routing = 'files/general-app-routing-v1/' + task + '/'
    business = 'files/general-app-v1/' + task + '/'
    request, request_ref = _general_post_file(data, routing + 'REQUEST.json', maximum=65536)
    route_end, route_ref = _general_post_file(data, routing + 'RESULT.json', maximum=196608)
    catalogue_retired, catalogue_retired_ref = _general_post_file(data, routing + 'CATALOGUE-CLEANUP.json', maximum=196608)
    catalogue_original, catalogue_original_ref = _general_post_file(data, routing + 'CATALOGUE-FAILURE.json', maximum=196608)
    owner, owner_ref = _general_post_file(data, business + 'task-owner.json', maximum=196608)
    terminal, terminal_ref = _general_post_file(data, business + 'RESULT.json', maximum=hcsn_terminal_read_limit(state))
    final, final_ref = _general_post_file(data, business + 'final-journal.json', maximum=196608)
    resource, resource_ref = _general_post_file(data, business + 'RESOURCE-RESULT.json', maximum=196608)
    start_refusal_api().admitted_record_join(state.get('general_admitted_locator'), task, request, owner, terminal)
    for ref in (active_ref, request_ref, route_ref, owner_ref, terminal_ref, final_ref, resource_ref):
        if ref is not None:
            control['sources'].append(ref)
    expected_runtime = None
    if request is not None:
        _general_post_task(request, task, 'hepta.general-app-preparation-request.v1')
        control['task_budget'] = _general_post_owner(request, state)
        _general_post_local_flags(request)
        need(request.get('owner_uid') == 10481 and request.get('automatic_target') is True
             and request.get('grants_action_authority') is False,
             'GeneralApp preparation owner/authority differs')
        created, deadline, recorded = (request.get(k) for k in
            ('preparation_created_ms', 'preparation_deadline_ms', 'recorded_at_ms'))
        need(all(type(v) is int for v in (created, deadline, recorded))
             and 0 <= created <= recorded and deadline == created + 90000,
             'GeneralApp original preparation interval differs')
        expected_runtime = request.get('runtime_generation')
        need(type(expected_runtime) is str and re.fullmatch('[0-9a-f]{32}', expected_runtime),
             'GeneralApp preparation runtime generation missing')
        control.update(start_observed=True, phase='preparation', active=True)
    identity = None
    for value, ref in ((active, active_ref), (final, final_ref)):
        if value is not None:
            candidate = _general_post_journal(value, ref, state, task)
            if identity is not None:
                need(all(candidate[k] == identity[k] for k in
                         ('task_id', 'generation', 'target_wire', 'owner_sha256', 'scope_sha256', 'display_id')),
                     'GeneralApp active and final journal identities disagree')
            identity = candidate
    if owner is not None:
        _general_post_task(owner, task, 'hepta.general-app-task.v1')
        owner_budget = _general_post_owner(owner, state)
        need('task_budget' not in control or control['task_budget'] == owner_budget,
             'GeneralApp preparation and business budget disagree')
        control['task_budget'] = owner_budget
        need(owner.get('external_model_allowed') is False, 'GeneralApp owner permits an external model')
        if expected_runtime is not None:
            need(owner.get('runtime_generation') == expected_runtime, 'GeneralApp preparation/task runtime changed')
        expected_runtime = owner.get('runtime_generation')
        control.update(start_observed=True, business_started=True, phase='active', active=True)
    if terminal is not None:
        _general_post_task(terminal, task, 'hepta.general-app-task-terminal.v1')
        _general_post_owner(terminal, state, False)
        _general_post_local_flags(terminal)
        need(all(type(terminal.get(k)) is bool for k in
                 ('cleanup_known', 'goal_verified', 'model_reported_complete',
                  'cancellation_worker_drained', 'cancellation_worker_failed', 'visual_capture_drained')),
             'GeneralApp task terminal flags malformed')
        if expected_runtime is not None:
            need(terminal.get('runtime_generation') == expected_runtime, 'GeneralApp terminal runtime changed')
        control.update(phase='terminal', error=terminal.get('error'),
                       goal_verified=terminal['goal_verified'], model_reported_complete=terminal['model_reported_complete'])
        model_exit = _general_post_model(terminal.get('model_cleanup'), task, terminal['cleanup_known'], data=data, state=state)
        if model_exit is not None:
            control['model_cleanup_protocol'] = model_exit
    if route_end is not None:
        need(request is not None, 'GeneralApp preparation terminal lacks original request')
        _general_post_owner(route_end, state, False)
        _general_post_local_flags(route_end)
        need(route_end.get('task_id') == task and route_end.get('schema') in
             ('hepta.general-app-preparation-terminal.v1', 'hepta.general-app-routing-terminal.v1')
             and type(route_end.get('app_resource_created')) is bool
             and type(route_end.get('cleanup_known')) is bool
             and route_end.get('business_success_claimed') is False, 'GeneralApp routing terminal differs')
        if route_end['schema'] == 'hepta.general-app-preparation-terminal.v1':
            need(route_end.get('request_sha256') == request_ref['sha256']
                 and route_end.get('runtime_generation') == request['runtime_generation']
                 and route_end.get('terminal_domain') == 'preparation_before_offer'
                 and route_end.get('offer_created') is False
                 and route_end.get('app_resource_created') is False
                 and route_end.get('model_task_begin_issued') is False
                 and route_end.get('routing_model_request_issued') is False
                 and type(route_end.get('model_rounds')) is int and route_end['model_rounds'] == 0
                 and type(route_end.get('action_attempts')) is int and route_end['action_attempts'] == 0,
                 'GeneralApp pre-offer result does not bind the original request')
        if not route_end['app_resource_created']:
            need(owner is None and terminal is None and active is None and final is None,
                 'GeneralApp no-resource result conflicts with a business lease')
            _general_post_model(route_end.get('model_cleanup'), task, route_end['cleanup_known'], data=data, state=state)
            if route_end['schema'] == 'hepta.general-app-preparation-terminal.v1' and route_end['cleanup_known']:
                need(route_end.get('cancellation_worker_drained') is True and route_end.get('visual_capture_drained') is True,
                     'GeneralApp preparation cancellation/capture remains active')
            control.update(phase='preparation_terminal', active=not route_end['cleanup_known'],
                           cleanup_known=route_end['cleanup_known'], error=route_end.get('error'))
    if route_end is not None and request is not None and 'budget_id' in request and route_end.get('catalogue_failure') is not None:
        if route_end.get('cleanup_known') is True:
            _general_catalogue_cleanup_proof(route_end.get('catalogue_cleanup'),route_end['catalogue_failure'])
    if catalogue_retired is not None:
        need(request is not None and route_end is not None and catalogue_original is not None
             and active is None and owner is None and terminal is None and final is None,
             'catalogue-only cleanup conflicts with a business lease')
        catalogue_known = _general_catalogue_retirement(catalogue_retired,catalogue_original,catalogue_original_ref,
            request,request_ref,route_end,route_ref,state,task)
        control['sources'].extend([catalogue_retired_ref,catalogue_original_ref])
        control['catalogue_cleanup_after_terminal'] = True
        if catalogue_known:
            control.update(active=False,cleanup_known=True,goal_verified=False,model_reported_complete=False,
                           phase='preparation_terminal')
    recoveries = data.get('recovery_ids', [])
    need(type(recoveries) is list and len(recoveries) <= 16
         and all(type(x) is str and re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', x) for x in recoveries)
         and len(recoveries) == len(set(recoveries)), 'GeneralApp recovery attempt identities malformed')
    completed_recoveries = 0
    for request_id in recoveries:
        prefix = business + 'recovery-' + request_id + '/'
        receipt, receipt_ref = _general_post_file(data, prefix + 'RESULT.json', maximum=65536)
        if receipt is None:
            continue
        need(receipt.get('schema') == 'hepta.general-app-checker-client.v1'
             and receipt.get('request_id') == request_id and type(receipt.get('journal_retired')) is bool
             and type(receipt.get('current_absence_verified')) is bool, 'GeneralApp recovery client receipt differs')
        if receipt['journal_retired'] is not True:
            continue
        original, original_ref = _general_post_file(data, prefix + 'original-journal.json', True, 196608)
        recovered = _general_post_journal(original, original_ref, state, task)
        if identity is not None:
            need(all(recovered[k] == identity[k] for k in
                     ('task_id', 'generation', 'target_wire', 'owner_sha256', 'scope_sha256', 'display_id')),
                 'GeneralApp recovery belongs to another owned scope')
        need(receipt['current_absence_verified'] is True
             and receipt.get('journal_sha256') == original_ref['sha256']
             and receipt.get('exit_observed') is True and type(receipt.get('exit_code')) is int
             and receipt['exit_code'] == 0 and receipt.get('stdout_eof') is True
             and receipt.get('stdout_overflow') is False and receipt.get('stdout_read_failed') is False
             and 'error' not in receipt, 'GeneralApp independent recovery has not retired its exact original lease')
        proof, proof_ref = _general_post_file(data, prefix + 'absence-proof.json', True)
        origin, origin_ref = _general_post_file(data, prefix + 'completed-broker-origin.json', maximum=16384)
        retired, retired_ref = _general_post_file(data, prefix + 'retired-owner-origin.json', maximum=16384)
        need(not (origin is not None and retired is not None), 'GeneralApp completed and retired-owner origins mixed')
        completed = None
        retired_origin = None
        if retired is not None:
            extra_sources = _general_retired_owner_origin(data, state, recovered, retired, retired_ref,
                terminal, terminal_ref, resource, resource_ref)
            control['sources'].extend([retired_ref] + extra_sources)
            retired_origin = (retired, retired_ref)
        if origin is not None:
            _general_post_task(origin, task, 'hepta.general-app-completed-broker-origin.v1')
            _general_post_same_identity(origin, recovered, scope=True)
            need(origin.get('journal_sha256') == original_ref['sha256']
                 and origin.get('owner_uid') == original['owner_uid'] and origin.get('boot_count') == original['boot_count']
                 and all(origin.get(k) is True for k in ('operation_retired', 'cancellation_worker_drained',
                     'visual_capture_drained', 'permission_worker_drained', 'process_exit_observed',
                     'output_eof', 'drain_work_finished', 'independent_current_absence_required'))
                 and all(origin.get(k) is False for k in ('output_overflow', 'output_read_failed',
                     'provides_cleanup_proof', 'historical_cleanup_rewritten', 'grants_action_authority'))
                 and type(origin.get('exit_code')) is int and origin['exit_code'] == 0
                 and original['state'] == 'CLEANUP_UNKNOWN' and terminal is not None
                 and terminal['cleanup_known'] is False, 'GeneralApp completed origin is not the original drained failed close')
            refs = origin.get('original_files')
            need(type(refs) is dict and refs.get('RESULT.json') ==
                 {'bytes': terminal_ref['bytes'], 'sha256': terminal_ref['sha256']},
                 'GeneralApp completed origin task terminal bytes changed')
            if resource_ref is not None:
                need(refs.get('RESOURCE-RESULT.json') ==
                     {'bytes': resource_ref['bytes'], 'sha256': resource_ref['sha256']},
                     'GeneralApp completed origin resource terminal bytes changed')
            need(terminal.get('cancellation_worker_drained') is True and terminal.get('cancellation_worker_failed') is False
                 and terminal.get('visual_capture_drained') is True, 'GeneralApp completed workers not drained')
            _general_post_model(terminal.get('model_cleanup'), task, True, data=data, state=state)
            completed = (origin, origin_ref)
        _general_post_absence(proof, receipt, recovered, request_id, state, completed, retired_origin)
        completed_recoveries += 1
        need(completed_recoveries == 1, 'multiple GeneralApp retirement claims are ambiguous')
        identity = recovered
        control.update(start_observed=True, active=active is not None, cleanup_known=active is None,
                       phase='recovered' if active is None else 'retirement_pending',
                       recovered_current_absence=active is None)
        control['sources'].extend([original_ref, receipt_ref, proof_ref] + ([] if origin_ref is None else [origin_ref]))
    if identity is not None:
        control.update(start_observed=True, generation=identity['generation'], target=identity['target'],
                       target_wire=identity['target_wire'], scope_sha256=identity['scope_sha256'],
                       business_launch_attempted=identity['raw_journal']['launch_attempted'])
        if owner is not None:
            need(owner.get('generation') == identity['generation'] and owner.get('target_wire') == identity['target_wire'],
                 'GeneralApp task owner installation differs from lease')
        if terminal is not None:
            _general_post_same_identity(terminal, identity, owner=True)
        if resource is not None:
            _general_post_task(resource, task, 'hepta.general-app-resource-terminal.v1')
            _general_post_same_identity(resource, identity, scope=True)
        if terminal is not None and terminal['cleanup_known'] and active is None:
            need(final is not None and final['state'] == 'RELEASED'
                 and resource is not None and resource.get('cleanup_known') is True
                 and resource.get('display_cleanup_known') is True and resource.get('broker_exit_observed') is True
                 and resource.get('cancellation_worker_drained') is True
                 and terminal.get('cancellation_worker_drained') is True
                 and terminal.get('cancellation_worker_failed') is False and terminal.get('visual_capture_drained') is True,
                 'GeneralApp normal task terminal has no complete released final lease')
            _general_post_model(resource.get('model_cleanup'), task, True, data=data, state=state)
            if general_detached_history_api().new_domain(data,state):
                control['detached_history_proof']=general_detached_history_api().validate(
                    data,state,identity,terminal,resource)
            control.update(active=False, cleanup_known=True, phase='terminal')
        elif active is not None:
            control.update(active=True, cleanup_known=False,
                           phase='retirement_pending' if terminal is not None else control['phase'])
        elif not completed_recoveries and terminal is not None:
            # The App removes the journal before publishing its recovery RESULT.
            # A mixed read remains unknown; it must never be promoted to cleanup.
            control.update(active=False, cleanup_known=False, phase='awaiting_retirement_receipt')
        if validate_runtime:
            if state.get('note_target_set') is None:
                need(identity['target']['package'] == state['target_package']
                     and identity['target']['user'] == state['target_user'],
                     'GeneralApp actually selected another target')
            else:
                note_selected_identity(state, identity)
                need(identity['target']['user'] == state['target_user'],
                     'declared note target user changed')
                if terminal is not None:
                    control['note_selection_proof'] = validate_note_model_selection(
                        data, state, identity, owner, terminal)
                else:
                    control['note_selection_pending'] = True
            if state['start_settings'].get('general_automatic') is False:
                selected = state['start_settings'].get('selected_entry')
                need(type(selected) is dict
                     and identity['target_wire'] == state['start_settings'].get('selected_profile_target_wire')
                     and identity.get('choice_wire') == selected.get('choice_wire'),
                     'GeneralApp manual installation/choice wire changed')
            control['target_verified'] = True
    elif owner is not None or terminal is not None or final is not None:
        # This can be a publication race (journal removed, recovery RESULT not
        # yet written). Preserve unknown cleanup until the original lease and
        # complete retirement proof are readable together.
        control.update(cleanup_known=False, phase='awaiting_owned_evidence')
    if validate_runtime:
        expected_hash = state['start_settings']['files']['runtime']['sha256']
        for record in (request, owner):
            if record is not None:
                need(record.get('model_profile') == runtime['model_profile']
                     and record.get('compute') == runtime['compute']
                     and record.get('runtime_config_sha256') == expected_hash,
                     'GeneralApp persisted runtime selection/config changed')
        if terminal is not None:
            need(terminal.get('model_profile') == runtime['model_profile'], 'GeneralApp terminal local profile differs')
    if terminal is not None and not hcsn_jd_domain(terminal,state) and not hcsn_flight_domain(terminal,state) and (terminal.get('tool_workflow_complete') is True
            or terminal.get('product_search_tool_workflow') is not None
            or terminal.get('calculator_tool_workflow') is not None
            or terminal.get('moto_notes_tool_workflow') is not None):
        control['tool_workflow_claimed_complete'] = terminal.get('tool_workflow_complete') is True
        # A bad business proof never grants success, but cannot discard or
        # rewrite the separately verified original resource cleanup evidence.
        control['goal_verified'] = False
        if validate_runtime:
            try:
                consumer = tool_workflow_consumer(terminal)
                failed_product = (terminal.get('product_search_tool_workflow') is not None
                                  and consumer.app_data_error_applies(terminal))
                proof = (consumer.validate_failure if failed_product else consumer.validate)(
                    data, state, identity, owner, terminal, control)
            except (ValueError, KeyError, TypeError, AttributeError) as invalid_workflow:
                control['tool_workflow_proof_error'] = str(invalid_workflow)
            else:
                if failed_product:
                    control['product_failure_proof'] = proof
                    control['product_failure_verified'] = True
                else:
                    control['tool_workflow_proof'] = proof
                    control['tool_workflow_complete'] = True
                    control['goal_verified'] = True
        else:
            control['tool_workflow_proof_error'] = 'not evaluated during cleanup-only runtime observation'
    if terminal is not None and hcsn_jd_domain(terminal,state):
        control['goal_verified']=False;control['tool_workflow_complete']=False
        control['hcsn_jd_proof']=None;control['hcsn_jd_proof_error']=None
        if validate_runtime:
            try:
                api=hcsn_jd_api()
                need(api.applies(terminal,state),'original HCSN JD workflow evidence is absent')
                proof=api.validate(data,state,identity,owner,terminal,control)
                need(type(proof) is dict and proof.get('schema')=='hepta.controller-hcsn-jd-proof.v1'
                    and proof.get('verified') is False and proof.get('status')=='partial'
                    and proof.get('producer_goal_verified') is False
                    and proof.get('producer_result_flags_rewritten') is False
                    and proof.get('pending_model_branch_committed') is False
                    and proof.get('cleanup_rewritten') is False,'HCSN JD partial proof boundary differs')
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError) as invalid_hcsn_jd:
                control['hcsn_jd_proof_error']=str(invalid_hcsn_jd)
            else:control['hcsn_jd_proof']=proof
        else:control['hcsn_jd_proof_error']='not evaluated during cleanup-only runtime observation'
    elif terminal is not None and hcsn_flight_domain(terminal,state):
        control['goal_verified']=False
        control['tool_workflow_complete']=False
        control['flight_calendar_proof']=None
        control['flight_calendar_proof_error']=None
        if validate_runtime:
            try:
                api=hcsn_flight_api()
                need(api.applies(terminal,state),'original HCSN flight preparation evidence is absent')
                proof=api.validate(data,state,identity,owner,terminal,control)
                need(type(proof) is dict and proof.get('schema')=='hepta.controller-hcsn-flight-proof.v1'
                     and type(proof.get('verified')) is bool and proof.get('status') in ('verified','partial')
                     and (proof['status']=='verified')==proof['verified']
                     and proof.get('cleanup_rewritten') is False,'HCSN flight proof outcome differs')
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError) as invalid_hcsn_flight:
                control['flight_calendar_proof_error']=str(invalid_hcsn_flight)
            else:
                control['flight_calendar_proof']=proof
                control['hcsn_flight_proof']=proof
                control['goal_verified']=proof['verified'] is True
                control['tool_workflow_complete']=proof['verified'] is True
        else:
            control['flight_calendar_proof_error']='not evaluated during cleanup-only runtime observation'
    elif terminal is not None and flight_calendar_api().applies(terminal):
        # This is a partial local date tool followed by the ordinary model query.
        # Its completion proof never rewrites model history or independent cleanup.
        control['goal_verified'] = False
        control['flight_calendar_proof'] = None
        control['flight_calendar_proof_error'] = None
        if validate_runtime:
            try:
                proof = flight_calendar_api().validate(data, state, identity, owner, terminal, control)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_flight:
                control['flight_calendar_proof_error'] = str(invalid_flight)
            else:
                control['flight_calendar_proof'] = proof
                control['goal_verified'] = True
        else:
            control['flight_calendar_proof_error'] = 'not evaluated during cleanup-only runtime observation'
    if terminal is not None and not hcsn_jd_domain(terminal,state) and not hcsn_flight_domain(terminal,state) and general_read_result_api().applies(terminal, state):
        # Original scope/cleanup remain authoritative and separate. A model's
        # report or the App's verified boolean is never the new business proof.
        control['goal_verified'] = False
        control['read_task_proof'] = None
        control['read_task_proof_error'] = None
        if validate_runtime:
            try:
                proof = general_read_result_api().validate(data, state, identity, owner, terminal, control)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_read:
                control['read_task_proof_error'] = str(invalid_read)
            else:
                control['read_task_proof'] = proof
                control['goal_verified'] = True
        else:
            control['read_task_proof_error'] = 'not evaluated during cleanup-only runtime observation'
    if terminal is not None and not hcsn_jd_domain(terminal,state) and not hcsn_flight_domain(terminal,state) and shopping_transaction_api().applies(terminal, state):
        control['goal_verified'] = False
        control['shopping_transaction_proof'] = None
        control['shopping_transaction_proof_error'] = None
        if validate_runtime:
            try:
                proof = shopping_transaction_api().validate(data, state, identity, owner, terminal, control,
                                                           general_read_result_api())
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_shopping:
                control['shopping_transaction_proof_error'] = str(invalid_shopping)
            else:
                control['shopping_transaction_proof'] = proof
                control['goal_verified'] = proof.get('verified') is True
        else:
            control['shopping_transaction_proof_error'] = 'not evaluated during cleanup-only runtime observation'
    reconcile_shopping_preview(data, state, identity, owner, terminal, control, validate_runtime)
    reconcile_mini5_runtime(data, state, terminal, control)
    reconcile_mini15_note(data,state,identity,owner,terminal,control,validate_runtime)
    control['controller_runtime_handoff'] = data.get('controller_runtime_handoff')
    control['controller_handoff_evidence_error'] = data.get('controller_handoff_evidence_error')
    control['owner_preselection'] = data.get('owner_preselection')
    control['owner_preselection_evidence_error'] = data.get('owner_preselection_evidence_error')
    if terminal is not None and terminal.get('grounding_rejections', []) != []:
        control['grounding_rejections_verified'] = False
        control['grounding_rejection_proof'] = None
        control['grounding_rejection_proof_error'] = None
        if validate_runtime:
            try:
                native_tool_receipts_api()  # Install the original pinned native validator.
                if state.get('expected_profile')==general_read_result_api().MINI_PROFILE:
                    single_ax_mini_api()
                proof = general_read_result_api().validate_grounding(
                    data, state, identity, owner, terminal, control)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError, subprocess.TimeoutExpired) as invalid_grounding:
                control['grounding_rejection_proof_error'] = str(invalid_grounding)
                control['goal_verified'] = False
                control['tool_workflow_complete'] = False
            else:
                control['grounding_rejections_verified'] = True
                control['grounding_rejection_proof'] = proof
        else:
            control['grounding_rejection_proof_error'] = 'not evaluated during cleanup-only runtime observation'
            control['goal_verified'] = False
            control['tool_workflow_complete'] = False
    if terminal is not None and single_ax_read_api().applies(terminal,state):
        # This is one original AX field, never the existing business goal.
        control['goal_verified'] = False
        control['model_reported_complete'] = False
        if validate_runtime:
            try:
                if state.get('expected_profile')=='minicpm47-35b-a3b-mobi047':
                    single_ax_mini_api()
                proof=single_ax_read_api().validate(data,state,terminal,control,identity)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_single:
                control['single_ax_read_proof_error']=str(invalid_single)
            else:
                control['single_ax_read_goal_verified']=True
                control['single_ax_read_proof']=proof
        else:
            control['single_ax_read_proof_error']='not evaluated during cleanup-only runtime observation'
    return control

def general_require_same(control, state, local_required=True):
    need(type(control) is dict and control.get('domain') == 'hepta.general-app-controller-state.v1'
         and control.get('legacy_control_synthesized') is False and control.get('start_observed') is True
         and control.get('task_id') == state.get('general_task_id')
         and control.get('task_id') not in state.get('general_pre_start_task_ids', [])
         and control.get('owner_sha256') == state.get('instruction_sha256')
         and sha(state['instruction'].encode()) == state['instruction_sha256'],
         'current GeneralApp evidence does not belong to this started instruction')
    if local_required:
        need(control.get('runtime_verified') is True
             and (not control.get('business_started') and control.get('target') is None
                  or control.get('target_verified') is True),
             'current GeneralApp local runtime/selected target was not verified')
    return control



def collect_controller_handoff_originals(state, data, capture):
    task = state.get('general_task_id')
    journal = data['files'].get('files/general-app-v1/' + str(task) + '/final-journal.json')
    if journal is None:
        return
    identity = general_journal_identity(journal['value'], state)
    if identity['target']['package'] != 'ctrip.android.view':
        return
    api = controller_handoff_api()
    data['controller_handoff_read_attempted'] = True
    for relative in api.sidecar_paths(state):
        capture(relative, controller_handoff_original=True)
    binding = api.plan(data, state)
    if binding is None:
        return
    previous = state.get('general_controller_handoff_attempt')
    need(previous is None or previous == binding, 'Controller handoff Start attempt changed')
    state['general_controller_handoff_attempt'] = binding
    for relative in api.attempt_paths(binding):
        need(api.allowed_path(relative, state), 'Controller handoff original record path differs')
        capture(relative, controller_handoff_original=True)


def collect_mini15_note_originals(state, data, terminal, capture):
    """Only same-task original ordinary Mini15 Note records; native collection stays unchanged."""
    api=notally_workflow_api()
    if not api.mini15_ordinary_applies(terminal,state):
        return
    try:
        total=0
        for relative in api.mini15_ordinary_paths(terminal,state):
            if relative in data['files']:
                record=data['files'][relative]
            else:
                record=capture(relative,notally_original=True)
            api.need(record is not None,'MINI15_ORIGINAL_RECORD_MISSING')
            total+=record['bytes']
            api.need(total<=api.MINI15_ORDINARY_MAX_BYTES,'MINI15_LINKED_BYTES')
    except (ValueError,KeyError,TypeError,AttributeError,UnicodeError) as invalid_note:
        data['mini15_ordinary_note_evidence_error']=str(invalid_note)

def reconcile_mini15_note(data,state,identity,owner,terminal,control,validate_runtime):
    api=notally_workflow_api()
    if terminal is None or not api.mini15_ordinary_applies(terminal,state):
        return
    control['goal_verified']=False
    control['ordinary_notally_proof']=None
    control['ordinary_notally_proof_error']=None
    if validate_runtime:
        try:
            api.need('mini15_ordinary_note_evidence_error' not in data,'MINI15_CAPTURE_INCOMPLETE')
            proof=api.validate_mini15_ordinary(data,state,identity,owner,terminal,control,
                                              general_read_result_api(),mini5_cleanup_api())
        except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_note:
            control['ordinary_notally_proof_error']=str(invalid_note)
        else:
            control['ordinary_notally_proof']=proof
            control['goal_verified']=True
    else:
        control['ordinary_notally_proof_error']='not evaluated during cleanup-only runtime observation'

def collect_general_observation(phone, state, out, label, values):
    """Read only fixed files or descendants of the same observed task nonce."""
    data = {'task_id': state.get('general_task_id'), 'files': {}, 'active_present': False,
            'recovery_ids': [], 'runtime': values.get('runtime')}
    index = 0
    def capture(relative, product_original=False, flight_original=False, litert_original=False, notally_original=False, notally_origin=None, calculator_original=False, native_tool_origin=None, general_read_original=False, shopping_preview_original=False, mini5_original=False, controller_handoff_original=False, owner_preselection_original=False, moto_original=False, moto_note_origin=None, note_selection_original=False, hcsn_flight_original=False, hcsn_jd_original=False, htp316_original=False):
        nonlocal index
        if htp316_original:
            need(htp316_note_api().allowed_path(relative,state),"state316 path outside its bound closure")
        if hcsn_jd_original:
            need(hcsn_jd_api().allowed_path(relative,state),'HCSN JD path is outside its bound closure')
        if hcsn_flight_original:
            need(hcsn_flight_api().allowed_path(relative,state),'HCSN flight path is outside its bound closure')
        if moto_note_origin is not None:
            raw=phone.private(relative,True,moto_note_origin=moto_note_origin)
        elif native_tool_origin is not None:
            raw=phone.private(relative,True,native_tool_origin=native_tool_origin)
        else:
            raw = (phone.private(relative, True) if notally_origin is None else
                   phone.private(relative, True, notally_origin=notally_origin))
        if raw is None:
            if hcsn_jd_original:
                data.setdefault('hcsn_jd_linked_absent',[]).append(relative)
            if hcsn_flight_original:
                data.setdefault('hcsn_flight_linked_absent',[]).append(relative)
            if flight_original:
                data.setdefault('flight_linked_absent', []).append(relative)
            return None
        if hcsn_flight_original and hcsn_flight_api().binary_path(relative):
            api=hcsn_flight_api()
            api.need(type(raw) is bytes and 0<len(raw)<=api.MAX_RECORD_BYTES,'HCSN_FLIGHT_BINARY_BOUND')
            index+=1;path=out/(label+'-general-%02d.png'%index);put(path,raw)
            record={'binary':True,'sha256':sha(raw),'bytes':len(raw),'source':reference(path),
                    'original_base64':base64.b64encode(raw).decode('ascii')}
            data['files'][relative]=record
            return record
        if owner_preselection_original and owner_preselection_api().binary_path(relative):
            api = owner_preselection_api()
            api.need(type(raw) is bytes and len(raw) <= api.MAX_OUTPUT_BYTES, 'PRESELECTION_OUTPUT_BOUND')
            index += 1
            path = out / (label + '-general-%02d.bin' % index)
            put(path, raw)
            record = {'binary': True, 'sha256': sha(raw), 'bytes': len(raw), 'source': reference(path),
                      'original_base64': base64.b64encode(raw).decode('ascii')}
            data['files'][relative] = record
            return record
        if ((flight_original and flight_calendar_api().binary_path(relative))
                or (product_original and product_workflow_api().binary_path(relative))
                or (shopping_preview_original and shopping_preview_api().binary_path(relative))):
            api = (shopping_preview_api() if shopping_preview_original else
                   flight_calendar_api() if flight_original else product_workflow_api())
            api.need(type(raw) is bytes and 0 < len(raw) <= api.MAX_BINARY_BYTES, 'LINKED_PNG_BOUND')
            index += 1
            path = out / (label + '-general-%02d.png' % index)
            put(path, raw)
            record = {'binary': True, 'sha256': sha(raw), 'bytes': len(raw), 'source': reference(path),
                      'original_base64': base64.b64encode(raw).decode('ascii')}
            data['files'][relative] = record
            return record
        native_text=(native_tool_origin is not None and relative.endswith('.txt')
                     or mini5_original and mini5_cleanup_api().text_file(relative))
        if htp316_selected(state):
            value=htp316_note_api().parse_record(raw,relative)
        elif hcsn_jd_original:
            api=hcsn_jd_api()
            api.need(type(raw) is bytes and 0<len(raw)<=api.MAX_RECORD_BYTES,'HCSN_JD_RECORD_BOUND')
            value=api.strict(raw.decode('utf-8','strict'))
            api.need(type(value) is dict,'HCSN_JD_RECORD_OBJECT')
        elif hcsn_flight_original:
            api=hcsn_flight_api()
            api.need(type(raw) is bytes and 0<len(raw)<=api.MAX_RECORD_BYTES,'HCSN_FLIGHT_RECORD_BOUND')
            value=api.strict(raw.decode('utf-8','strict'))
            api.need(type(value) is dict,'HCSN_FLIGHT_RECORD_OBJECT')
        elif note_selection_original:
            value = note_target_json(raw, 262144)
        elif moto_original:
            value = moto_notes_api().strict_json(raw)
        elif owner_preselection_original:
            value = owner_preselection_api().strict_json(raw)
        elif controller_handoff_original:
            value = controller_handoff_api().strict_json(raw)
        elif mini5_original:
            value = mini5_cleanup_api().parse_record(raw, relative)
        elif native_tool_origin is not None:
            api=native_tool_receipts_api()
            api.need(type(raw) is bytes and 0<len(raw)<=native_tool_origin.maximum,'NATIVE_LINKED_RECORD_BOUND')
            value=None if native_text else api.strict_json(raw.decode('utf-8','strict'))
            api.need(native_text or type(value) is dict,'NATIVE_LINKED_RECORD_OBJECT')
        elif general_read_original:
            api = general_read_result_api()
            api.need(type(raw) is bytes and 0 < len(raw) <= api.MAX_RECORD_BYTES, 'GENERAL_READ_LINKED_BOUND')
            value = api.strict_json(raw.decode('utf-8', 'strict'))
            api.need(type(value) is dict, 'GENERAL_READ_LINKED_OBJECT')
        elif calculator_original:
            api=calculator_workflow_api()
            api.need(type(raw) is bytes and 0<len(raw)<=api.MAX_RECORD_BYTES,'CALCULATOR_LINKED_RECORD_BOUND')
            value=api.strict_json(raw.decode('utf-8','strict'))
            api.need(type(value) is dict,'CALCULATOR_LINKED_RECORD_OBJECT')
        elif product_original or flight_original:
            api = flight_calendar_api() if flight_original else product_workflow_api()
            api.need(type(raw) is bytes and 0 < len(raw) <= api.MAX_RECORD_BYTES, 'LINKED_RECORD_BOUND')
            value = api.strict_json(raw.decode('utf-8', 'strict'))
            api.need(type(value) is dict, 'LINKED_RECORD_OBJECT')
        else:
            value = general_json(raw)
        index += 1
        path = out / (label + ('-general-%02d.txt' if native_text else '-general-%02d.json') % index)
        put(path, raw)
        record = {'value': value, 'sha256': sha(raw), 'bytes': len(raw), 'source': reference(path)}
        if (htp316_selected(state) or hcsn_jd_original or hcsn_flight_original or note_selection_original or moto_original or owner_preselection_original or controller_handoff_original or mini5_original or native_tool_origin is not None or calculator_original or general_read_original
                or relative in tuple('files/general-app-v1/'+str(state.get('general_task_id'))+'/'+n for n in ('task-owner.json','RESULT.json','final-journal.json'))
                or relative in tuple('files/general-app-routing-v1/'+str(state.get('general_task_id'))+'/'+n for n in ('REQUEST.json','RESULT.json'))
                or notally_original or litert_original or product_original or flight_original or notally_origin is not None
                or re.fullmatch(r'files/litert021-runs/[0-9a-f]{32}/note-request-[0-9a-f]{32}\.json', relative)
                or re.fullmatch(r'files/general-app-v1/[0-9a-f]{32}/(?:notally-plan|model)-[0-9a-f]{32}\.json', relative)):
            # Preserve the original JSONObject field order across HOST JSON serialization.
            # Existing Phone.private/current-task path checks still authorize this same read.
            record['original_utf8'] = raw.decode('utf-8', 'strict')
        data['files'][relative] = record
        return record
    active_path = 'files/general-app.active.v1.json'
    active = capture(active_path)
    initial_active = active
    if active is not None:
        values['markers']['general-app.active.v1.json'] = active['value']
        if state.get('start_attempted'):
            identity = general_journal_identity(active['value'], state)
            task = identity['task_id']
            need(task not in state.get('general_pre_start_task_ids', [])
                 and state.get('general_task_id') in (None, task), 'GeneralApp journal is not the new observed task')
            state['general_task_id'] = task
    task = state.get('general_task_id')
    if active is not None:
        # An App recovery checker can begin at any later task completion.
        # While its fixed global journal exists, keep Phone argv taskless:
        # preserve the full original journal and its existing strict identity
        # checks, but defer every same-task directory read to a later call.
        data.update(task_id=task, active_present=True, active_absence_bracketed=False,
                    task_details_deferred=True, observation_scope='fixed_active_journal_only')
        return data
    if state.get('start_attempted') and type(task) is str and re.fullmatch('[0-9a-f]{32}', task):
        need(task not in state.get('general_pre_start_task_ids', []), 'old GeneralApp task cannot be resumed')
        data['task_id'] = task
        for prefix, names in (
                ('files/general-app-routing-v1/' + task + '/', ('REQUEST.json', 'RESULT.json', 'CATALOGUE-CLEANUP.json')),
                ('files/general-app-v1/' + task + '/', ('task-owner.json', 'RESULT.json',
                                                       'RESOURCE-RESULT.json', 'final-journal.json'))):
            for name in names:
                capture(prefix + name)
        try:
            general_detached_history_api().collect(data,state,capture)
        except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_history:
            data['general_detached_history_error']=str(invalid_history)
        if state.get('note_target_set') is not None:
            note_target_set(state, require_started=True)
            for name in ('OFFER.json', 'MODEL.json'):
                capture('files/general-app-routing-v1/' + task + '/' + name, note_selection_original=True)
        if data['files'].get('files/general-app-routing-v1/' + task + '/CATALOGUE-CLEANUP.json') is not None:
            capture('files/general-app-routing-v1/' + task + '/CATALOGUE-FAILURE.json')
        try:
            owner_preselection_api().collect(state, data, capture)
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError) as invalid_preselection:
            data['owner_preselection_evidence_error'] = str(invalid_preselection)
        try:
            collect_controller_handoff_originals(state, data, capture)
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError) as invalid_handoff:
            data['controller_handoff_evidence_error'] = str(invalid_handoff)
        terminal = data['files'].get('files/general-app-v1/' + task + '/RESULT.json')
        if terminal is not None and single_ax_read_api().applies(terminal['value'],state):
            try:
                collect_single_ax_originals(phone,state,data,terminal['value'],out,label,capture)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_single:
                data['single_ax_linked_evidence_error']=str(invalid_single)
        if terminal is not None and terminal['value'].get('grounding_rejections', []) != []:
            try:
                api = general_read_result_api()
                api.grounding_context(data, state, terminal['value'], collect=True)
                linked = api.grounding_paths(terminal['value'], task)
                total = 0
                for relative in linked:
                    api.need(api.allowed_path(relative, state)
                             or re.fullmatch(re.escape('files/general-app-v1/'+task+'/')+
                                             r'model-[0-9a-f]{32}\.json', relative),
                             'GROUNDING_EXACT_ORIGINAL_PATH')
                    record = capture(relative, general_read_original=True)
                    api.need(record is not None, 'GROUNDING_ORIGINAL_FILE_MISSING')
                    total += record['bytes']
                    api.need(total <= api.MAX_GROUNDING_BYTES, 'GROUNDING_LINKED_BYTES_BOUND')
                if state.get('expected_profile')==api.MINI_PROFILE:
                    single_ax_mini_api().collect_grounding(phone,state,data,terminal['value'],out,label)
                else:
                    native = native_tool_receipts_api()
                    native_total = 0
                    native_seen = set()
                    # Each run must pass the complete original refusal/frame/model
                    # join before its fixed native receipt path can be authorized.
                    for run in api.grounding_runs(terminal['value'], task):
                        api.grounding_source(data, state, terminal['value'], run, collect=True)
                        for relative in native.native_paths(data, state, terminal['value'], [run]):
                            api.need(relative not in native_seen and len(native_seen) < api.MAX_GROUNDING_NATIVE_LINKS,
                                     'GROUNDING_NATIVE_LINK_BOUND')
                            native_seen.add(relative)
                            origin = native.origin(data, state, terminal['value'], relative)
                            received = capture(relative, native_tool_origin=origin)
                            native.finish(origin, received)
                            native_total += received['bytes']
                            api.need(native_total <= native.MAX_LINKED_BYTES, 'GROUNDING_NATIVE_BYTES_BOUND')
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError, subprocess.TimeoutExpired) as invalid_grounding:
                # This can fail the business proof, never a separately verified
                # resource cleanup. The original active-journal gates stay below.
                data['grounding_linked_evidence_error'] = str(invalid_grounding)
        if terminal is not None and moto_notes_api().applies(terminal['value']):
            try:
                moto_notes_api().collect(state,data,capture)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_moto:
                data['moto_notes_linked_evidence_error']=str(invalid_moto)
        if terminal is not None and htp316_selected(state):
            try:
                htp316_support_api().collect(terminal['value'], state, data, capture, htp316_note_api())
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_htp316:
                data['htp316_linked_evidence_error'] = str(invalid_htp316)
        elif terminal is not None and (hcsn_note_api().applies(terminal['value'],state) or hcsn_npu_note_api().applies(terminal['value'],state)):
            try:
                api=hcsn_npu_note_api() if terminal['value'].get('model_profile')==npu_business_api().PROFILE else hcsn_note_api();api.bind_paths(terminal['value'],state)
                for relative in api.paths_for(terminal['value'],task):
                    need(api.allowed_path(relative,state),'HCSN original task evidence scope differs')
                    capture(relative,notally_original=True)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_hcsn:
                data['notally_linked_evidence_error']=str(invalid_hcsn)
        elif terminal is not None and terminal['value'].get('notally_tool_workflow') is not None:
            try:
                linked_paths = notally_workflow_api().paths_for(terminal['value'], task)
            except (ValueError, KeyError, TypeError, AttributeError) as invalid_workflow:
                data['notally_linked_evidence_error'] = str(invalid_workflow)
            else:
                for relative in linked_paths:
                    if notally_workflow_api().native_receipt_relative(relative):
                        try:
                            origin = notally_workflow_api().native_receipt_origin(data, state, terminal['value'])
                        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as unknown_native_origin:
                            data['notally_linked_evidence_error'] = str(unknown_native_origin)
                            break
                        try:
                            received = capture(relative, notally_origin=origin)
                            notally_workflow_api().finish_native_receipt_read(origin, received)
                        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_native_receipt:
                            data['notally_linked_evidence_error'] = str(invalid_native_receipt)
                            break
                    else:
                        capture(relative, notally_original=True)
        if (terminal is not None and notally_workflow_api().mini_note(terminal['value'])
                and 'notally_linked_evidence_error' not in data):
            try:
                # The typed original plan first fixes one task/request/worker.
                # Its existing held-FD reader has a separate exact 35-leaf scope;
                # no Mini native path is added to Phone.private's v1 allowlist.
                notally_workflow_api().collect_mini(phone,state,data,terminal['value'],out,label,
                                                   single_ax_mini_api())
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_mini:
                data['notally_linked_evidence_error']=str(invalid_mini)
        if terminal is not None and terminal['value'].get('product_search_tool_workflow') is not None:
            try:
                api = product_workflow_api()
                seen = set()
                total = 0
                # Original typed record names one additional same-task source frame.
                for expansion in range(3):
                    linked_paths = api.paths_for(terminal['value'], task, data)
                    pending = [p for p in linked_paths if p not in seen]
                    if not pending:
                        break
                    for relative in pending:
                        seen.add(relative)
                        record = capture(relative, product_original=True)
                        if record is not None:
                            total += record['bytes']
                            api.need(total <= api.MAX_LINKED_BYTES, 'LINKED_BYTES_BOUND')
                api.need(set(api.paths_for(terminal['value'], task, data)) <= seen,
                         'PRODUCT_LINK_EXPANSION_INCOMPLETE')
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_workflow:
                # Optional business evidence cannot rewrite separately evaluated cleanup.
                data['product_linked_evidence_error'] = str(invalid_workflow)
        if terminal is not None and calculator_workflow_api().applies(terminal['value']):
            try:
                api=calculator_workflow_api()
                seen=set();total=0
                for expansion in range(3):
                    paths=api.paths_for(terminal['value'],task,data)
                    pending=[p for p in paths if p not in seen]
                    if not pending:break
                    for relative in pending:
                        seen.add(relative)
                        received=capture(relative,calculator_original=True)
                        if received is not None:
                            total+=received['bytes']
                            api.need(total<=api.MAX_LINKED_BYTES,'CALCULATOR_LINKED_BYTES_BOUND')
                api.need(set(api.paths_for(terminal['value'],task,data))<=seen,'CALCULATOR_LINK_EXPANSION_INCOMPLETE')
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError) as invalid_calculator:
                data['calculator_linked_evidence_error']=str(invalid_calculator)
        if terminal is not None and not hcsn_jd_domain(terminal['value'],state) and not hcsn_flight_domain(terminal['value'],state) and flight_calendar_api().search_diagnostics_applicable(terminal['value'], state):
            try:
                flight_calendar_api().collect_search_diagnostics(phone, state, data, capture)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_search_diagnostic:
                # Original unadmitted bytes are diagnostic only; cleanup and goal are unchanged.
                data['flight_search_generation_diagnostic_error'] = str(invalid_search_diagnostic)
        if terminal is not None and hcsn_jd_domain(terminal['value'],state):
            try:collect_hcsn_jd_originals(terminal['value'],state,data,capture)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_hcsn_jd:
                data['hcsn_jd_linked_evidence_error']=str(invalid_hcsn_jd)
        elif terminal is not None and hcsn_flight_domain(terminal['value'],state):
            try:
                collect_hcsn_flight_originals(terminal['value'],state,data,capture)
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError,RuntimeError,OSError) as invalid_hcsn_flight:
                data['hcsn_flight_linked_evidence_error']=str(invalid_hcsn_flight)
        elif terminal is not None and flight_calendar_api().applies(terminal['value']):
            try:
                api = flight_calendar_api()
                seen = set()
                total = 0
                # Each expansion consumes only typed IDs in the already read original
                # task records. No directory enumeration or record-supplied path.
                for expansion in range(3):
                    linked_paths = api.paths_for(terminal['value'], task, data)
                    pending = [p for p in linked_paths if p not in seen]
                    if not pending:
                        break
                    for relative in pending:
                        seen.add(relative)
                        record = capture(relative, flight_original=True)
                        if record is not None:
                            total += record['bytes']
                            api.need(total <= api.MAX_LINKED_BYTES, 'LINKED_BYTES_BOUND')
                api.need(set(api.paths_for(terminal['value'], task, data)) <= seen,
                         'LINK_EXPANSION_INCOMPLETE')
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_flight:
                data['flight_calendar_linked_evidence_error'] = str(invalid_flight)
        if terminal is not None and not hcsn_jd_domain(terminal['value'],state) and not hcsn_flight_domain(terminal['value'],state) and (calculator_workflow_api().native_applies(terminal['value'])
                or flight_calendar_api().native_flight(terminal['value'].get('calendar_read_grant'))
                or product_workflow_api().native_product(terminal['value'])):
            try:
                api=native_tool_receipts_api()
                runs=(calculator_workflow_api().native_runs(terminal['value'],task,data)
                      if calculator_workflow_api().native_applies(terminal['value']) else
                      product_workflow_api().native_receipt_runs(terminal['value'],task,data)
                      if product_workflow_api().native_product(terminal['value']) else
                      flight_calendar_api().native_receipt_runs(terminal['value'],task,data))
                linked=api.native_paths(data,state,terminal['value'],runs)
                total=0
                for relative in linked:
                    origin=api.origin(data,state,terminal['value'],relative)
                    received=capture(relative,native_tool_origin=origin)
                    api.finish(origin,received)
                    total+=received['bytes']
                    api.need(total<=api.MAX_LINKED_BYTES,'NATIVE_LINKED_BYTES_BOUND')
            except (ValueError,KeyError,TypeError,AttributeError,UnicodeError) as invalid_native:
                data['native_tool_linked_evidence_error']=str(invalid_native)
        if terminal is not None and general_read_result_api().applies(terminal['value'], state):
            try:
                api = general_read_result_api()
                total = 0
                for relative in api.paths_for(terminal['value'], task):
                    record = capture(relative, general_read_original=True)
                    if record is not None:
                        total += record['bytes']
                        api.need(total <= api.MAX_LINKED_BYTES, 'GENERAL_READ_LINKED_BYTES_BOUND')
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_read:
                data['read_task_linked_evidence_error'] = str(invalid_read)
        if terminal is not None and shopping_transaction_api().applies(terminal['value'], state):
            try:
                api = shopping_transaction_api()
                seen = set()
                total = 0
                # The original terminal names the one attempt even when dispatch
                # failed before a successful step was appended. Its original
                # claim then supplies the two bounded preparation observations.
                for linked_stage in range(2):
                    linked = api.paths_for(terminal['value'], task, data)
                    pending = [p for p in linked if p not in seen]
                    if not pending:
                        break
                    for relative in pending:
                        api.need(api.allowed_path(relative, state), 'SHOPPING_LINKED_PATH')
                        seen.add(relative)
                        record = data['files'].get(relative)
                        if record is None or 'original_utf8' not in record:
                            record = capture(relative, general_read_original=True)
                        if record is not None:
                            total += record['bytes']
                            api.need(total <= api.MAX_LINKED_BYTES, 'SHOPPING_LINKED_BYTES_BOUND')
                api.need(all(p in seen for p in api.paths_for(terminal['value'], task, data)),
                         'SHOPPING_LINKED_STAGE_BOUND')
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_shopping:
                data['shopping_linked_evidence_error'] = str(invalid_shopping)
        if terminal is not None and shopping_preview_api().applies(terminal['value'], state):
            try:
                collect_shopping_preview_originals(state, data, terminal['value'], capture)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_preview:
                data['shopping_preview_linked_evidence_error'] = str(invalid_preview)
        if terminal is not None:
            collect_mini15_note_originals(state,data,terminal['value'],capture)
        if mini5_cleanup_api().is_profile(state):
            try:
                collect_mini5_originals(phone, state, data, capture, out, label)
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_mini5:
                data['mini5_cleanup_evidence_error'] = str(invalid_mini5)
        if terminal is not None and litert_cleanup_api().is_profile(state):
            try:
                litert_cleanup_api().collect(phone, state, data, capture, out, label,
                    types.SimpleNamespace(put=put, encoded=encoded, reference=reference))
            except (ValueError, KeyError, TypeError, AttributeError, UnicodeError) as invalid_litert:
                data['litert_cleanup_evidence_error'] = str(invalid_litert)
        if terminal is not None and terminal['value'].get('cleanup_known') is False:
            base = 'files/general-app-v1/' + task
            q = shlex.quote(base)
            script = ('if [ -d ' + q + ' ] && [ ! -L ' + q + ' ]; then\n'
                      'for item in ' + q + '/recovery-*; do\n'
                      '[ -d "$item" ] && [ ! -L "$item" ] || continue\n'
                      'printf \'%s\\n\' "$item"\n'
                      'done\n'
                      'elif [ -e ' + q + ' ] || [ -L ' + q + ' ]; then exit 41; fi')
            phone.scripts.add(script)
            _, raw = phone.command(['run-as', PKG, 'sh', '-c', script], 'general-owned-recovery-list')
            need(len(raw) <= 16384, 'GeneralApp recovery inventory exceeds bound')
            paths = raw.decode('ascii', 'strict').splitlines()
            need(len(paths) <= 16 and len(paths) == len(set(paths)), 'GeneralApp recovery inventory ambiguous')
            pattern = re.escape(base + '/recovery-') + r'([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})'
            ids = []
            for path in paths:
                match = re.fullmatch(pattern, path)
                need(match is not None, 'GeneralApp recovery path is outside the exact current task')
                ids.append(match.group(1))
            state['general_recovery_ids'] = sorted(ids)
            data['recovery_ids'] = sorted(ids)
            for request in sorted(ids):
                prefix = base + '/recovery-' + request + '/'
                for name in ('original-journal.json', 'RESULT.json', 'absence-proof.json',
                             'completed-broker-origin.json', 'before-retire.json', 'cleanup-attempt.json'):
                    capture(prefix + name)
                retired = capture(prefix + 'retired-owner-origin.json')
                if retired is not None:
                    value = retired['value']
                    need(retired['bytes'] <= 16384 and value.get('schema') == 'hepta.general-app-retired-owner-origin.v1'
                         and value.get('task_id') == task and type(value.get('permission_preparation_present')) is bool,
                         'GeneralApp retired-owner fixed origin read domain differs')
                    if value['permission_preparation_present']:
                        for name in ('GENERAL-PERMISSION-START.json', 'GENERAL-PERMISSION-RESULT.json'):
                            capture(base + '/' + name)
        # A current absence is re-read after the scoped records. No old terminal
        # receipt is allowed to erase an active journal observed at this boundary.
        active = capture(active_path)
        if active is not None:
            identity = general_journal_identity(active['value'], state)
            need(identity['task_id'] == task, 'GeneralApp active task changed during evidence read')
            values['markers']['general-app.active.v1.json'] = active['value']
        else:
            data['files'].pop(active_path, None)
            values['markers'].pop('general-app.active.v1.json', None)
    data['active_present'] = active is not None
    data['active_absence_bracketed'] = initial_active is None and active is None
    if data.get('owner_preselection_read_attempted') is True and 'owner_preselection_evidence_error' not in data:
        try:
            data['owner_preselection'] = owner_preselection_api().validate(data, state)
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError) as invalid_preselection:
            data['owner_preselection_evidence_error'] = str(invalid_preselection)
    if (data.get('controller_handoff_read_attempted') is True
            and data.get('owner_preselection_read_attempted') is not True
            and 'controller_handoff_evidence_error' not in data):
        try:
            data['controller_runtime_handoff'] = controller_handoff_api().validate(data, state)
        except (ValueError, KeyError, TypeError, AttributeError, UnicodeError, RuntimeError, OSError) as invalid_handoff:
            data['controller_handoff_evidence_error'] = str(invalid_handoff)
    return data

def general_stop_subject(observation, state):
    status = general_reconcile(observation, state, validate_runtime=False)
    general_require_same(status, state, local_required=False)
    need(status.get('start_observed') is True and status.get('cleanup_known') is not True,
         'GeneralApp task is already cleaned up or its original Start is unproven')
    return status


def general_recovery_subject(observation, state):
    status = general_reconcile(observation, state, validate_runtime=False)
    general_require_same(status, state, local_required=False)
    journal = observation.get('general', {}).get('files', {}).get('files/general-app.active.v1.json', {}).get('value', {})
    need(status.get('cleanup_known') is not True and
         (status.get('phase') == 'terminal' or journal.get('state') in ('CLOSING', 'CLEANUP_UNKNOWN', 'RELEASED')),
         'GeneralApp recovery is not for the same terminal or closing original task')
    return status


def read_start_settings(phone, state, out, label):
    if state.get('selection_mode') == 'web-helper':
        return web_helper_api().start_settings(phone, state, out, label)
    if state.get('selection_mode') == 'general':
        return general_start_settings(phone, state, out, label)
    background_raw = phone.private('shared_prefs/background-ui-choice-v1.xml')
    background = preferences(background_raw)
    put(out / (label + '-background-preferences.xml'), background_raw)
    need(background.get('enabled') is True, 'background display operation must be enabled in the App')
    config_raw = phone.private('files/model/runtime-config.json')
    config = runtime_configuration(json.loads(config_raw))
    need(config['model_profile'] not in ('sico-gui-2b-q4_k_m', 'gui-owl-1.5-2b-instruct-i1-q4_0-q8-projector') or config.get('visual_mode') != 'tools',
         'Selected visual tools profile requires the GeneralApp task entry')
    put(out / (label + '-runtime-config.json'), config_raw)
    refs = {'background': reference(out / (label + '-background-preferences.xml')),
            'runtime': reference(out / (label + '-runtime-config.json'))}
    selected = None
    selected_profile_target_wire = None
    if state['selection_mode'] == 'automatic':
        raw = phone.private('shared_prefs/background-auto-targets-v1.xml')
        put(out / (label + '-automatic-preferences.xml'), raw)
        settings = preferences(raw).get('settings')
        need(type(settings) is str and len(settings.encode()) <= 65536, 'saved automatic target settings missing')
        snapshot = json.loads(settings)
        need(snapshot.get('schema') == 'hepta.background-auto-targets.v1' and snapshot.get('automatic') is True
             and type(snapshot.get('targets')) is list and re.fullmatch('[0-9a-f]{64}', str(snapshot.get('sha256'))),
             'owner-enabled automatic target list is missing or malformed')
        matches = []
        for entry in snapshot['targets']:
            if entry.get('package') != state['target_package']:
                continue
            if entry.get('display_mode') == 'personal_independent':
                user = 0
                need(type(entry.get('uid')) is int and 10000 <= entry['uid'] < 100000, 'personal target UID missing')
            elif entry.get('display_mode') == 'profile_independent':
                identity = profile_wire_identity(entry.get('profile_target_wire'))
                need(identity['package'] == entry['package'], 'managed target package differs')
                user = identity['user']
            else:
                raise RuntimeError('selected target does not use an independent display')
            if user == state['target_user']:
                matches.append(entry)
        need(len(matches) == 1, 'one exact saved App instance must match the requested target')
        selected = matches[0]
        selected_profile_target_wire = selected.get('profile_target_wire')
        need(type(selected.get('model_profile')) is str and selected['model_profile']
             and selected.get('compute') in ('gpu', 'npu')
             and re.fullmatch('[0-9a-f]{64}', str(selected.get('identity_sha256'))),
             'saved automatic target must select a local GPU or NPU model')
        preferred_profile, preferred_compute = selected['model_profile'], selected['compute']
        refs['automatic'] = reference(out / (label + '-automatic-preferences.xml'))
    else:
        choice = json.loads(background.get('selection', 'null'))
        need(type(choice) is dict and choice.get('initial') == state['target_package']
             and type(choice.get('packages')) is list, 'explicit saved initial target differs')
        personal = background.get('independent_personal_display') is True
        managed = background.get('independent_profile_display') is True
        need(personal != managed and (personal if state['target_user'] == 0 else managed),
             'explicit target must use the correct independent display mode')
        matches = [e for e in choice['packages'] if e.get('package') == state['target_package']]
        need(len(matches) == 1 and type(matches[0].get('uid')) is int
             and matches[0]['uid'] // 100000 == state['target_user'], 'explicit target full UID differs')
        selected = matches[0]
        if state['target_user'] != 0:
            selected_profile_target_wire = choice.get('profile_target_wire')
            identity = profile_wire_identity(selected_profile_target_wire)
            need(identity['user'] == state['target_user'] and identity['package'] == state['target_package'],
                 'explicit managed target wire differs')
        preferred_profile, preferred_compute = config['model_profile'], config['compute']
        need(preferred_compute in ('gpu', 'npu'), 'manual task must use local GPU or NPU compute')
    if state.get('expected_profile'):
        need(preferred_profile == state['expected_profile'], 'configured preferred model differs from this explicit test')
    if state.get('expected_compute'):
        need(preferred_compute == state['expected_compute'], 'configured preferred compute differs from this explicit test')
    value = {'mode': state['selection_mode'], 'target_package': state['target_package'], 'target_user': state['target_user'],
             'selected_entry': selected, 'selected_profile_target_wire': selected_profile_target_wire,
             'profile_wire_host_validation': 'identity_prefix_and_full_wire_equality_only_not_installation_authority',
             'preferred_profile': preferred_profile, 'preferred_compute': preferred_compute,
             'current_runtime': config, 'files': refs, 'App_still_performs_installation_scope_and_runtime_validation': True}
    put(out / (label + '-start-settings.json'), encoded(value))
    return value


# MainActivity's automatic idle presentation prefixes only the saved configuration.
# The target-specific model is independently bound by read_start_settings().
_SAVED_MODEL_DISPLAY_NAMES = ('LFM3-1.7B', 'MiniCPM5-2B', 'Spark-X2.6-4B', 'Gemma 4 E4B QAT', 'Gemma 4 E2B QAT', 'Nemotron 3.5 Bolt E4B（实验）', 'LFM2.5-8B-A1B（实验）', 'LFM3-VL 2B（视觉候选）', 'Sico-GUI 4B（视觉实验）', 'GUI-Owl 1.5 4B（视觉候选）', 'Gemma 4 E2B（视觉实验）', 'Qwen 3.5 4B（实验）', 'Qwen 3.5 4B fraQtl v2（实验）', 'Qwen 3.5 9B（实验）', 'Bonsai 2 9B（实验）', 'Orvena 4B（实验）', 'Nanbeige4.2 3B（实验）', 'MiniCPM-V 4.7 35B-A3B（专家流式实验）', 'Gemma 4 E2B LiteRT GPU（实验）', 'Gemma 4 E2B LiteRT GPU（2K 实验）')


def start_readiness_visible(node,state):
    return edit1gpu_scope_api().readiness(node,state)

def require_start_ui(observation, state):
    nodes = focused(observation, state)
    fields = [n for n in nodes if n.get('class') == 'android.widget.EditText'
              and n.get('editable') is True and n.get('visible') is True and n.get('text') == state['instruction']]
    need(len(fields) == 1, 'the reviewed visible instruction must equal this new goal exactly')
    need(any(start_readiness_visible(n, state) for n in nodes),
         'ordinary local model/accessibility readiness is not visible')


def reconcile_business(observation, state, validate_runtime=True):
    if state.get('selection_mode') == 'web-helper':
        return web_helper_api().reconcile(observation, state, validate_runtime)
    if state.get('contacts_model_read_attempt'):
        return contacts_model_read_api().reconcile(observation, state)
    if state.get('xiaomi_home_readonly_attempt'):
        return xiaomi_readonly_api().reconcile(observation,state)
    if state.get('explicit_readonly_attempt'):
        return explicit_readonly_api().reconcile(observation, state)
    if state.get('selection_mode') == 'general':
        if not state.get('start_attempted'):
            return {'domain': 'hepta.general-app-controller-state.v1', 'task_id': None,
                    'start_observed': False, 'business_started': False, 'business_result_claimed': False,
                    'legacy_control_synthesized': False}
        status = general_reconcile(observation, state, validate_runtime=validate_runtime)
        negative = observation.get('start_refusal')
        if type(negative) is dict and negative.get('validated') is True:
            start_refusal_api().release_admission(observation, state, time.monotonic())
            need(status.get('start_observed') is False and status.get('task_id') is None,
                 'original rejection conflicts with General task reconciliation')
            if negative.get('schema') == start_refusal_api().PRE_ADMISSION_FAILURE_PROTOCOL+'.observation':
                need(status.get('active') is False and status.get('business_started') is False
                     and status.get('cleanup_known') is False,
                     'returned Run failure cannot replace admitted task or cleanup evidence')
                status.update(phase='FAILED_AFTER_HANDOFF_BEFORE_ADMISSION', start_refusal_observed=True,
                              start_refusal_binding=negative['binding'], created_run=True,
                              allocated_task_id=negative['allocated_task_id'], business_admitted=False,
                              app_cleanup_established=False, business_result_claimed=False)
            else:
                status.update(phase='START_REJECTED_BEFORE_RUN', start_refusal_observed=True,
                              start_refusal_binding=negative['binding'], business_result_claimed=False)
        if status.get('start_observed') is True:
            state['general_start_observed'] = True
        if status.get('business_started') is True:
            state['business_start_observed'] = True
        state['general_last_observation'] = status
        return status
    control = observation.get('control', {})
    if not state.get('start_attempted'):
        return {'start_attempted': False, 'task_id': None}
    task = control.get('task_id')
    if not state.get('business_task_id') and type(task) is str and re.fullmatch('[0-9a-f]{32}', task) and task != state.get('pre_start_task_id'):
        need(control.get('origin') == 'user_button' and control.get('instruction_sha256') == state['instruction_sha256']
             and control.get('app_uid') == 10481, 'new task is not this ordinary instruction/App UID')
        state['business_task_id'] = task
        state['business_start_observed'] = True
    if state.get('business_task_id') and task == state['business_task_id']:
        require_same_task(control, state, local_required=validate_runtime)
        if not validate_runtime:
            return {'start_attempted': True, 'start_confirmed': True, 'task_id': task,
                    'status': control.get('status'), 'running': control.get('running'), 'pending': control.get('pending'),
                    'stop_identity_only': True, 'runtime_qualification_claimed': False}
        config = runtime_configuration(observation.get('runtime'))
        selected = state['start_settings']
        need(config['model_profile'] == selected['preferred_profile'] and config['compute'] == selected['preferred_compute']
             and config['compute'] in ('gpu', 'npu') and config['context_tokens'] == 8192 and config['threads'] == 4
             and runtime_tools_mode(config), 'started runtime does not match captured preferred local tools configuration')
        target = require_started_target(control, state)
        state['started_target_observed'] = target
        state['started_runtime_observed'] = config
        state['last_business_status'] = control.get('status')
        return {'start_attempted': True, 'start_confirmed': True, 'task_id': task,
                'status': control.get('status'), 'running': control.get('running'), 'pending': control.get('pending'),
                'blocked': control.get('blocked'), 'cleanup_known': control.get('cleanup_known'),
                'runtime': config, 'selected_target': target, 'business_result_claimed': False}
    return {'start_attempted': True, 'start_confirmed': bool(state.get('business_task_id')),
            'task_id': state.get('business_task_id'), 'status': 'AWAITING_ORIGINAL_START_RECONCILIATION',
            'automatic_retry': False, 'business_result_claimed': False}


def require_started_target(control, state):
    if state.get('selection_mode') == 'web-helper':
        return web_helper_api().started_target(control, state)
    request = control.get('background_request')
    package, user = state['target_package'], state['target_user']
    need(type(request) is dict and request.get('mode') == 'background'
         and request.get('bootstrap_package') == package and request.get('allowed_packages') == [package],
         'started background scope is not this exact target package')
    need(all(request.get(key) is False for key in ('main_display_fallback', 'home_allowed', 'bootstrap_model_issued'))
         and request.get('display_scope_mode_source') == 'immutable_start_selection'
         and request.get('display_scope_mode_grants_authority') is False,
         'started task does not retain isolated owner-selected display provenance')
    mode = 'public_own_group_no_credentials_v1' if user else 'public_own_group_personal_no_credentials_v1'
    need(request.get('display_scope_mode') == mode, 'started task display/user mode differs')
    selection = request.get('owner_task_selection')
    need(type(selection) is dict and selection.get('schema') == 'hepta.owner-task-app-selection.v1'
         and selection.get('owner_sha256') == state['instruction_sha256']
         and selection.get('effective_initial_package') == package
         and selection.get('effective_allowed_packages') == [package]
         and selection.get('effective_scope_within_selected_apps') is True
         and selection.get('package_from_model_or_screen') is False
         and selection.get('grants_tool_authority') is False,
         'started target is not bound to the same original owner instruction')
    expected_wire = state['start_settings'].get('selected_profile_target_wire')
    if user:
        need(type(expected_wire) is str and request.get('profile_target_wire') == expected_wire,
             'started managed App installation differs from the exact saved instance')
        identity = profile_wire_identity(expected_wire)
        need(identity['user'] == user and identity['package'] == package
             and request.get('profile_target_sha256') == identity['wire_bytes_sha256'],
             'started managed target identity is incomplete')
    else:
        need('profile_target_wire' not in request and 'profile_target_sha256' not in request,
             'personal target unexpectedly has a managed-profile identity')
        identity = {'user': 0, 'package': package, 'uid': state['start_settings']['selected_entry']['uid']}
    return {'source': 'current_control_session_background_request',
            'target': identity, 'display_scope_mode': mode,
            'App_still_performs_full_installation_and_dispatch_validation': True}


def idle_ui_proof(phone, state, out, app):
    require_idle(app)
    receipt = json.loads(read_reference(state['latest_inspection']))
    observation = json.loads(read_reference(receipt['observation']))
    controls = [node for node in focused(observation, state)
                if node.get('text') == '选择本地模型' and node.get('visible') is True
                and node.get('enabled') is True and node.get('clickable') is True]
    need(len(controls) == 1, 'current visible enabled Select Local Model control is not unique')
    control = {key: controls[0].get(key) for key in
        ('window_id', 'package', 'class', 'id', 'text', 'bounds', 'visible', 'enabled', 'clickable')}
    review = Path(receipt['observation']['path']).parent
    policy_paths = sorted(review.glob('policy-capture*.json'))
    need(policy_paths and (review / 'policy-capture.json').is_file(), 'live helper policy receipt missing')
    value = {'schema': 'hepta.ordinary-idle-ui-observation.v1',
        'serial': SERIAL, 'package': PKG, 'app_uid': 10481, 'phone_boot': state['phone_boot'],
        'apk_sha256': state['apk_sha256'], 'version_code': state['version_code'],
        'verified_at_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'session_id': state['session_id'], 'observed_host_monotonic': time.monotonic(),
        'inspection': state['latest_inspection'], 'raw_accessibility_json': receipt['observation'],
        'raw_frame': receipt['frame'], 'model_control': control, 'app_observation': app,
        'helper': {key: state.get(key) for key in
            ('remote', 'pid', 'helper_process_identity', 'generation', 'display_id', 'display_group_id', 'display_name',
             'bound_display_readback', 'bound_screen_power_lease', 'host_boot', 'phone_boot', 'task')},
        'helper_dex_sha256': DEX_SHA, 'ordinary_activation': state['ordinary_activation'],
        'live_helper_policy_files': [reference(path) for path in policy_paths],
        'current_app_idle_and_no_captured_marker': True,
        'benchmark_complete_admission_claimed': False,
        'remaining_benchmark_checks': ['current native and diagnostic process inventory',
            'runtime-settings and controller transaction sidecars',
            'Android low-memory status', 'current files/native-library/APK/runner binding',
            'fresh exact helper PID UID start-ticks generation display and deadline revalidation']}
    path = out / 'IDLE-UI-OBSERVATION.json'
    put(path, encoded(value))
    return reference(path)

def unchanged_stop_pixels(receipt, actual, selected):
    left, top, right, bottom = map(int, selected['bounds'].split())
    with helper_api.Image.open(io.BytesIO(read_reference(receipt['frame']))) as old, \
         helper_api.Image.open(io.BytesIO(read_reference(actual['frame']))) as fresh:
        need(old.size == fresh.size == (720, 1280), 'review frame geometry changed')
        a = old.convert('RGBA').crop((left, top, right, bottom)).tobytes()
        b = fresh.convert('RGBA').crop((left, top, right, bottom)).tobytes()
        need(a == b and a, 'the reviewed Stop control changed visually')
    return {'scope': 'exact_reviewed_stop_control_pixels', 'bounds': selected['bounds'],
            'rgba_sha256': sha(a), 'whole_frame_equal': receipt['frame']['sha256'] == actual['frame']['sha256']}


def app_observation(phone, out, label):
    with start_refusal_api().observation_window(phone, out, label, time.monotonic):
        values = {'markers': {}, 'files': {}}
        agent_api = explicit_readonly_api()
        agent_path = 'files/explicit-agent.active.v1.json'
        agent_script = agent_api.private_script(agent_path, 196608, False)
        phone.scripts.add(agent_script)
        agent_rc, agent_raw = phone.command(['run-as', PKG, 'sh', '-c', agent_script],
            'explicit-agent-admission-marker', allowed=(0, 40))
        agent_meta = {'relative_path': agent_path, 'exit_code': agent_rc,
            'grants_action_authority': False, 'automatic_retry': False}
        if agent_rc == 0:
            agent_body, agent_stat = agent_api.parse_private(agent_raw, 196608, False)
            agent_file = out / (label + '-explicit-agent.active.v1.json')
            put(agent_file, agent_body)
            agent_meta.update(present=True, stat=agent_stat, original=reference(agent_file))
            values['markers']['explicit-agent.active.v1.json'] = agent_meta
            values['files']['explicit-agent.active.v1.json'] = reference(agent_file)
        else:
            need(agent_rc == 40 and agent_raw == b'', 'explicit-agent marker absence is unknown')
            agent_meta['missing'] = True
        put(out / (label + '-explicit-agent-marker-read.json'), encoded(agent_meta))
        contacts = contacts_model_read_api().collect(phone, phone.state, out, label, explicit_readonly_context())
        values['contacts_model_read'] = contacts
        if phone.state.get('contacts_model_read_attempt'):
            phone.state.pop('contacts_model_read_proof', None)
            if contacts.get('status') in ('ORIGINAL_TERMINAL_COLLECTED', 'ORIGINAL_RECOVERY_COLLECTED'):
                contacts['proof'] = contacts_model_read_api().evaluate(phone, phone.state, out, contacts, label, explicit_readonly_context())
            values['markers'].update(contacts_model_read_api().other_barriers(phone, out, label, explicit_readonly_context()))
            intent = contacts_model_read_api().require_intent(phone.state)
            if intent['dispatch_attempted'] and not phone.state.get('contacts_model_read_proof', {}).get('resource_cleanup_verified'):
                values['markers']['contacts_model_read_unclosed'] = {'task_id': contacts.get('task_id'), 'cleanup_known': False}
        if contacts.get('active_journal_present'):
            values['markers']['contacts-model-read.active.v1.json'] = {'present': True, 'original': contacts['active_journal_meta']}
        raw = phone.private('files/control-session.json', True)
        if raw is not None:
            put(out / (label + '-control.json'), raw)
            values['control'] = json.loads(raw)
            values['files']['control'] = reference(out / (label + '-control.json'))
        control = values.get('control', {})
        task = control.get('task_id')
        if type(task) is str and re.fullmatch('[0-9a-f]{32}', task):
            phone.state['observed_control_task_id'] = task
        for name in ('background-session.active.json', 'web-helper.active.json',
                     'control-session.interrupted.json', 'background-permission-interrupted.json',
                     'qualification-scope.json', 'local-tool-benchmark-pending.json'):
            raw = phone.private('files/' + name, True)
            if raw is not None:
                path = out / (label + '-' + name)
                put(path, raw)
                values['markers'][name] = ({'present': True, 'original': reference(path),
                    'foreign_scope_not_adopted': True, 'grants_action_authority': False}
                    if name == 'local-tool-benchmark-pending.json' else json.loads(raw))
                values['files'][name] = reference(path)
        known = phone.state.get('business_task_id') or phone.state.get('observed_control_task_id')
        if not phone.state.get('contacts_model_read_attempt') and type(known) is str and re.fullmatch('[0-9a-f]{32}', known):
            raw = phone.private('files/control-tasks/' + known + '/result.json', True)
            if raw is not None:
                path = out / (label + '-task-result.json')
                put(path, raw)
                values['task_result'] = json.loads(raw)
                values['files']['task_result'] = reference(path)
        raw = phone.private('files/model/runtime-config.json', True)
        if raw is not None:
            path = out / (label + '-runtime-config.json')
            put(path, raw)
            values['runtime'] = json.loads(raw)
            values['files']['runtime'] = reference(path)
        if phone.state.get('selection_mode') == 'general' and not phone.state.get('contacts_model_read_attempt'):
            values['general'] = collect_general_observation(phone, phone.state, out, label, values)
            values['start_refusal'] = start_refusal_api().observe(phone, phone.state, out, label, values, start_refusal_context())
            located = start_refusal_api().admitted_task(values['start_refusal'], phone.state)
            if located is not None:
                # Locator only: the original collector and validators retain every
                # task/owner/runtime/target/resource/cleanup/business evidence gate.
                phone.state['general_task_id'] = located
                phone.state['general_admitted_locator'] = values['start_refusal']['locator']
                values['general'] = collect_general_observation(phone, phone.state, out, label + '-admitted', values)
            if phone.state.get('start_attempted') and phone.state.get('general_task_id'):
                values['general_status'] = general_reconcile(values, phone.state, validate_runtime=False)
        if phone.state.get('explicit_readonly_attempt'):
            values['explicit_readonly'] = explicit_readonly_api().collect(
                phone, phone.state, out, label, explicit_readonly_context())
            explicit = values['explicit_readonly']
            if explicit.get('cleanup_known') is not True and explicit.get('no_inner_request_dispatched') is not True:
                values['markers']['explicit_readonly_v2'] = {
                    'once_id': explicit.get('once_id'), 'task_id': explicit.get('task_id'),
                    'phase': explicit.get('phase'), 'inner_cleanup_known': False}
        if phone.state.get('xiaomi_home_readonly_attempt'):
            values['xiaomi_home_readonly']=xiaomi_readonly_api().collect(phone,phone.state,out,label,xiaomi_readonly_context(),values)
            xiaomi=values['xiaomi_home_readonly']
            if xiaomi.get('cleanup_known') is not True:
                values['markers']['xiaomi_home_readonly_request']={'phase':xiaomi.get('phase'),'cleanup_known':False}
        put(out / (label + '-summary.json'), encoded(values))
        if phone.state.get('selection_mode') == 'web-helper':
            values['web'] = web_helper_api().collect(phone, phone.state, out, label, values)
        return values


def _physical_once(phone, out, label):
    value = p.main_snapshot(phone, out, helper_api, label)
    p.require_no_escape(value)
    _, power_raw = phone.command(['dumpsys', 'power'], label + '-power')
    put(out / (label + '-power.txt'), power_raw)
    power = p.physical_power.parse_snapshot((out / (label + '-displays.txt')).read_text(), power_raw.decode())
    for display in (0, 1):
        need(power['displays'][display]['type'] == 'INTERNAL', 'physical display identity unavailable')
    activities = (out / (label + '-activities.txt')).read_bytes()
    recent = (out / (label + '-recents.txt')).read_bytes()
    snapshot = p.outer_recent.projection(recent, activities, phone.state['phone_boot'], p.strict_main_task_ids)
    put(out / (label + '-parsed.json'), encoded({'physical': value, 'power': power, 'tasks': snapshot}))
    if phone.state.get('physical_baseline'):
        p.require_main_unchanged(phone.state['physical_baseline'], value)
    return {'physical': value, 'power': power, 'tasks': snapshot}


def _physical_recheck_deadline(state, began, inspection):
    started = state.get('host_started_monotonic')
    need(type(started) in (int, float) and math.isfinite(started) and 0 <= started <= began,
         'original helper observation lifetime is unknown')
    deadlines = [began + 20, started + 900]
    if inspection is not None:
        receipt = json.loads(read_reference(inspection))
        need(all(receipt.get(k) == state.get(k) for k in
                 ('session_id', 'generation', 'display_id', 'task', 'host_boot', 'phone_boot', 'apk_sha256')),
             'original reviewed observation identity differs')
        observed = receipt.get('observed_host_monotonic')
        need(type(observed) in (int, float) and math.isfinite(observed) and 0 <= observed <= began,
             'original reviewed observation clock is unknown')
        deadlines.append(observed + 120)
    return min(deadlines)


def _physical_hard_refusal(state, error):
    state['physical_change_latched'] = True
    state['physical_guard_kind'] = ('CONFIRMED_ISOLATION_VIOLATION' if isinstance(error, p.IsolationViolation)
                                    else 'UNCLASSIFIED_HARD_REFUSAL')
    state['physical_guard_error'] = type(error).__name__ + ': ' + str(error)


def physical(phone, out, label):
    need(phone.state.get('physical_observation_policy') == PHYSICAL_OBSERVATION_POLICY,
         'new physical observation policy requires its own new controller session')
    need(not phone.state.get('physical_change_latched'), 'previous physical refusal remains latched; no conversion or reset')
    began = time.monotonic()
    inspection = phone.state.get('latest_inspection')
    try:
        return _physical_once(phone, out, label)
    except p.ObservationIncoherent as error:
        # The original action always fails. A coherent diagnostic recheck is
        # not a replacement inspection and cannot continue tap/Start/release.
        phone.state['latest_inspection'] = None
        phone.state['physical_guard_kind'] = 'INCOHERENT_READ'
        phone.state['physical_guard_error'] = type(error).__name__ + ': ' + str(error)
        record = {'schema': 'hepta.ordinary-physical-read-recheck.v1', 'initial_error': str(error),
                  'initial_details': error.details, 'initial_host_monotonic': began,
                  'original_inspection': inspection, 'current_action_refused': True,
                  'input_replayed': False, 'baseline_reset': False, 'maximum_rechecks': 1,
                  'recheck_attempted': False, 'recheck_read_commands': 0}
        phone.state['physical_observation_recheck'] = record
        saved_command = phone.command
        try:
            deadline = _physical_recheck_deadline(phone.state, began, inspection)
            record['original_bound_deadline_monotonic'] = deadline
            if time.monotonic() >= deadline:
                record['status'] = 'NOT_ATTEMPTED_ORIGINAL_DEADLINE_EXPIRED'
            else:
                directory = out / (label + '-read-only-recheck')
                directory.mkdir(mode=0o700)
                allowed = {('dumpsys', 'window', 'displays'), ('dumpsys', 'window', 'windows'),
                           ('dumpsys', 'activity', 'activities'), ('dumpsys', 'display'),
                           ('dumpsys', 'activity', 'recents'), ('dumpsys', 'power')}
                def bounded_read(argv, read_label, **kwargs):
                    need(tuple(argv) in allowed and record['recheck_read_commands'] < 8,
                         'physical recheck may only complete the one original read census')
                    left = deadline - time.monotonic()
                    if left <= 0:
                        raise p.ObservationIncoherent('original read-only recheck deadline expired')
                    kwargs['timeout'] = min(kwargs.get('timeout', 20), left)
                    record['recheck_read_commands'] += 1
                    return saved_command(argv, read_label, **kwargs)
                phone.command = bounded_read
                record['recheck_attempted'] = True
                _physical_once(phone, directory, label)
                if time.monotonic() >= deadline:
                    raise p.ObservationIncoherent('complete recheck exceeded its original deadline')
                record['status'] = 'COHERENT_READ_CURRENT_ACTION_STILL_REFUSED'
                record['parsed'] = reference(directory / (label + '-parsed.json'))
        except p.ObservationIncoherent as again:
            record['status'] = 'RECHECK_INCONCLUSIVE_NO_THIRD_READ'
            record['recheck_error'] = str(again)
        except BaseException as hard:
            _physical_hard_refusal(phone.state, hard)
            record['status'] = phone.state['physical_guard_kind']
            record['recheck_error'] = type(hard).__name__ + ': ' + str(hard)
            raise
        finally:
            phone.command = saved_command
            record['finished_host_monotonic'] = time.monotonic()
            put(out / (label + '-observation-recheck.json'), encoded(record))
        raise p.ObservationIncoherent('current action refused after an incoherent physical read; obtain a new inspection', record)
    except BaseException as error:
        _physical_hard_refusal(phone.state, error)
        raise


MAIN_VD_MODE = 'ordinary_main_vd_v1'
MAIN_COMPONENT = PKG + '/' + PKG + '.MainActivity'

def ordinary_main_mode(state):
    mode = state.get('controller_entry_mode')
    need(mode is None or type(mode) is str and mode == MAIN_VD_MODE,
         'unknown controller entry mode')
    if mode is None:
        return False
    need(state.get('selection_mode') == 'general' and type(state.get('target_user')) is int
         and state['target_user'] == 10,
         'ordinary Main VD mode is only the original work-profile General path')
    return True

def controller_rows(snapshot, *, main_vd=False):
    need(type(main_vd) is bool, 'explicit controller row mode required')
    matches = []
    for section in ('live_tasks', 'internal', 'visible', 'hidden'):
        for row in snapshot[section].values():
            names = [row.get('activity_component'), row.get('base_component')]
            names += [a.get('component') for a in row.get('activities', [])] if type(row.get('activities')) is list else []
            if (COMPONENT in names or row.get('affinity') == '10481:' + PKG + '.background_control'
                    or main_vd and (MAIN_COMPONENT in names or row.get('affinity') == '10481:' + PKG)):
                matches.append((section, row))
    return matches


def bind_task(snapshot, state):
    main_vd = ordinary_main_mode(state)
    component = MAIN_COMPONENT if main_vd else COMPONENT
    affinity = '10481:' + PKG + ('' if main_vd else '.background_control')
    rows = [row for row in snapshot['live_tasks'].values() if row.get('display_id') == state['display_id']]
    need(len(rows) == 1, 'owned display must contain one controller task')
    task = rows[0]
    children = task.get('activities', [])
    need(task.get('parent_task_id') is None and task.get('user_id') == 0
         and task.get('affinity') == affinity
         and len(children) == 1 and children[0].get('component') == component and children[0].get('user_id') == 0,
         'exact controller task identity differs')
    recent = snapshot['internal'].get(str(task['task_id']))
    need(recent is not None and recent.get('full_uid') == 10481 and recent.get('last_display_id') == state['display_id']
         and recent.get('dump_task_token') == task.get('dump_task_token'), 'current task/recents UID binding differs')
    value = {'task_id': task['task_id'], 'dump_task_token': task['dump_task_token'],
             'activity_token': children[0]['dump_activity_token'], 'display_id': state['display_id'],
             'user_id': 0, 'uid': 10481, 'component': component, 'generation': state['generation'],
             'phone_boot': state['phone_boot']}
    need(all(row.get('task_id') == value['task_id'] for _, row in controller_rows(snapshot, main_vd=main_vd)), 'another controller task exists')
    if state.get('task'):
        need(value == state['task'], 'controller task identity was replaced')
    state['task'] = value
    return value


def live(phone, state, out, label):
    need(not state.get('released') and time.monotonic() - state['host_started_monotonic'] < 900,
         'original helper lifetime ended; no renewal')
    activation_summary, activation_ref = activation_api().before_live(phone, state, out, label, helper_api)
    _, raw = phone.command(['sha256sum', state['remote'] + '/probe.dex'], label + '-dex')
    need(raw.decode().split()[0] == DEX_SHA, 'owned helper dex changed')
    namespace = types.SimpleNamespace(owned=owned, SERIAL=SERIAL, PHONE_BOOT=state['phone_boot'],
        _bounded_policy_transport_ref={'source': reference(Path(transport.__file__).resolve()), 'historic_binding_used': False})
    value = transport.policy(phone, state, out, helper_api, label, namespace)
    activation_api().after_live(value, state, activation_summary, activation_ref)
    return value


def focused(observation, state):
    windows = observation.get('windows')
    need(type(windows) is list and windows and all(type(w) is dict and w.get('display_id') == state['display_id'] for w in windows),
         'foreign or unknown display window')
    selected = [window for window in windows if window.get('focused') is True]
    need(len(selected) == 1, 'one current focused Hepta window required')
    window = selected[0]
    need(type(window.get('id')) is int and window['id'] > 0 and type(window.get('root')) is dict
         and window['root'].get('package') == PKG, 'focused window is not Hepta')
    nodes = p.flatten({'windows': [window]})
    need(nodes and all(n.get('package') == PKG and n.get('window_id') in (None, window['id']) for n in nodes), 'foreign focused node')
    return nodes


def inspect(phone, state, out):
    live(phone, state, out, 'policy-capture')
    observation = p.observe(phone, state, out, helper_api)
    focused(observation, state)
    note_general_ui_task(observation, state)
    original = phone.command
    def capture_command(cmd, label, *args, **kwargs):
        if label == 'publish-owned-capture-request':
            pattern = (r"umask 077; printf '%s\\n' ([0-9a-f-]{36}) > " + re.escape(state['remote']) +
                       r'/capture.request-\1.tmp && mv ' + re.escape(state['remote']) + r'/capture.request-\1.tmp ' + re.escape(state['remote']) + '/capture')
            need(cmd[:2] == ['sh', '-c'] and len(cmd) == 3 and re.fullmatch(pattern, cmd[2]), 'capture request changed')
            phone.scripts.add(cmd[2])
        return original(cmd, label, *args, **kwargs)
    phone.command = capture_command
    try:
        capture = p.capture_frame(phone, state, out, helper_api)
    finally:
        phone.command = original
    need(capture['uptime_ms'] >= observation['uptime_ms'], 'capture response predates AX observation')
    receipt = {'schema': 'hepta.ordinary-ui-inspection.v1', 'session_id': state['session_id'],
        'generation': state['generation'], 'display_id': state['display_id'], 'task': state['task'],
        'host_boot': state['host_boot'], 'phone_boot': state['phone_boot'], 'apk_sha256': state['apk_sha256'],
        'observed_host_monotonic': time.monotonic(), 'observation': reference(out / 'observation.json'),
        'frame': reference(out / 'frame.png'), 'capture': reference(out / 'capture.json')}
    put(out / 'INSPECTION.json', encoded(receipt))
    state['latest_inspection'] = reference(out / 'INSPECTION.json')
    return state['latest_inspection']


def launch_command(state):
    component = PKG + ('/.MainActivity' if ordinary_main_mode(state) else '/.BackgroundControlActivity')
    display = state['bound_display_readback']
    need(type(state.get('display_id')) is int and state['display_id'] > 1, 'owned display missing')
    return ['am', 'start', '-W', '--display', str(state['display_id']), '-a', 'android.intent.action.MAIN',
        '-c', 'android.intent.category.LAUNCHER', '-n', component, '-f', '0x18800000',
        '--es', 'task', state['instruction'], '--es', 'hepta_control_generation', state['generation'],
        '--ei', 'hepta_control_display_id', str(state['display_id']),
        '--es', 'hepta_control_display_unique_id', display['display_unique_id'],
        '--es', 'hepta_control_display_name', display['display_name']]


def fresh_capabilities(phone, state, out):
    remote = '/data/local/tmp/hepta-vdisplay-cap-' + uuid.uuid4().hex
    state['capability_remote'] = remote
    phone.command(['mkdir', '-m', '700', remote], 'new-capability-directory')
    script = ('umask 022; CLASSPATH=' + state['remote'] + '/probe.dex /system/bin/app_process /system/bin ' +
              MAINCLASS + ' ' + remote + ' --capabilities-only')
    phone.scripts.add(script)
    _, raw = phone.command(['run-as', PKG, 'su', '-c', script], 'fresh-capabilities')
    need(raw.strip() == b'capabilities_only_complete', 'capability process did not finish')
    value = owned.policy_valid(json.loads(p.read(phone, remote + '/capabilities.json', 'capabilities')))
    need(value.get('capabilities_only') is True and value.get('display_created') is False
         and value.get('accessibility_connected') is False and value.get('ui_input') is False
         and value.get('display_id') == -1, 'capability-only scope differs')
    groups = []
    for key in ('physical_display_access', 'direct_physical_display_access'):
        access = value[key]
        rows = access.get('observations')
        need(access.get('process_uid') == 0 and access.get('virtual_display_created') is False
             and access.get('generation') == value['generation'], 'capability identity differs')
        need(type(rows) is list and [r.get('requested_display_id') for r in rows] == [0, 1], 'both physical observations required')
        for row in rows:
            need(row.get('status') == 'READBACK_OBSERVED' and row.get('owner_uid') == 0
                 and row.get('display_type') == 1 and isinstance(row.get('unique_id'), str) and row['unique_id']
                 and type(row.get('display_group_id')) is int, 'physical identity unknown')
            if key == 'physical_display_access':
                need(row.get('get_display_null') is False and row.get('is_valid') is True
                     and row.get('actual_display_id') == row['requested_display_id']
                     and row.get('group_identity_verified') is True, 'physical Display unknown')
            else:
                need(row.get('binder_returned_null') is False and row.get('display_info_read_completed') is True,
                     'physical DisplayInfo unknown')
        groups.append([(r['requested_display_id'], r['display_group_id'], r['unique_id']) for r in rows])
    need(groups[0] == groups[1] and groups[0][0][1] != groups[0][1][1], 'physical group readbacks disagree')
    put(out / 'fresh-capabilities.json', encoded(value))
    state['fresh_capabilities'] = reference(out / 'fresh-capabilities.json')


def owned_helper_script(state):
    return ('umask 022; CLASSPATH=' + state['remote'] + '/probe.dex /system/bin/setsid /system/bin/app_process /system/bin ' +
            MAINCLASS + ' ' + state['remote'] + ' >' + state['remote'] + '/helper.log 2>&1 </dev/null &')


_PRECREATE_BUSY_GUARD = {'path': '/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/runtime-base-r1/controller/deps/admission/CURRENT_DOMAIN_GUARD.py', 'bytes': 29368, 'sha256': 'fba419256355db3b1d76796ae233bf35f7c4a871f945e247f5df1a73bd6ec502'}

def precreate_busy_domain_census(phone, state, out, before):
    need(phone.state is state and phone.outer_display is None
         and state.get('status') == 'CREATING_FRESH_ORDINARY_UI'
         and not state.get('released') and not state.get('physical_change_latched')
         and not any(state.get(k) for k in ('pid', 'generation', 'display_id', 'helper_launch_attempted',
             'helper_create_receipt_budget', 'ui_launch_attempted', 'start_attempted')),
         'full busy census is only for this fresh pre-helper create')
    phone.lock_check()
    started = state.get('host_started_monotonic')
    need(type(started) in (int, float) and math.isfinite(started)
         and 0 <= started <= time.monotonic(), 'original create clock is unavailable')
    deadline = started + 900.0
    directory = out / 'precreate-busy-domains'
    directory.mkdir(mode=0o700)
    guard_raw = read_reference(_PRECREATE_BUSY_GUARD)
    namespace = {'__name__': 'pinned_precreate_busy_domains', 'PKG': PKG,
        'USERS': {0: 10481, 10: 1010481},
        'PREFERENCES': ('files/model/runtime-config.json', 'shared_prefs/background-ui-choice-v1.xml',
            'shared_prefs/background-auto-targets-v1.xml', 'shared_prefs/general-app-ui-v1.xml'),
        'hashlib': hashlib, 'json': json, 'pathlib': __import__('pathlib'),
        're': re, 'shlex': shlex, 'time': time, 'out': directory,
        'r': {'physical_baseline': before['physical']}, 'observation': p,
        'power_parser': p.physical_power, 'digest': lambda path: sha(regular(path)),
        'original': {'main_worker_census': main_worker_census, 'require_idle': require_idle,
            'general_json': general_json}}
    exec(compile(guard_raw, _PRECREATE_BUSY_GUARD['path'], 'exec'), namespace)
    fixed = {
        ('pm', 'list', 'packages', '-U', PKG),
        ('pm', 'list', 'packages', '--user', '0', '-U', PKG),
        ('pm', 'list', 'packages', '--user', '10', '-U', PKG),
        ('dumpsys', 'window', 'displays'), ('dumpsys', 'window', 'windows'),
        ('dumpsys', 'activity', 'activities'), ('dumpsys', 'display'),
        ('dumpsys', 'activity', 'recents'), ('dumpsys', 'power'),
        ('ps', '-A', '-o', 'UID,PID,PPID,ARGS'), ('ps', '-A', '-o', 'UID,PID,NAME')}

    def call(label, args, required=True):
        need(type(label) is str and re.fullmatch(r'precreate-domain(?:-[a-z0-9]+)*', label),
             'only this precreate census label is allowed')
        need(type(args) is list and all(type(x) is str and '\x00' not in x for x in args),
             'invalid precreate census argv')
        cmd = args
        if len(args) == 5 and args[:4] == ['run-as', PKG, 'sh', '-c']:
            need(required is False, 'fixed private census read required')
            phone.scripts.add(args[4])
        elif len(args) == 7 and args[:6] == ['run-as', PKG, '--user', '10', 'sh', '-c']:
            need(required is False, 'fixed profile10 private census read required')
            # The pinned guard builds this exact run-as argv; preserve Phone.allow.
            script = shlex.join(args)
            phone.scripts.add(script)
            cmd = ['sh', '-c', script]
        elif args == ['sh', '-c', namespace['SERVICES_COMMAND']]:
            phone.scripts.add(args[2])
        else:
            need(tuple(args) in fixed and required is True, 'non-census command refused')
        left = deadline - time.monotonic()
        need(left > 0, 'original create lifetime expired before busy census read')
        rc, raw = phone.command(cmd, label, timeout=min(20.0, left),
            allowed=(0,) if required else (0, 40))
        put(directory / (label + '.stdout'), raw)
        return raw.decode('utf-8', 'strict').strip(), rc
    namespace['call'] = call
    namespace['scoped_users']('precreate-domain')
    census_name = 'readonly_census' if ordinary_main_mode(state) else 'background_create_census'
    proof = namespace[census_name]('precreate-domain')
    need(time.monotonic() < deadline, 'original create lifetime expired after busy census')
    phone.lock_check()
    state['precreate_busy_domain_census'] = {'schema': SCHEMA + '.precreate-busy-domain.v1',
        'shared_guard': dict(_PRECREATE_BUSY_GUARD), 'census': proof, 'census_function': census_name,
        'canonical_lock_held_by_original_caller': True, 'helper_not_yet_created': True,
        'marker_count': 10, 'marker_users': [0, 10],
        'contacts_complete_service_census': True, 'current_action_input_authority': False,
        'automatic_retry': False, 'original_deadline_host_monotonic': deadline}
    return state['precreate_busy_domain_census']


def create(phone, state, out, session, dex):
    before_app = app_observation(phone, out, 'before-create')
    require_idle(before_app)
    before = physical(phone, out, 'before-create')
    need(not controller_rows(before['tasks'], main_vd=ordinary_main_mode(state)),
         'preexisting recovery controller; no move or delete is allowed')
    _, processes = phone.command(['ps', '-A', '-o', 'PID,ARGS'], 'before-helper-processes')
    need(not any(name in processes.decode() for name in BUSY), 'model/broker/display helper currently active')
    precreate_busy_domain_census(phone, state, out, before)
    state['physical_baseline'] = before['physical']
    state['idle_subject_at_create'] = reference(out / 'before-create-control.json')
    raw = regular(dex)
    need(len(raw) == 111940 and sha(raw) == DEX_SHA, 'exact qualified ordinary inserted helper dex required')
    phone.command(['mkdir', '-m', '700', state['remote']], 'new-owned-directory')
    phone.wire(['push', str(dex), state['remote'] + '/probe.dex'], 'push-owned-helper')
    _, raw = phone.command(['sha256sum', state['remote'] + '/probe.dex'], 'helper-readback')
    need(raw.decode().split()[0] == DEX_SHA, 'pushed helper differs')
    activation_api().prepare_new_dex(phone, state, out, session, helper_api)
    fresh_capabilities(phone, state, out)
    script = owned_helper_script(state)
    phone.scripts.add(script)
    need(not state.get('helper_launch_attempted') and not state.get('helper_create_receipt_budget'),
         'helper creation budget is single use; never renew or replay')
    started = time.monotonic()
    until = started + 25.0
    state['helper_create_receipt_budget'] = {
        'schema': SCHEMA + '.helper-create-receipt-budget.v1', 'session_id': state['session_id'],
        'helper_dex_sha256': DEX_SHA, 'seconds': 25.0,
        'started_host_monotonic': started, 'deadline_host_monotonic': until,
        'automatic_retry': False, 'phone_lifetime_extended': False}
    state['helper_launch_attempted'] = True
    persist(session, state)
    phone.command(['run-as', PKG, 'su', '-c', script], 'start-owned-helper', deadline=until)
    created = None
    while time.monotonic() < until:
        raw = p.read(phone, state['remote'] + '/created.json', 'read-created', deadline=until)
        if raw:
            if time.monotonic() >= until:
                put(out / 'created-after-receipt-deadline.json', raw)
                break
            created = json.loads(raw)
            put(out / 'created.json', raw)
            break
        time.sleep(.15)
    activation_bundle, activation_ref = activation_api().observe(phone, state, out, 'power-activation-create', helper_api)
    state['ordinary_activation_observed'] = activation_ref
    need(created is not None, 'helper launch has no receipt; never launch it again automatically')
    need(created.get('profile') == owned.PROFILE and created.get('uid') == 0
         and type(created.get('display_id')) is int and created['display_id'] > 1
         and created.get('requested_flags') == 89417 and created.get('display_flags') == 7040
         and created.get('ttl_ms') == 900000 and created.get('ime_policy') == 'hide'
         and created.get('capture_secure') is False and created.get('always_unlocked') is True, 'helper isolation policy differs')
    policy = owned.policy_valid(created['policy_before'])
    state['bound_display_readback'] = owned.display_valid(created['display_readback'])
    state.update({key: created[key] for key in ('display_id', 'display_group_id', 'generation', 'pid', 'display_name')})
    state['bound_screen_power_lease'] = owned.screen_power_valid(created.get('screen_power_lease'), state)
    activation_api().bind_created(activation_bundle, activation_ref, state, created,
        dict(before, _created_path=out / 'created.json', _precreate_path=out / 'before-create-parsed.json'), helper_api)
    state['keyguard_locked_before'] = policy['keyguard_locked']
    phone.outer_display = state['display_id']
    state['created_host_monotonic'] = time.monotonic()
    persist(session, state)
    live(phone, state, out, 'policy-prelaunch')
    immediate = physical(phone, out, 'before-launch')
    need(not controller_rows(immediate['tasks'], main_vd=ordinary_main_mode(state)), 'controller appeared before launch')
    if ordinary_main_mode(state):
        state['ordinary_main_vd_admission'] = {
            'schema': 'hepta.ordinary-main-vd-admission.v1',
            'session_id': state['session_id'], 'generation': state['generation'],
            'display_id': state['display_id'], 'phone_boot': state['phone_boot'],
            'before_create': reference(out / 'before-create-parsed.json'),
            'before_launch': reference(out / 'before-launch-parsed.json'),
            'preexisting_main_or_background_tasks': 0, 'existing_task_moved_or_removed': False}
    need(phone.private('files/control-session.json') == read_reference(state['idle_subject_at_create']), 'App changed before UI launch')
    state['ui_launch_attempted'] = True
    persist(session, state)
    phone.command(launch_command(state), 'recovery-prefill-only')
    after = physical(phone, out, 'after-launch')
    bind_task(after['tasks'], state)
    persist(session, state)
    remaining = state['created_host_monotonic'] + 9 - time.monotonic()
    if remaining > 0:
        time.sleep(remaining)
    review = out / 'review'
    review.mkdir(mode=0o700)
    result = inspect(phone, state, review)
    app = app_observation(phone, out, 'after-create')
    require_idle(app)
    need(app.get('control') == before_app.get('control'), 'ordinary prefill changed the idle controller')
    state['status'] = 'AWAITING_ORDINARY_UI_CONFIG_OR_START'
    return {'inspection': result, 'display_id': state['display_id'], 'generation': state['generation'], 'phone_inputs': 0}


def selected_button(observation, state, label, x, y, node_id=None):
    need((type(label) is str and label and label != 'null') or (type(node_id) is str and node_id and node_id != 'null'),
         'an exact reviewed label or resource ID is required')
    rows = []
    for node in focused(observation, state):
        if label is not None and node.get('text') != label:
            continue
        if node_id is not None and node.get('id') != node_id:
            continue
        if not (node.get('clickable') is True or node.get('checkable') is True):
            continue
        if node.get('enabled') is not True or node.get('visible') is not True:
            continue
        match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(node.get('bounds')))
        need(match is not None, 'control bounds unavailable')
        left, top, right, bottom = map(int, match.groups())
        if 0 <= left < right <= 720 and 0 <= top < bottom <= 1280 and left < x < right and top < y < bottom:
            rows.append({key: node.get(key) for key in ('window_id', 'package', 'class', 'id', 'text',
                'description', 'bounds', 'clickable', 'checkable', 'checked', 'selected', 'enabled', 'visible')})
    need(len(rows) == 1, 'tap is not inside one unique current enabled Hepta control')
    return rows[0]


SETTINGS_DIALOG_TITLES = ('选择本地模型 · Gemma GPU 2048 / 4096 · GUI-Owl2B 4096 · 其余 8192 · 4 线程', '选择本地模型 · GUI-Owl2B / Gemma GPU 4096 · 其余 8192 · 4 线程', '选择本地模型 · GUI-Owl2B 4096 / 其余 8192 · 4 线程', '自动目标与模型（最多 6 个应用实例，每个选一项）', '选择本地模型')



def require_apps_scroll_arguments(args):
    command = getattr(args, 'command', 'scroll-apps')
    need(command in ('scroll-apps', 'scroll-general-apps'), 'unknown catalogue scroll command')
    title = '选择工作资料应用的方式' if command == 'scroll-general-apps' else '选择后台查看的应用'
    need(command != 'scroll-general-apps' or args.node_id == 'android:id/select_dialog_listview',
         'General selector requires its exact normal dialog ListView resource ID')
    need(args.inspection is not None and type(args.frame_sha256) is str
         and re.fullmatch('[0-9a-f]{64}', args.frame_sha256)
         and args.dialog_title == title and type(args.list_bounds) is str
         and args.direction in ('forward', 'backward'),
         'catalogue scroll requires the exact reviewed app-selector title, frame, ListView and direction')
    need(all(getattr(args, k, None) is None for k in
             ('x', 'y', 'end_x', 'end_y', 'viewport_bounds', 'anchor_text', 'anchor_bounds'))
         and not args.start_task and not args.stop_task and not args.owner_task_ui,
         'catalogue scroll derives its own bounded gesture; no caller coordinates or task flags')

def apps_swipe_command(state, target, direction):
    need(type(state.get('display_id')) is int and state['display_id'] > 1,
         'catalogue scroll cannot target a physical display')
    need(type(target) is dict and target.get('package') == PKG
         and target.get('class') == 'android.widget.ListView'
         and target.get('dialog_title') in ('选择后台查看的应用', '选择工作资料应用的方式')
         and (target.get('dialog_title') != '选择工作资料应用的方式'
              or target.get('id') == 'android:id/select_dialog_listview')
         and all(target.get(k) is True for k in ('visible', 'enabled', 'scrollable')),
         'scroll target is not the exact admitted Hepta app catalogue ListView')
    match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(target.get('bounds')))
    need(match is not None and direction in ('forward', 'backward'),
         'reviewed catalogue geometry and direction required')
    left, top, right, bottom = map(int, match.groups())
    need(0 <= left < right <= 720 and 0 <= top < bottom <= 1280
         and right-left > 48 and bottom-top > 176, 'catalogue geometry is invalid')
    distance = min(240, (bottom-top-48)//2)
    x, middle = (left+right)//2, (top+bottom)//2
    y = middle + distance//2 if direction == 'forward' else middle - distance//2
    end_y = y-distance if direction == 'forward' else y+distance
    need(64 <= abs(end_y-y) <= min(480, (bottom-top-48)//2)
         and left+24 <= x <= right-24 and top+24 <= y <= bottom-24
         and top+24 <= end_y <= bottom-24, 'derived catalogue gesture leaves the reviewed ListView')
    return ['input', '-d', str(state['display_id']), 'swipe',
            str(x), str(y), str(x), str(end_y), '250']

def selected_apps_list(observation, state, title, bounds, node_id=None):
    need(title in ('选择后台查看的应用', '选择工作资料应用的方式'),
         'only an exact normal Hepta app catalogue dialog is admitted')
    need(title != '选择工作资料应用的方式' or node_id == 'android:id/select_dialog_listview',
         'General selector requires its exact ListView resource ID')
    nodes = focused(observation, state)
    headings = [node for node in nodes if node.get('text') == title and node.get('visible') is True]
    need(len(headings) == 1, 'one exact currently visible reviewed settings dialog title required')
    match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(bounds))
    need(match is not None, 'the exact reviewed ListView bounds are required')
    left, top, right, bottom = map(int, match.groups())
    need(0 <= left < right <= 720 and 0 <= top < bottom <= 1280 and right-left > 48 and bottom-top > 176,
         'reviewed settings ListView geometry is invalid')
    if title == '选择工作资料应用的方式':
        need(sum(node.get('class') == 'android.widget.ListView' and node.get('visible') is True
                 for node in nodes) == 1, 'General selector requires one visible ListView')
    lists = [node for node in nodes if node.get('class') == 'android.widget.ListView'
             and node.get('visible') is True and node.get('enabled') is True and node.get('scrollable') is True
             and node.get('bounds') == bounds and (node_id is None or node.get('id') == node_id)]
    need(len(lists) == 1, 'one exact visible enabled scrollable Hepta ListView required')
    selected = {key: lists[0].get(key) for key in
        ('window_id', 'package', 'class', 'id', 'bounds', 'visible', 'enabled', 'scrollable')}
    selected['dialog_title'] = title
    return selected


def scroll_apps(phone, state, out, session, args):
    require_apps_scroll_arguments(args)
    general = getattr(args, 'command', 'scroll-apps') == 'scroll-general-apps'
    need(not general or state.get('selection_mode') == 'general',
         'General catalogue scrolling requires this original General task UI')
    need(state.get('target_user') == 10 and type(state.get('target_package')) is str
         and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', state['target_package']),
         'catalogue scroll requires the original explicit work-profile target')
    need(not state.get('physical_change_latched'), 'previous isolation check failed')
    need(not state.get('start_attempted') and not state.get('explicit_readonly_attempt'),
         'catalogue scrolling is allowed only before this original goal/request dispatch')
    receipt_ref = reference(args.inspection)
    need(receipt_ref == state.get('latest_inspection') and receipt_ref['sha256'] not in state['used_inspections'],
         'inspection is stale or already consumed')
    receipt = json.loads(read_reference(receipt_ref))
    need(receipt['session_id'] == state['session_id'] and receipt['task'] == state['task']
         and receipt['generation'] == state['generation'] and receipt['display_id'] == state['display_id']
         and receipt['apk_sha256'] == state['apk_sha256']
         and 0 <= time.monotonic()-receipt['observed_host_monotonic'] <= 120,
         'reviewed frame lifetime/identity differs')
    need(sha(read_reference(receipt['frame'])) == args.frame_sha256, 'reviewed PNG SHA differs')
    old_ob = json.loads(read_reference(receipt['observation']))
    original = selected_apps_list(old_ob, state, args.dialog_title, args.list_bounds, args.node_id)
    command = apps_swipe_command(state, original, args.direction)
    x, y, end_x, end_y = map(int, command[4:8])
    before = physical(phone, out, 'before-apps-scroll')
    bind_task(before['tasks'], state)
    prior = app_observation(phone, out, 'before-apps-scroll')
    require_idle(prior)
    require_main_workers(phone, state, out, 'before-apps-scroll-workers')
    fresh_dir = out / 'fresh-reviewed-frame'
    fresh_dir.mkdir(mode=0o700)
    actual_ref = inspect(phone, state, fresh_dir)
    actual = json.loads(read_reference(actual_ref))
    actual_ob = json.loads(read_reference(actual['observation']))
    need(actual['frame']['sha256'] == args.frame_sha256, 'frame changed since review; inspect the fresh frame before scrolling')
    need(selected_apps_list(actual_ob, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'reviewed app catalogue ListView changed')
    live(phone, state, out, 'policy-apps-scroll')
    latest = app_observation(phone, out, 'immediately-before-apps-scroll')
    require_idle(latest)
    require_main_workers(phone, state, out, 'immediately-before-apps-scroll-workers')
    need(latest['control'] == prior['control'] and latest.get('runtime') == prior.get('runtime'),
         'idle controller or runtime changed before settings scroll')
    observation_dir = out / 'final-observation'
    observation_dir.mkdir(mode=0o700)
    final_deadline = min(time.monotonic()+1.5, receipt['observed_host_monotonic']+120,
                         state['host_started_monotonic']+900)
    observation = p.observe(phone, state, observation_dir, helper_api)
    need(time.monotonic() < final_deadline, 'final AX exceeded original 1.5-second input admission budget')
    need(selected_apps_list(observation, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'app catalogue ListView changed at final AX')
    def windows(value):
        return [{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')} for w in value['windows']]
    need(windows(observation) == windows(actual_ob) == windows(old_ob), 'owned app catalogue window identity changed')
    state['used_inspections'].append(receipt_ref['sha256'])
    state['latest_inspection'] = None
    state['last_input'] = {'kind': ('GENERAL_APP_CATALOGUE_SCROLL' if general else 'EXPLICIT_APP_CATALOGUE_SCROLL'), 'target': original, 'direction': args.direction,
        'x': x, 'y': y, 'end_x': end_x, 'end_y': end_y, 'duration_ms': 250,
        'inspection': receipt_ref, 'dispatch_outcome': 'UNKNOWN_UNTIL_COMMAND_COMPLETES'}
    persist(session, state)
    phone.input_token = command
    phone.input_deadline = final_deadline
    phone.command(command.copy(), 'ordinary-app-catalogue-list-scroll', timeout=1.5)
    state['last_input']['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'
    state['hepta_ui_inputs'] += 1
    persist(session, state)
    after = physical(phone, out, 'after-apps-scroll')
    bind_task(after['tasks'], state)
    app = app_observation(phone, out, 'after-apps-scroll')
    require_idle(app)
    require_main_workers(phone, state, out, 'after-apps-scroll-workers')
    return {'apps_scroll_dispatched': True, 'target': original, 'direction': args.direction,
            'duration_ms': 250, 'derived_gesture': dict(x=x, y=y, end_x=end_x, end_y=end_y),
            'app_observation': app, 'host_business_app_inputs': 0,
            'business_result_claimed': False, 'automatic_repeat': False,
            'next_step': 'capture and review the newly visible app catalogue rows before any further input'}


def selected_settings_list(observation, state, title, bounds, node_id=None):
    need(title in SETTINGS_DIALOG_TITLES, 'scroll is restricted to the two ordinary model settings dialogs')
    nodes = focused(observation, state)
    headings = [node for node in nodes if node.get('text') == title and node.get('visible') is True]
    need(len(headings) == 1, 'one exact currently visible reviewed settings dialog title required')
    match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(bounds))
    need(match is not None, 'the exact reviewed ListView bounds are required')
    left, top, right, bottom = map(int, match.groups())
    need(0 <= left < right <= 720 and 0 <= top < bottom <= 1280 and right-left > 48 and bottom-top > 176,
         'reviewed settings ListView geometry is invalid')
    lists = [node for node in nodes if node.get('class') == 'android.widget.ListView'
             and node.get('visible') is True and node.get('enabled') is True and node.get('scrollable') is True
             and node.get('bounds') == bounds and (node_id is None or node.get('id') == node_id)]
    need(len(lists) == 1, 'one exact visible enabled scrollable Hepta ListView required')
    selected = {key: lists[0].get(key) for key in
        ('window_id', 'package', 'class', 'id', 'bounds', 'visible', 'enabled', 'scrollable')}
    selected['dialog_title'] = title
    return selected


def settings_swipe_command(state, target, direction, x, y, end_x, end_y):
    need(type(state.get('display_id')) is int and state['display_id'] > 1,
         'settings scroll cannot target a physical display')
    need(type(target) is dict and target.get('package') == PKG
         and target.get('class') == 'android.widget.ListView'
         and target.get('dialog_title') in SETTINGS_DIALOG_TITLES
         and all(target.get(key) is True for key in ('visible', 'enabled', 'scrollable')),
         'scroll target is not an admitted Hepta settings ListView')
    match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(target.get('bounds')))
    need(match is not None and all(type(value) is int for value in (x, y, end_x, end_y)),
         'integer reviewed scroll coordinates required')
    left, top, right, bottom = map(int, match.groups())
    need(0 <= left < right <= 720 and 0 <= top < bottom <= 1280
         and x == end_x and left+24 <= x <= right-24
         and top+24 <= y <= bottom-24 and top+24 <= end_y <= bottom-24,
         'both vertical swipe endpoints must remain inside the reviewed ListView')
    distance = abs(end_y-y)
    need(64 <= distance <= min(480, (bottom-top-48)//2),
         'settings swipe distance exceeds its reviewed bounded budget')
    need(direction in ('forward', 'backward') and (end_y < y if direction == 'forward' else end_y > y),
         'scroll direction disagrees with the reviewed gesture')
    return ['input', '-d', str(state['display_id']), 'swipe',
            str(x), str(y), str(end_x), str(end_y), '250']


def scroll_settings(phone, state, out, session, args):
    need(not state.get('physical_change_latched'), 'previous isolation check failed')
    need(not state.get('start_attempted'), 'settings scrolling is only allowed before this goal attempts Start')
    receipt_ref = reference(args.inspection)
    need(receipt_ref == state.get('latest_inspection') and receipt_ref['sha256'] not in state['used_inspections'],
         'inspection is stale or already consumed')
    receipt = json.loads(read_reference(receipt_ref))
    need(receipt['session_id'] == state['session_id'] and receipt['task'] == state['task']
         and receipt['generation'] == state['generation'] and receipt['display_id'] == state['display_id']
         and receipt['apk_sha256'] == state['apk_sha256']
         and 0 <= time.monotonic()-receipt['observed_host_monotonic'] <= 120,
         'reviewed frame lifetime/identity differs')
    need(sha(read_reference(receipt['frame'])) == args.frame_sha256, 'reviewed PNG SHA differs')
    old_ob = json.loads(read_reference(receipt['observation']))
    original = selected_settings_list(old_ob, state, args.dialog_title, args.list_bounds, args.node_id)
    command = settings_swipe_command(state, original, args.direction, args.x, args.y, args.end_x, args.end_y)
    before = physical(phone, out, 'before-settings-scroll')
    bind_task(before['tasks'], state)
    prior = app_observation(phone, out, 'before-settings-scroll')
    require_idle(prior)
    fresh_dir = out / 'fresh-reviewed-frame'
    fresh_dir.mkdir(mode=0o700)
    actual_ref = inspect(phone, state, fresh_dir)
    actual = json.loads(read_reference(actual_ref))
    actual_ob = json.loads(read_reference(actual['observation']))
    need(actual['frame']['sha256'] == args.frame_sha256, 'frame changed since review; inspect the fresh frame before scrolling')
    need(selected_settings_list(actual_ob, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'reviewed settings ListView changed')
    live(phone, state, out, 'policy-settings-scroll')
    latest = app_observation(phone, out, 'immediately-before-settings-scroll')
    require_idle(latest)
    need(latest['control'] == prior['control'] and latest.get('runtime') == prior.get('runtime'),
         'idle controller or runtime changed before settings scroll')
    observation_dir = out / 'final-observation'
    observation_dir.mkdir(mode=0o700)
    final_deadline = min(time.monotonic()+1.5, receipt['observed_host_monotonic']+120,
                         state['host_started_monotonic']+900)
    observation = p.observe(phone, state, observation_dir, helper_api)
    need(time.monotonic() < final_deadline, 'final AX exceeded original 1.5-second input admission budget')
    need(selected_settings_list(observation, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'settings ListView changed at final AX')
    def windows(value):
        return [{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')} for w in value['windows']]
    need(windows(observation) == windows(actual_ob) == windows(old_ob), 'owned settings window identity changed')
    state['used_inspections'].append(receipt_ref['sha256'])
    state['latest_inspection'] = None
    state['last_input'] = {'kind': 'SETTINGS_LIST_SCROLL', 'target': original, 'direction': args.direction,
        'x': args.x, 'y': args.y, 'end_x': args.end_x, 'end_y': args.end_y, 'duration_ms': 250,
        'inspection': receipt_ref, 'dispatch_outcome': 'UNKNOWN_UNTIL_COMMAND_COMPLETES'}
    persist(session, state)
    phone.input_token = command
    phone.input_deadline = final_deadline
    phone.command(command.copy(), 'ordinary-settings-list-scroll', timeout=1.5)
    state['last_input']['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'
    state['hepta_ui_inputs'] += 1
    persist(session, state)
    after = physical(phone, out, 'after-settings-scroll')
    bind_task(after['tasks'], state)
    app = app_observation(phone, out, 'after-settings-scroll')
    require_idle(app)
    return {'settings_scroll_dispatched': True, 'target': original, 'direction': args.direction,
            'duration_ms': 250, 'app_observation': app, 'host_business_app_inputs': 0,
            'business_result_claimed': False, 'automatic_repeat': False,
            'next_step': 'capture and review the newly visible settings rows before any further input'}



# The complete original settings transaction remains intact. This independently
# named route is restricted to the current idle Hepta main page.
MAIN_SCROLL_PREDICATE_SHA = "33fbb0d8be844cec9625b63384e6526be33e156a6efe9f4c5a756dfe7462fd5a"
_main_scroll_module = None

def main_scroll_api():
    global _main_scroll_module
    if _main_scroll_module is None:
        raw = regular(Path(__file__).resolve().parent / 'main_scroll_predicate.py')
        need(sha(raw) == MAIN_SCROLL_PREDICATE_SHA, 'main scroll predicate source changed')
        value = types.ModuleType('hepta_main_scroll_pinned')
        exec(compile(raw, 'main_scroll_predicate.py', 'exec'), value.__dict__)
        _main_scroll_module = value
    return _main_scroll_module

def selected_main_scroll(observation, state, viewport_bounds, anchor_text, anchor_bounds, node_id=None):
    focused(observation, state)
    api = main_scroll_api()
    target = api.exact_main_scroll(observation, state, viewport_bounds, node_id)
    return api.bind_start_anchor(target, anchor_text, anchor_bounds)

def main_swipe_command(state, target, direction, x, y, end_x, end_y):
    return main_scroll_api().planned_swipe(state, target, direction, x, y, end_x, end_y)

def main_worker_census(text, state, *, require_owned_helper=True):
    """Classify real workers; only complete typed audit notifications are data."""
    lines = text.splitlines()
    need(lines and lines[0].split() == ['UID', 'PID', 'PPID', 'ARGS'], 'complete process columns required')
    rows, busy, ambient, owner = [], [], [], []
    seen = set()
    for line in lines[1:]:
        if not line.strip():
            continue
        parts = line.split(None, 3)
        need(len(parts) == 4 and parts[0].isdigit() and parts[1].isdigit()
             and parts[2].isdigit() and parts[3], 'malformed process inventory row')
        uid, pid, ppid = map(int, parts[:3])
        need(pid > 0 and pid not in seen, 'duplicate/invalid process PID')
        seen.add(pid)
        argv = parts[3].split()
        executable = argv[0].rsplit('/', 1)[-1]
        row = {'uid': uid, 'pid': pid, 'ppid': ppid, 'argv': parts[3]}
        rows.append(row)
        native = (executable.startswith('libhepta_')
                  or executable in ('llama-cli', 'llama-server', 'llama-bench', 'geniex-cli'))
        java = executable in ('app_process', 'app_process32', 'app_process64')
        hepta_class = java and any('hepta' in token.lower() or 'mobiinfer' in token.lower()
                                   for token in argv[1:] if not token.startswith('/'))
        # Content's typed command extra is audit data, never its Java main class.
        # Admit only the complete observed Magisk notify shape; do not exempt
        # shells, native programs, unknown classes, or truncated notifications.
        content_main = (java and len(argv) >= 3
                        and argv[2] == 'com.android.commands.content.Content')
        unknown_java = java and (len(argv) < 3 or not argv[1].startswith('/')
                                 or argv[2].startswith('-'))
        notify_shape = (
            r'app_process(?:32|64)? /system/bin com\.android\.commands\.content\.Content '
            r'call --uri content://com\.topjohnwu\.magisk\.provider --user 0 --method notify '
            r'--extra from\.uid:i:[1-9][0-9]* --extra to\.uid:i:0 '
            r'--extra pid:i:[1-9][0-9]* --extra policy:i:2 --extra target:i:-1 '
            r'--extra context:s: --extra gids:s: --extra command:s:[^\r\n\x00]{1,32768}'
            r' --extra legacy_cmd:b:false --extra notify:b:false --extra log:b:true')
        audit_notification = (content_main and uid == 0
            and re.fullmatch(notify_shape, parts[3]) is not None
            and not any(marker in parts[3] for marker in ('\u2026', '[truncated]', '<truncated>')))
        if audit_notification:
            ambient.append(dict(row, classification='MAGISK_NOTIFY_DATA_ONLY',
                                java_main_class='com.android.commands.content.Content'))
            continue
        if content_main:
            hepta_class = True  # Incomplete/unknown Content invocation is not an exemption.
        shell = executable in ('sh', 'bash', 'dash', 'mksh', 'su')
        shell_worker = (shell and any('hepta' in token.lower() or 'mobiinfer' in token.lower()
                                     for token in argv[1:])
            and re.search(r'(?:^|[\s/])(?:app_process(?:32|64)?|libhepta_[A-Za-z0-9_.-]+)'
                          r'(?=$|\s)', parts[3]) is not None)
        exact_owner = (uid == 0 and pid == state.get('pid') and java and len(argv) == 4
                       and argv[1:] == ['/system/bin', MAINCLASS, state.get('remote')])
        if exact_owner:
            owner.append(row)
        elif native or hepta_class or shell_worker or unknown_java:
            busy.append(row)
        elif executable.startswith('org.hepta.') or executable.startswith(PKG + ':'):
            row = dict(row)
            row['internal_inference_activity'] = 'unknown_not_claimed_idle'
            ambient.append(row)
    need(type(require_owned_helper) is bool and
         (len(owner) == 1 if require_owned_helper else len(owner) <= 1),
         'the exact owned helper is absent when required or ambiguous in the process census')
    return {'busy': busy, 'ambient_apps': ambient, 'owned_helper': owner[0] if owner else None,
            'process_count': len(rows), 'census_does_not_prove_helper_startticks_or_generation': True,
            'required_identity_gate': 'the frozen live policy must succeed in the same transaction before input'}

def require_main_workers(phone, state, out, label):
    _, raw = phone.command(['ps', '-A', '-o', 'UID,PID,PPID,ARGS'], label)
    put(out / (label + '.stdout'), raw)
    value = main_worker_census(raw.decode('utf-8', 'strict'), state)
    value['raw_sha256'] = sha(raw)
    put(out / (label + '.json'), encoded(value))
    need(not value['busy'], 'native/broker/external diagnostic worker is active')
    return value


def scroll_main(phone, state, out, session, args):
    need(not state.get('physical_change_latched'), 'previous isolation check failed')
    need(not state.get('start_attempted'), 'main diagnostics scrolling is only allowed before this goal attempts Start')
    receipt_ref = reference(args.inspection)
    need(receipt_ref == state.get('latest_inspection') and receipt_ref['sha256'] not in state['used_inspections'],
         'inspection is stale or already consumed')
    receipt = json.loads(read_reference(receipt_ref))
    need(receipt['session_id'] == state['session_id'] and receipt['task'] == state['task']
         and receipt['generation'] == state['generation'] and receipt['display_id'] == state['display_id']
         and receipt['apk_sha256'] == state['apk_sha256']
         and 0 <= time.monotonic()-receipt['observed_host_monotonic'] <= 120,
         'reviewed frame lifetime/identity differs')
    need(sha(read_reference(receipt['frame'])) == args.frame_sha256, 'reviewed PNG SHA differs')
    old_ob = json.loads(read_reference(receipt['observation']))
    original = selected_main_scroll(old_ob, state, args.viewport_bounds, args.anchor_text, args.anchor_bounds, args.node_id)
    command = main_swipe_command(state, original, args.direction, args.x, args.y, args.end_x, args.end_y)
    before = physical(phone, out, 'before-main-scroll')
    bind_task(before['tasks'], state)
    prior = app_observation(phone, out, 'before-main-scroll')
    require_idle(prior)
    require_main_workers(phone, state, out, 'before-main-scroll-workers')
    fresh_dir = out / 'fresh-reviewed-frame'
    fresh_dir.mkdir(mode=0o700)
    actual_ref = inspect(phone, state, fresh_dir)
    actual = json.loads(read_reference(actual_ref))
    actual_ob = json.loads(read_reference(actual['observation']))
    need(actual['frame']['sha256'] == args.frame_sha256, 'frame changed since review; inspect the fresh frame before scrolling')
    need(selected_main_scroll(actual_ob, state, args.viewport_bounds, args.anchor_text, args.anchor_bounds, args.node_id) == original,
         'reviewed main ScrollView changed')
    live(phone, state, out, 'policy-main-scroll')
    latest = app_observation(phone, out, 'immediately-before-main-scroll')
    require_idle(latest)
    require_main_workers(phone, state, out, 'immediately-before-main-scroll-workers')
    need(latest['control'] == prior['control'] and latest.get('runtime') == prior.get('runtime'),
         'idle controller or runtime changed before main scroll')
    observation_dir = out / 'final-observation'
    observation_dir.mkdir(mode=0o700)
    final_deadline = min(time.monotonic()+1.5, receipt['observed_host_monotonic']+120,
                         state['host_started_monotonic']+900)
    observation = p.observe(phone, state, observation_dir, helper_api)
    need(time.monotonic() < final_deadline, 'final AX exceeded original 1.5-second input admission budget')
    need(selected_main_scroll(observation, state, args.viewport_bounds, args.anchor_text, args.anchor_bounds, args.node_id) == original,
         'main ScrollView changed at final AX')
    def windows(value):
        return [{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')} for w in value['windows']]
    need(windows(observation) == windows(actual_ob) == windows(old_ob), 'owned main window identity changed')
    state['used_inspections'].append(receipt_ref['sha256'])
    state['latest_inspection'] = None
    state['last_input'] = {'kind': 'HEPTA_MAIN_DIAGNOSTIC_SCROLL', 'target': original, 'direction': args.direction,
        'x': args.x, 'y': args.y, 'end_x': args.end_x, 'end_y': args.end_y, 'duration_ms': 250,
        'inspection': receipt_ref, 'dispatch_outcome': 'UNKNOWN_UNTIL_COMMAND_COMPLETES'}
    persist(session, state)
    phone.input_token = command
    phone.input_deadline = final_deadline
    phone.command(command.copy(), 'ordinary-main-scroll', timeout=1.5)
    state['last_input']['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'
    state['hepta_ui_inputs'] += 1
    persist(session, state)
    after = physical(phone, out, 'after-main-scroll')
    bind_task(after['tasks'], state)
    app = app_observation(phone, out, 'after-main-scroll')
    require_idle(app)
    require_main_workers(phone, state, out, 'after-main-scroll-workers')
    return {'main_scroll_dispatched': True, 'target': original, 'direction': args.direction,
            'duration_ms': 250, 'app_observation': app, 'host_business_app_inputs': 0,
            'business_result_claimed': False, 'automatic_repeat': False,
            'next_step': 'capture and review the newly visible diagnostics controls before any further input'}


def require_tap_review_lifetime(state, receipt, now=None):
    now = time.monotonic() if now is None else now
    need(now >= receipt['observed_host_monotonic'], 'reviewed inspection HOST clock is in the future')
    need(now < receipt['observed_host_monotonic'] + 120,
         'reviewed inspection exceeded its original 120-second lifetime; no new input is admitted')
    need(now < state['host_started_monotonic'] + 900,
         'outer UI exceeded its original 900-second lifetime; no new input is admitted')


def require_final_tap_deadline(state, receipt, final_ax_started, now=None):
    now = time.monotonic() if now is None else now
    require_tap_review_lifetime(state, receipt, now)
    need(now < final_ax_started + 1.5,
         'final AX exceeded its original 1.5-second input admission budget')


def record_general_host_pre_dispatch_rejection(state, session, out, receipt_ref, error):
    """Append a durable known boundary; keep the consumed Start and old input record."""
    need(state.get('selection_mode') == 'general' and state.get('start_attempted') is True
         and state.get('general_start_dispatch_attempted') is None
         and state.get('general_host_pre_dispatch_rejection') is None,
         'HOST rejection may only record the original pre-dispatch boundary')
    subject = {key: state[key] for key in ('session_id', 'host_boot', 'phone_boot',
        'apk_sha256', 'instruction_sha256', 'generation', 'display_id', 'task')}
    value = {'schema': SCHEMA + '.host-pre-dispatch-rejection.v1',
        'phase': 'HOST_FINAL_READ_ADMISSION_REJECTED_BEFORE_INPUT', 'subject': subject,
        'entry': str(out), 'inspection': receipt_ref,
        'start_attempted_at_host_monotonic': state['start_attempted_at_host_monotonic'],
        'recorded_host_monotonic': time.monotonic(), 'error_type': type(error).__name__,
        'error': str(error)[:2048], 'input_command_entered': False,
        'start_permission_restored': False, 'App_pre_run_rejection_claimed': False}
    put(out / 'HOST-PRE-DISPATCH-REJECTION.json', encoded(value))
    state['general_host_pre_dispatch_rejection'] = reference(out / 'HOST-PRE-DISPATCH-REJECTION.json')
    persist(session, state)


def general_host_pre_dispatch_release_admission(observation, state):
    ref = state.get('general_host_pre_dispatch_rejection')
    if ref is None:
        return False
    value = json.loads(read_reference(ref))
    need(type(value) is dict and value.get('schema') == SCHEMA + '.host-pre-dispatch-rejection.v1'
         and value.get('phase') == 'HOST_FINAL_READ_ADMISSION_REJECTED_BEFORE_INPUT'
         and value.get('input_command_entered') is False and value.get('start_permission_restored') is False
         and value.get('App_pre_run_rejection_claimed') is False,
         'durable original HOST pre-dispatch rejection required')
    subject = {key: state[key] for key in ('session_id', 'host_boot', 'phone_boot',
        'apk_sha256', 'instruction_sha256', 'generation', 'display_id', 'task')}
    need(value.get('subject') == subject and state.get('selection_mode') == 'general'
         and state.get('start_attempted') is True and state.get('general_start_dispatch_attempted') is None
         and state.get('general_start_host_quiet') is None
         and state.get('general_task_id') is None and state.get('business_task_id') is None
         and state.get('general_start_observed') in (None, False)
         and state.get('business_start_observed') is False,
         'possibly dispatched or observed Start cannot use HOST pre-dispatch release')
    last = state.get('last_input', {})
    need(value.get('inspection') == last.get('inspection')
         and last.get('dispatch_outcome') == 'UNKNOWN_UNTIL_COMMAND_COMPLETES'
         and last.get('target', {}).get('text') == '开始任务'
         and value['inspection']['sha256'] in state['used_inspections']
         and value.get('start_attempted_at_host_monotonic') == state.get('start_attempted_at_host_monotonic'),
         'consumed original Start ledger differs')
    path = Path(ref['path'])
    baseline = state.get('start_refusal_expectation', {})
    need(path.name == 'HOST-PRE-DISPATCH-REJECTION.json' and str(path.parent) == value.get('entry')
         and path.parent == Path(baseline.get('path', '')).parent,
         'rejection belongs to another original Start entry')
    require_idle(observation)
    general = observation.get('general')
    need(type(general) is dict and general.get('task_id') is None
         and general.get('active_present') is False and general.get('active_absence_bracketed') is True
         and general.get('files') == {} and general.get('recovery_ids') == [],
         'fresh complete General absence required for HOST-rejected Start release')
    return True


def general_release_start_admission(observation, state):
    # The known HOST branch carries no new input, task or App cleanup authority.
    # Unknown/dispatched starts retain the existing strict business/App rejection gates.
    if general_host_pre_dispatch_release_admission(observation, state):
        return {'domain': 'hepta.general-app-controller-state.v1', 'task_id': None,
            'phase': 'HOST_START_REJECTED_BEFORE_INPUT', 'start_observed': False,
            'business_started': False, 'business_result_claimed': False,
            'host_pre_dispatch_rejection': state['general_host_pre_dispatch_rejection'],
            'start_permission_restored': False, 'App_pre_run_rejection_claimed': False}
    business = reconcile_business(observation, state, validate_runtime=False)
    if not (business.get('start_observed') is True and business.get('cleanup_known') is True):
        start_refusal_api().release_admission(observation, state, time.monotonic())
    return business


def tap(phone, state, out, session, args):
    need(not state.get('physical_change_latched'), 'previous isolation check failed')
    receipt_ref = reference(args.inspection)
    need(receipt_ref == state.get('latest_inspection') and receipt_ref['sha256'] not in state['used_inspections'],
         'inspection is stale or already consumed')
    receipt = json.loads(read_reference(receipt_ref))
    need(receipt['session_id'] == state['session_id'] and receipt['task'] == state['task']
         and receipt['generation'] == state['generation'] and receipt['display_id'] == state['display_id']
         and receipt['apk_sha256'] == state['apk_sha256'], 'reviewed frame identity differs')
    require_tap_review_lifetime(state, receipt)
    need(sha(read_reference(receipt['frame'])) == args.frame_sha256, 'reviewed PNG SHA differs')
    need(type(args.x) is int and type(args.y) is int and 0 < args.x < 720 and 0 < args.y < 1280, 'owned display coordinates required')
    old_ob = json.loads(read_reference(receipt['observation']))
    original = selected_button(old_ob, state, args.text, args.x, args.y, args.node_id)
    is_start, is_stop = original.get('text') == '开始任务', original.get('text') == '停止'
    is_recovery = original.get('text') in RECOVERY_LABELS
    is_contacts_start = original.get('text') == contacts_model_read_api().START_TEXT
    is_contacts_recovery = original.get('text') == contacts_model_read_api().RECOVER_TEXT
    is_contacts_stop = is_stop and bool(state.get('contacts_model_read_attempt'))
    need(not state.get('contacts_model_read_attempt') or is_contacts_stop or is_contacts_recovery,
         'Contacts model request is single-use; only its original Stop/recovery/capture/release remains')
    need(not (is_contacts_start or is_contacts_recovery) or not args.owner_task_ui, 'Contacts controls do not grant business input')
    need(not is_contacts_recovery or state.get('contacts_model_read_attempt'), 'Contacts recovery requires this original owner attempt')
    is_explicit_readonly = original.get('text') == '查看所选应用后台首页'
    is_xiaomi_readonly = original.get('text') == '只读查看小米商城后台首页'
    need(not state.get('xiaomi_home_readonly_attempt') or is_stop or original.get('text') in {'清理上一次后台空间','确认中断并开始新会话','确认并核验','暂不确认'},
         'Xiaomi diagnostic is single-use; only original Stop/recovery/capture/release remains')
    need(not is_xiaomi_readonly or not args.owner_task_ui, 'Xiaomi diagnostic begins from original idle UI')
    need(not state.get('explicit_readonly_attempt'),
         'this original readonly request is single-use; only capture/reconcile/release it')
    need(not is_explicit_readonly or not args.owner_task_ui,
         'readonly homepage is an idle ordinary UI control, not an existing business input')
    need(args.start_task == is_start and args.stop_task == is_stop, 'Start/Stop flags must explicitly match the reviewed control')
    before = physical(phone, out, 'before-tap')
    bind_task(before['tasks'], state)
    prior = app_observation(phone, out, 'before-tap')
    reconcile_business(prior, state, validate_runtime=not (is_stop or state.get('selection_mode') == 'general' and is_recovery))
    settings = None
    contacts_prepared = contacts_control = None
    if is_contacts_start:
        require_idle(prior)
        contacts_prepared = contacts_model_read_api().prepare(phone, state, out, 'prepared', explicit_readonly_context())
    elif is_contacts_stop or is_contacts_recovery:
        control_dir = out / 'contacts-control-reviewed'
        control_dir.mkdir(mode=0o700)
        contacts_control = contacts_model_read_api().control_subject(phone, state, prior, control_dir,
            'stop' if is_contacts_stop else 'recover', explicit_readonly_context())
    elif is_start:
        require_idle(prior)
        need(not state.get('start_attempted'), 'Start was already attempted for this goal; only observe/reconcile it')
        require_start_ui(old_ob, state)
        settings = read_start_settings(phone, state, out, 'reviewed')
        require_business_admission(state, settings, args.business_seconds)
    elif is_stop:
        if state.get('selection_mode') == 'general':
            general_stop_subject(prior, state)
        else:
            current = require_same_task(prior.get('control'), state, local_required=False)
            need(current.get('running') is True or current.get('pending') is True, 'the owned ordinary task is not active')
    elif is_recovery:
        if state.get('selection_mode') == 'general':
            general_recovery_subject(prior, state)
        else:
            current = prior.get('control', {})
            need(current.get('running') is False and current.get('pending') is False, 'recovery controls require an inactive task')
            if state.get('business_task_id') and current.get('task_id') == state['business_task_id']:
                require_same_task(current, state)
            else:
                require_idle(prior)
    elif args.owner_task_ui:
        if state.get('selection_mode') == 'general':
            general_require_same(general_reconcile(prior, state), state)
        else:
            require_same_task(prior.get('control'), state)
    else:
        require_idle(prior)
    explicit_prepared = (explicit_readonly_api().prepare(
        phone, state, out, 'prepared', explicit_readonly_context()) if is_explicit_readonly else None)
    xiaomi_prepared=(xiaomi_readonly_api().prepare(phone,state,out,'xiaomi-prepared',xiaomi_readonly_context(),prior,receipt)
                     if is_xiaomi_readonly else None)
    fresh_dir = out / 'fresh-reviewed-frame'
    fresh_dir.mkdir(mode=0o700)
    actual_ref = inspect(phone, state, fresh_dir)
    actual = json.loads(read_reference(actual_ref))
    actual_ob = json.loads(read_reference(actual['observation']))
    need(selected_button(actual_ob, state, args.text, args.x, args.y, args.node_id) == original, 'reviewed target changed')
    if actual['frame']['sha256'] != args.frame_sha256:
        need(is_stop, 'frame changed since review; inspect the fresh frame before input')
        put(out / 'STOP-TARGET-PIXEL-COMPARISON.json', encoded(unchanged_stop_pixels(receipt, actual, original)))
    live(phone, state, out, 'policy-input')
    latest = app_observation(phone, out, 'immediately-before-tap')
    if is_contacts_start:
        require_idle(latest)
        need(latest.get('control') == prior.get('control'), 'idle controller changed before Contacts Start')
        contacts_prepared = contacts_model_read_api().recheck(phone, state, out, contacts_prepared, explicit_readonly_context())
    elif is_contacts_stop or is_contacts_recovery:
        control_dir = out / 'contacts-control-final'
        control_dir.mkdir(mode=0o700)
        checked = contacts_model_read_api().control_subject(phone, state, latest, control_dir,
            'stop' if is_contacts_stop else 'recover', explicit_readonly_context())
        need(all(checked[k] == contacts_control[k] for k in ('action','journal_sha256','task_id','generation','scope_sha256','expires_elapsed_ms','baseline_recoveries')),
             'original Contacts control subject changed before input')
        contacts_control = checked
    elif is_start:
        require_idle(latest)
        need(latest['control'] == prior['control'], 'idle controller changed before Start')
        last_settings = read_start_settings(phone, state, out, 'final')
        need({key: row['sha256'] for key, row in settings['files'].items()} ==
             {key: row['sha256'] for key, row in last_settings['files'].items()}, 'saved target or current runtime changed before Start')
        settings = last_settings
        require_business_admission(state, settings, args.business_seconds)
        if state.get('selection_mode') == 'general':
            state['start_refusal_expectation'] = start_refusal_api().capture_before_start(
                phone, state, out, settings, start_refusal_context())
    elif is_stop:
        if state.get('selection_mode') == 'general':
            general_stop_subject(latest, state)
        else:
            current = require_same_task(latest.get('control'), state, local_required=False)
            need(current.get('running') is True or current.get('pending') is True, 'task finished before Stop')
    elif is_recovery:
        if state.get('selection_mode') == 'general':
            general_recovery_subject(latest, state)
        else:
            need(latest.get('control') == prior.get('control') and latest.get('markers') == prior.get('markers'),
                 'recovery subject changed before input')
    elif args.owner_task_ui:
        if state.get('selection_mode') == 'general':
            general_require_same(general_reconcile(latest, state), state)
        else:
            require_same_task(latest.get('control'), state)
    else:
        require_idle(latest)
    if is_explicit_readonly:
        explicit_prepared = explicit_readonly_api().recheck(
            phone, state, out, explicit_prepared, explicit_readonly_context())
    if is_xiaomi_readonly:
        xiaomi_prepared=xiaomi_readonly_api().recheck(phone,state,out,xiaomi_prepared,xiaomi_readonly_context(),latest)
    # Recheck the unchanged review/outer deadlines before consuming Start.
    require_tap_review_lifetime(state, receipt)
    # Reserve and persist this one-use intent before the final AX budget.
    # A failed final check still consumes it; no failed/unknown input is retried.
    state['used_inspections'].append(receipt_ref['sha256'])
    state['latest_inspection'] = None
    state['last_input'] = {'target': original, 'x': args.x, 'y': args.y, 'inspection': receipt_ref,
                           'dispatch_outcome': 'UNKNOWN_UNTIL_COMMAND_COMPLETES'}
    if is_start:
        state['start_attempted'] = True
        state['pre_start_task_id'] = prior['control'].get('task_id')
        state['start_settings'] = settings
        state['start_attempted_at_host_monotonic'] = time.monotonic()
    if is_contacts_start:
        contacts_model_read_api().arm(state, contacts_prepared, receipt_ref['sha256'], args.frame_sha256)
    if is_contacts_stop or is_contacts_recovery:
        contacts_model_read_api().arm_control(state, contacts_control, receipt_ref['sha256'])
    if is_explicit_readonly:
        explicit_readonly_api().arm(state, explicit_prepared, receipt_ref)
    if is_xiaomi_readonly:
        xiaomi_readonly_api().arm(state,xiaomi_prepared,receipt_ref)
    persist(session, state)
    try:
        observation_dir = out / 'final-observation'
        observation_dir.mkdir(mode=0o700)
        final_ax_started = time.monotonic()
        final_deadline = min(final_ax_started + 1.5, receipt['observed_host_monotonic'] + 120,
                             state['host_started_monotonic'] + 900)
        observation = p.observe_final(phone, state, observation_dir, helper_api,
                                      SERIAL, final_ax_started, final_deadline)
        require_final_tap_deadline(state, receipt, final_ax_started)
        need(selected_button(observation, state, args.text, args.x, args.y, args.node_id) == original, 'target changed at final AX')
        if is_start:
            require_start_ui(observation, state)
            require_business_admission(state, settings, args.business_seconds)
        def windows(value):
            return [{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')} for w in value['windows']]
        need(windows(observation) == windows(actual_ob) == windows(old_ob), 'owned window identity changed')
    except BaseException as error:
        if is_start and state.get('selection_mode') == 'general':
            record_general_host_pre_dispatch_rejection(state, session, out, receipt_ref, error)
        raise
    phone.input_token = ['input', '-d', str(state['display_id']), 'tap', str(args.x), str(args.y)]
    phone.input_deadline = final_deadline
    general_start = is_start and state.get('selection_mode') == 'general'
    general_recovery = is_recovery and state.get('selection_mode') == 'general'
    if general_start:
        state['general_start_dispatch_attempted'] = True
        persist(session, state)
    if general_recovery:
        arm_general_recovery_quiet(state, session, receipt_ref, original)
    if is_contacts_start:
        contacts_model_read_api().mark_dispatch(state)
        persist(session, state)
    if is_contacts_stop or is_contacts_recovery:
        contacts_model_read_api().mark_control_dispatch(state, 'stop' if is_contacts_stop else 'recover')
        persist(session, state)
    if is_explicit_readonly:
        explicit_readonly_api().mark_dispatch(state)
        persist(session, state)
    if is_xiaomi_readonly:
        xiaomi_readonly_api().mark_dispatch(state)
        persist(session,state)
    phone.general_start_original_dispatch = general_start
    phone.general_recovery_original_dispatch = general_recovery
    try:
        phone.command(phone.input_token.copy(), 'ordinary-start' if is_start else 'ordinary-stop' if is_stop else 'ordinary-owner-ui', timeout=1.5)
    except BaseException:
        phone.general_start_original_dispatch = False
        if general_start:
            begin_general_start_quiet(state, session, 'UNKNOWN_DISPATCH_OUTCOME')
            wait_general_start_quiet(state, session)
        raise
    else:
        phone.general_start_original_dispatch = False
        state['last_input']['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'
        state['hepta_ui_inputs'] += 1
        if is_contacts_start:
            contacts_model_read_api().acknowledge_dispatch(state)
        if is_contacts_stop or is_contacts_recovery:
            contacts_model_read_api().acknowledge_control(state, 'stop' if is_contacts_stop else 'recover')
        if is_xiaomi_readonly:
            xiaomi_readonly_api().mark_ack(state)
        if is_explicit_readonly:
            explicit_readonly_api().mark_ack(state)
        if general_start:
            begin_general_start_quiet(state, session, 'INPUT_COMMAND_RETURNED_ZERO')
            wait_general_start_quiet(state, session)
        else:
            persist(session, state)
    finally:
        phone.general_start_original_dispatch = False
        phone.general_recovery_original_dispatch = False
        if general_recovery:
            wait_general_recovery_quiet(state, session,
                'INPUT_COMMAND_RETURNED_ZERO' if state['last_input']['dispatch_outcome'] == 'INPUT_COMMAND_RETURNED_ZERO'
                else 'UNKNOWN_DISPATCH_OUTCOME')
    after = physical(phone, out, 'after-tap')
    bind_task(after['tasks'], state)
    app = app_observation(phone, out, 'after-tap')
    business = reconcile_business(app, state, validate_runtime=not (is_stop or state.get('selection_mode') == 'general' and is_recovery))
    return {'tap_dispatched': True, 'target': original, 'business': business, 'app_observation': app,
            'host_business_app_inputs': 0, 'business_result_claimed': False,
            'next_step': 'capture/observe this original Start until its own App task and local runtime are known; never repeat Start'}


def verify_never_launched_identity_origin(state, original, session):
    """An identity first read during failed live() remains historical evidence only."""
    key = 'never_launched_identity_origin'
    if 'helper_process_identity' in original:
        need(type(original['helper_process_identity']) is dict
             and original['helper_process_identity'].get('pid') == state['pid']
             and state.get('helper_process_identity') == original['helper_process_identity']
             and key not in state, 'original helper process identity changed')
        return
    if 'helper_process_identity' not in state:
        need(key not in state, 'identity provenance exists without its process record')
        return
    identity = state['helper_process_identity']
    need(type(identity) is dict and set(identity) == {'pid', 'starttime_ticks', 'uid', 'argv_sha256'}
         and type(identity.get('pid')) is int and identity['pid'] == state['pid']
         and type(identity.get('starttime_ticks')) is int and identity['starttime_ticks'] >= 0
         and type(identity.get('uid')) is int and identity['uid'] == 0
         and re.fullmatch('[0-9a-f]{64}', str(identity.get('argv_sha256'))),
         'introduced helper identity is malformed')
    proof = state.get(key)
    need(type(proof) is dict and set(proof) == {'schema', 'process'}
         and proof['schema'] == SCHEMA + '.never-launched-live-identity'
         and type(proof['process']) is dict,
         'introduced helper identity requires its original release evidence')
    process_path = Path(proof['process']['path'])
    entry = process_path.parent
    need(process_path.name == 'policy-empty-release-process.json' and entry.parent == session
         and re.fullmatch(r'entry-[0-9]+-release', entry.name),
         'identity provenance is outside its original release entry')
    need(json.loads(read_reference(proof['process'])) == identity,
         'original release process evidence differs')
    result = json.loads(regular(entry / 'RESULT.json'))
    need(result.get('schema') == SCHEMA + '.result' and result.get('command') == 'release'
         and result.get('passed') is False and result.get('operation_lock_acquired') is True
         and result.get('evidence_dir') == str(entry)
         and all(type(result.get(k)) is int and result[k] == 0 for k in
                 ('main_screen_inputs', 'cover_screen_inputs', 'business_app_inputs',
                  'host_external_model_requests', 'direct_private_mutations'))
         and type(result.get('state')) is dict
         and result['state'].get('path') == str(entry / 'STATE-AFTER.json'),
         'introduced identity lacks its original failed-release result')
    installed = result.get('installed_current', {})
    need(installed.get('serial') == SERIAL and installed.get('uid') == 10481
         and all(installed.get(k) == state[k] for k in
                 ('phone_boot', 'apk_sha256', 'version_code', 'version_name')),
         'introduced identity release product binding differs')
    before = json.loads(regular(entry / 'STATE-BEFORE.json'))
    after = json.loads(read_reference(result['state']))
    need('helper_process_identity' not in before and key not in before
         and {k: v for k, v in before.items() if k != 'ordinary_activation_live_verified'}
             == {k: v for k, v in original.items() if k != 'ordinary_activation_live_verified'},
         'introduced identity was not first read in this original scope')
    def stable(value):
        return {k: v for k, v in value.items() if k != 'ordinary_activation_live_verified'}
    need(stable(after) == stable(state) and after.get(key) == proof,
         'introduced identity is not the actual persisted failed-release state')


def never_launched_origin(state, session):
    """Bind this narrow cleanup branch to the original failed create, not a new capability."""
    def unlaunched(value):
        need(value.get('status') == 'CREATING_FRESH_ORDINARY_UI'
             and value.get('helper_launch_attempted') is True
             and 'ui_launch_attempted' not in value and 'task' not in value
             and 'outer_task_observation' not in value
             and type(value.get('hepta_ui_inputs')) is int and value['hepta_ui_inputs'] == 0
             and value.get('used_inspections') == [] and value.get('latest_inspection') is None
             and value.get('start_attempted') is False and value.get('business_start_observed') is False
             and value.get('business_task_id') is None and value.get('released') is False
             and value.get('physical_change_latched') is False,
             'empty release requires an original never-launched controller scope')
    unlaunched(state)
    binding = state.get('ordinary_activation')
    need(type(binding) is dict and type(binding.get('created')) is dict,
         'empty release requires the original bound created receipt')
    created_path = Path(binding['created']['path'])
    entry = created_path.parent
    need(created_path.name == 'created.json' and entry.parent == session
         and re.fullmatch(r'entry-[0-9]+-create', entry.name),
         'empty release original create must belong to this exact session')
    created = json.loads(read_reference(binding['created']))
    failed_path = entry / 'RESULT.json'
    failed = json.loads(regular(failed_path))
    need(failed.get('schema') == SCHEMA + '.result' and failed.get('command') == 'create'
         and failed.get('passed') is False and failed.get('operation_lock_acquired') is True
         and failed.get('evidence_dir') == str(entry)
         and all(type(failed.get(k)) is int and failed[k] == 0 for k in
                 ('main_screen_inputs', 'cover_screen_inputs', 'business_app_inputs',
                  'host_external_model_requests', 'direct_private_mutations'))
         and type(failed.get('state')) is dict
         and failed['state'].get('path') == str(entry / 'STATE-AFTER.json'),
         'empty release original failed-create result differs')
    original = json.loads(read_reference(failed['state']))
    unlaunched(original)
    need(all(state.get(k) == v for k, v in original.items() if k != 'ordinary_activation_live_verified'),
         'empty release original session, lease or helper identity changed')
    installed = failed.get('installed_current', {})
    need(installed.get('serial') == SERIAL and installed.get('uid') == 10481
         and all(installed.get(k) == state[k] for k in
                 ('phone_boot', 'apk_sha256', 'version_code', 'version_name'))
         and created.get('status') == 'created' and created.get('uid') == 0
         and all(created.get(k) == state[k] for k in ('generation', 'display_id', 'pid'))
         and created.get('display_readback') == state.get('bound_display_readback')
         and created.get('screen_power_lease') == state.get('bound_screen_power_lease'),
         'empty release original product, process or display binding differs')
    verify_never_launched_identity_origin(state, original, session)
    return {'schema': SCHEMA + '.never-launched-origin', 'create_result': reference(failed_path),
            'create_state': failed['state'], 'created': binding['created'],
            'historical_origin_only': True, 'grants_current_cleanup_authority': False}


def require_empty_owned_scope(snapshot, state):
    need(not controller_rows(snapshot), 'controller task exists in never-launched cleanup')
    for section in ('live_tasks', 'internal', 'visible', 'hidden'):
        need(not any(row.get('display_id') == state['display_id']
                     or row.get('last_display_id') == state['display_id']
                     for row in snapshot[section].values()),
             'never-launched owned display has a task or retained history')


def release_never_launched(phone, state, out, session):
    origin = never_launched_origin(state, session)
    activation_api().bound(state, helper_api)
    put(out / 'never-launched-origin.json', encoded(origin))
    require_idle(app_observation(phone, out, 'empty-owned-release-guard'))
    before = physical(phone, out, 'before-empty-release')
    require_empty_owned_scope(before['tasks'], state)
    terminal = p.read(phone, state['remote'] + '/terminal.json', 'empty-release-terminal-before')
    dispatched = False
    if terminal is None:
        need(state['display_id'] in before['power']['displays'],
             'empty helper terminal missing and display already absent; retain unknown state')
        need(not state.get('release_requested'), 'previous stop dispatch uncertain; no automatic repeat')
        had_identity = 'helper_process_identity' in state
        try:
            live(phone, state, out, 'policy-empty-release')
        finally:
            # helper_identity writes this file before the later freshness check.
            # Preserve that read's provenance even if live() refuses; it grants no stop.
            if not had_identity and 'helper_process_identity' in state:
                process_path = out / 'policy-empty-release-process.json'
                need(json.loads(regular(process_path)) == state['helper_process_identity'],
                     'first live identity lacks its original process evidence')
                state['never_launched_identity_origin'] = {
                    'schema': SCHEMA + '.never-launched-live-identity', 'process': reference(process_path)}
        need(type(state.get('helper_process_identity')) is dict
             and state['helper_process_identity'].get('pid') == state['pid'],
             'successful live policy did not establish the owned helper identity')
        state['release_requested'] = True
        persist(session, state)
        dispatched = True
        phone.command(['touch', state['remote'] + '/stop'], 'stop-only-never-launched-helper')
    until = time.monotonic() + 8
    while terminal is None and time.monotonic() < until:
        terminal = p.read(phone, state['remote'] + '/terminal.json', 'empty-release-terminal-after')
        if terminal is None:
            time.sleep(.2)
    need(terminal is not None, 'no terminal receipt; empty release is unverified')
    value = json.loads(terminal)
    need(value.get('generation') == state['generation'] and value.get('display_id') == state['display_id']
         and value.get('status') == 'release_requested' and value.get('release_verified') is False
         and value.get('requires_independent_owned_display_and_task_absence') is True,
         'empty terminal identity/protocol differs')
    put(out / 'terminal.json', terminal)
    samples, consecutive_absence, wave = [], 0, 0
    try:
        while consecutive_absence < 2:
            need(time.monotonic() < until, 'empty helper quiescence exceeded original release deadline')
            wave += 1
            label = 'after-empty-release-' + str(wave)
            after = physical(phone, out, label)
            need(time.monotonic() < until, 'empty absence census exceeded original release deadline')
            require_empty_owned_scope(after['tasks'], state)
            dm_absent = state['display_id'] not in after['power']['displays']
            wm_absent = state['display_id'] not in p.parse_windows(regular(out / (label + '-windows.txt')))
            _, processes = phone.command(['ps', '-A', '-o', 'PID,ARGS'], 'empty-release-processes-' + str(wave),
                timeout=min(20, until-time.monotonic()))
            need(time.monotonic() < until, 'empty process census exceeded original release deadline')
            lines = processes.decode('utf-8').splitlines()
            need(lines and lines[0].split() == ['PID','ARGS']
                and all(re.fullmatch(r'\s*[0-9]+\s+\S.*', row) for row in lines[1:]),
                'complete empty-owned process census required')
            pids = [int(row.split(None,1)[0]) for row in lines[1:]]
            need(len(pids) == len(set(pids)), 'duplicate process identities in empty-owned census')
            process_absent = state['pid'] not in pids and state['remote'].encode() not in processes
            absent = dm_absent and wm_absent and process_absent
            if absent:
                owned.require_helper_absent(processes, state)
            consecutive_absence = consecutive_absence+1 if absent else 0
            samples.append(dict(wave=wave, observed_host_monotonic=time.monotonic(),
                display_manager_absent=dm_absent, window_manager_absent=wm_absent,
                task_and_recents_absent=True, helper_process_absent=process_absent,
                consecutive_absence=consecutive_absence))
            if consecutive_absence < 2:
                remaining = until-time.monotonic()
                need(remaining > 0, 'empty helper quiescence exceeded original release deadline')
                time.sleep(min(.2, remaining))
    finally:
        put(out / 'EMPTY-RELEASE-QUIESCENCE.json', encoded(dict(
            schema='hepta.ordinary-empty-release-quiescence.v1',generation=state['generation'],
            display_id=state['display_id'],deadline_host_monotonic=until,
            deadline_extended=False,request_repeated=False,samples=samples,
            current_absence_verified=consecutive_absence == 2)))
    state['released'] = True
    state['status'] = 'OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED'
    return {'owned_release_verified': True, 'app_cleanup_claimed': False, 'other_tasks_modified': False,
            'never_launched': True, 'terminal_is_absence_proof': False,
            'stop_requests_dispatched': 1 if dispatched else 0, 'independent_absence_samples': 2}


def _release_census_commands():
    # Same eight ordered dumpsys reads as physical(), then the original ps.
    # The repeated window and power reads are intentionally retained.
    return (
        ('windows-before', ('dumpsys', 'window', 'displays')),
        ('window-details', ('dumpsys', 'window', 'windows')),
        ('windows', ('dumpsys', 'window', 'displays')),
        ('activities', ('dumpsys', 'activity', 'activities')),
        ('displays', ('dumpsys', 'display')),
        ('recents', ('dumpsys', 'activity', 'recents')),
        ('power-inventory', ('dumpsys', 'power')),
        ('power', ('dumpsys', 'power')),
        ('processes', ('ps', '-A', '-o', 'PID,ARGS')),
    )

def _release_census_script(nonce, phone_boot):
    need(type(nonce) is str and re.fullmatch('[0-9a-f]{32}', nonce),
         'release census framing nonce differs')
    need(type(phone_boot) is str and re.fullmatch('[0-9a-f-]{36}', phone_boot),
         'release census requires the already-bound phone boot')
    identity = ('[ "$(getprop ro.serialno)" = ' + shlex.quote(SERIAL) + ' ] || exit 97; '
                '[ "$(cat /proc/sys/kernel/random/boot_id)" = '
                + shlex.quote(phone_boot) + ' ] || exit 98')
    # ps reads the original shell argv; assemble the marker only at runtime.
    lines = ['hepta_release_prefix=HEPTA_RELEASE_CENSUS_',
             'hepta_release_nonce=' + shlex.quote(nonce),
             'hepta_release_marker="$hepta_release_prefix$hepta_release_nonce"']
    for index, (_, argv) in enumerate(_release_census_commands()):
        lines += [identity,
                  "printf '%s\\n' " + ('"$hepta_release_marker:' + str(index) + ':begin"'),
                  shlex.join(argv), 'hepta_release_read_rc=$?',
                  "printf '\\n%s%s\\n' " + ('"$hepta_release_marker:' + str(index) + ':end:"')
                  + ' "$hepta_release_read_rc"',
                  '[ "$hepta_release_read_rc" = 0 ] || exit 90']
    lines += [identity, "printf '%s\\n' " + '"$hepta_release_marker:complete"']
    return '\n'.join(lines)

def _decode_release_census_batch(raw, nonce):
    need(type(raw) is bytes and len(raw) <= 20 * 1024 * 1024,
         'release census batch bytes incomplete or oversized')
    need(type(nonce) is str and re.fullmatch('[0-9a-f]{32}', nonce),
         'release census decoding nonce differs')
    marker = ('HEPTA_RELEASE_CENSUS_' + nonce).encode('ascii')
    cursor, outputs = 0, []
    for index in range(len(_release_census_commands())):
        begin = marker + b':' + str(index).encode('ascii') + b':begin\n'
        end = b'\n' + marker + b':' + str(index).encode('ascii') + b':end:0\n'
        need(raw[cursor:cursor + len(begin)] == begin,
             'release census missing or reordered complete read header')
        cursor += len(begin)
        finish = raw.find(end, cursor)
        need(finish >= cursor, 'release census missing successful complete read trailer')
        output = raw[cursor:finish]
        need(marker not in output, 'release census framing collision')
        outputs.append(output)
        cursor = finish + len(end)
    need(raw[cursor:] == marker + b':complete\n',
         'release census final marker missing, duplicated or followed by extra bytes')
    return outputs

def release_absence_census(phone, out, label, deadline):
    # Keep physical(), all its raw parsers and isolation checks, and the same
    # two-sample release state machine. Only these nine reads share a transport.
    need(type(deadline) in (int, float) and math.isfinite(deadline)
         and time.monotonic() < deadline, 'original release census deadline expired')
    nonce = uuid.uuid4().hex
    script = _release_census_script(nonce, phone.state.get('phone_boot'))
    original_command = phone.command
    began = time.monotonic()
    outputs = None
    try:
        phone.scripts.add(script)
        try:
            _, raw = original_command(['sh', '-c', script], label + '-batch',
                timeout=min(20.0, deadline - time.monotonic()))
        finally:
            phone.scripts.discard(script)
        need(time.monotonic() < deadline, 'owned absence batch exceeded original release deadline')
        outputs = _decode_release_census_batch(raw, nonce)
        sequence = _release_census_commands()
        next_read = 0

        def consume_current_read(argv, read_label, **kwargs):
            nonlocal next_read
            # physical() may request one diagnostic recheck after incoherence.
            # A one-shot batch cannot supply another read; that recheck remains
            # inconclusive and physical() refuses the original action.
            if next_read >= 8 or tuple(argv) != sequence[next_read][1]:
                raise p.ObservationIncoherent('current release batch cannot authorize another census read')
            need(time.monotonic() < deadline, 'owned absence parse exceeded original release deadline')
            phone.lock_check()
            result = outputs[next_read]
            next_read += 1
            phone.lock_check()
            return 0, result

        phone.command = consume_current_read
        try:
            after = physical(phone, out, label)
            need(next_read == 8, 'release physical parser did not consume the complete ordered census')
        finally:
            phone.command = original_command
        need(time.monotonic() < deadline, 'owned absence parse exceeded original release deadline')
        put(out / (label + '-processes.txt'), outputs[8])
        return after, outputs[8]
    except p.ObservationIncoherent:
        raise
    except BaseException as error:
        _physical_hard_refusal(phone.state, error)
        raise
    finally:
        phone.command = original_command
        phone.scripts.discard(script)
        put(out / (label + '-batch.json'), encoded(dict(
            schema='hepta.ordinary-owned-release-batch.v1',
            started_host_monotonic=began, finished_host_monotonic=time.monotonic(),
            deadline_host_monotonic=deadline, deadline_extended=False,
            fresh_batch_attempted=True, command_count=9, input_commands=0,
            output_bytes=None if outputs is None else [len(x) for x in outputs],
            output_sha256=None if outputs is None else [hashlib.sha256(x).hexdigest() for x in outputs])))


def release(phone, state, out, session):
    if state.get('ui_launch_attempted') is not True:
        return release_never_launched(phone, state, out, session)
    current = app_observation(phone, out, 'owned-release-guard')
    if state.get('explicit_readonly_attempt'):
        explicit_readonly_api().require_release(current, state)
    if state.get('xiaomi_home_readonly_attempt'):
        xiaomi_readonly_api().require_release(current,state)
    contacts_model_read_api().require_release(state, current)
    require_idle(current)
    if state.get('start_attempted'):
        if state.get('selection_mode') == 'general':
            general_release_start_admission(current, state)
        else:
            need(state.get('business_start_observed') is True, 'unconfirmed Start cannot be abandoned by ordinary release')
    need(not state.get('released'), 'this helper was already released')
    before = physical(phone, out, 'before-release')
    live_present = state['display_id'] in before['power']['displays']
    terminal = p.read(phone, state['remote'] + '/terminal.json', 'release-terminal-before')
    if terminal is None:
        need(live_present, 'helper terminal missing and display already absent; retain unknown state')
        bind_task(before['tasks'], state)
        live(phone, state, out, 'policy-release')
        need(not state.get('release_requested'), 'previous stop dispatch uncertain; no automatic repeat')
        state['release_requested'] = True
        persist(session, state)
        phone.command(['touch', state['remote'] + '/stop'], 'stop-only-owned-helper')
    until = time.monotonic() + 8
    while terminal is None and time.monotonic() < until:
        terminal = p.read(phone, state['remote'] + '/terminal.json', 'release-terminal-after')
        if terminal is None:
            time.sleep(.2)
    need(terminal is not None, 'no terminal receipt; release is unverified')
    value = json.loads(terminal)
    need(value.get('generation') == state['generation'] and value.get('display_id') == state['display_id']
         and value.get('status') == 'release_requested' and value.get('release_verified') is False
         and value.get('requires_independent_owned_display_and_task_absence') is True, 'terminal identity/protocol differs')
    put(out / 'terminal.json', terminal)
    # terminal.json is written before the helper exits. Wait only for the
    # original owned resources to disappear, within the same eight-second
    # release deadline. Every successful sample is fresh; unknown reads and
    # physical isolation errors still propagate. No stop request is repeated.
    samples, consecutive_absence, wave = [], 0, 0
    try:
        while consecutive_absence < 2:
            need(time.monotonic() < until, 'owned helper quiescence exceeded original release deadline')
            wave += 1
            after, processes = release_absence_census(phone, out, 'after-release-' + str(wave), until)
            need(time.monotonic() < until, 'owned absence census exceeded original release deadline')
            display_absent = state['display_id'] not in after['power']['displays']
            task_absent = not any(row.get('task_id') == state['task']['task_id']
                for section in ('live_tasks', 'internal', 'visible', 'hidden')
                for row in after['tasks'][section].values())
            need(time.monotonic() < until, 'owned process census exceeded original release deadline')
            process_absent = (not re.search(r'(?m)^\s*' + str(state['pid']) + r'\s', processes.decode())
                and state['remote'] not in processes.decode())
            absent = display_absent and task_absent and process_absent
            consecutive_absence = consecutive_absence+1 if absent else 0
            samples.append(dict(wave=wave, observed_host_monotonic=time.monotonic(),
                display_absent=display_absent, task_and_recents_absent=task_absent,
                helper_process_absent=process_absent, consecutive_absence=consecutive_absence))
            if consecutive_absence < 2:
                remaining = until-time.monotonic()
                need(remaining > 0, 'owned helper quiescence exceeded original release deadline')
                time.sleep(min(.2, remaining))
    finally:
        put(out / 'OWNED-RELEASE-QUIESCENCE.json', encoded(dict(
            schema='hepta.ordinary-owned-release-quiescence.v1', generation=state['generation'],
            display_id=state['display_id'], deadline_host_monotonic=until,
            deadline_extended=False, request_repeated=False, samples=samples,
            current_absence_verified=consecutive_absence == 2)))
    state['released'] = True
    state['status'] = 'OWN_HELPER_DISPLAY_TASK_ABSENCE_VERIFIED'
    return {'owned_release_verified': True, 'app_cleanup_claimed': False, 'other_tasks_modified': False}


OPERATION_LOCK_WAIT_SECONDS = 5.0
OPERATION_LOCK_POLL_SECONDS = 0.05


def operation_lock_identity(fd, original):
    current, opened = LOCK.lstat(), os.fstat(fd)
    keys = ('st_dev', 'st_ino', 'st_uid', 'st_gid', 'st_mode', 'st_nlink')
    need(stat.S_ISREG(current.st_mode) and current.st_nlink == 1
         and current.st_uid == current.st_gid == 1000 and stat.S_IMODE(current.st_mode) == 0o600
         and all(getattr(original, key) == getattr(current, key) == getattr(opened, key) for key in keys),
         'canonical operation mutex identity changed')


def operation_lock_deadline(args, session, began):
    # These untrusted HOST clock snapshots can only shorten this lock wait.
    # Complete state/receipt and their original deadlines are still revalidated
    # by the unchanged action functions after admission. Cleanup has no new
    # helper-age limit: release must remain able to clean an expired helper.
    deadlines = [began + OPERATION_LOCK_WAIT_SECONDS]
    if args.command not in ('create', 'release'):
        snapshot = json.loads(regular(session / 'STATE.json'))
        started = snapshot.get('host_started_monotonic')
        need(type(started) in (int, float) and math.isfinite(started) and 0 <= started <= began,
             'original helper clock required before waiting for operation lock')
        deadlines.append(started + 900)
        if args.inspection is not None:
            receipt = json.loads(regular(args.inspection))
            observed = receipt.get('observed_host_monotonic')
            need(type(observed) in (int, float) and math.isfinite(observed) and 0 <= observed <= began,
                 'original inspection clock required before waiting for operation lock')
            deadlines.append(observed + 120)
    return min(deadlines)


def acquire_operation_lock(fd, original, deadline, audit):
    began = time.monotonic()
    need(type(deadline) in (int, float) and math.isfinite(deadline)
         and began < deadline <= began + OPERATION_LOCK_WAIT_SECONDS,
         'bounded operation lock wait expired')
    audit.update(started_host_monotonic=began, deadline_host_monotonic=deadline,
                 flock_attempts=0, phone_commands_retried=False, original_deadline_extended=False)
    try:
        while True:
            operation_lock_identity(fd, original)
            need(time.monotonic() < deadline, 'bounded operation lock wait expired')
            audit['flock_attempts'] += 1
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except OSError as busy:
                if busy.errno not in (errno.EAGAIN, errno.EACCES):
                    raise
                remaining = deadline - time.monotonic()
                need(remaining > 0, 'bounded operation lock wait expired')
                time.sleep(min(OPERATION_LOCK_POLL_SECONDS, remaining))
    finally:
        audit['finished_host_monotonic'] = time.monotonic()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('create', 'capture', 'tap', 'scroll-settings', 'scroll-main', 'scroll-apps', 'scroll-general-apps', 'scroll-web-apps', 'release'))
    parser.add_argument('--session', type=Path, required=True)
    parser.add_argument('--dex', type=Path)
    parser.add_argument('--instruction')
    parser.add_argument('--target-package')
    parser.add_argument('--target-user', type=int, choices=(0, 10))
    parser.add_argument('--selection-mode', choices=('automatic', 'manual', 'general', 'web-helper'), default='automatic')
    parser.add_argument('--ordinary-main-vd', action='store_true')
    parser.add_argument('--note-target-set', type=Path)
    parser.add_argument('--expected-profile')
    parser.add_argument('--expected-compute', choices=('gpu', 'npu'))
    parser.add_argument('--apk-sha256')
    parser.add_argument('--version-code', type=int)
    parser.add_argument('--version-name')
    parser.add_argument('--idle-proof', action='store_true')
    parser.add_argument('--inspection', type=Path)
    parser.add_argument('--frame-sha256')
    parser.add_argument('--text')
    parser.add_argument('--node-id')
    parser.add_argument('--x', type=int)
    parser.add_argument('--y', type=int)
    parser.add_argument('--end-x', type=int)
    parser.add_argument('--end-y', type=int)
    parser.add_argument('--direction', choices=('forward', 'backward'))
    parser.add_argument('--dialog-title')
    parser.add_argument('--list-bounds')
    parser.add_argument('--viewport-bounds')
    parser.add_argument('--anchor-text')
    parser.add_argument('--anchor-bounds')
    parser.add_argument('--start-task', action='store_true')
    parser.add_argument('--stop-task', action='store_true')
    parser.add_argument('--owner-task-ui', action='store_true')
    parser.add_argument('--business-seconds', type=int, default=300)
    args = parser.parse_args()
    htp316_require_build()  # Before any protocol, session, lock or Phone operation.
    if args.command == 'create':
        need(args.ordinary_main_vd is True, '032 functional edit1 GPU requires a new ordinary Main virtual display')
    need(args.note_target_set is None or (args.command == 'create'
         and args.selection_mode == 'general' and args.target_user == 10
         and args.target_package in NOTE_TARGET_PACKAGES
         and args.expected_profile == 'qwen3.5-4b-q4_0' and args.expected_compute == 'npu'),
         'note declaration only belongs to a new automatic Qwen note acceptance')
    need(not args.ordinary_main_vd or (args.command == 'create' and args.selection_mode == 'general'
         and args.target_user == 10), 'ordinary Main mode is only available for a new General create')
    if args.command == 'create' and args.selection_mode == 'web-helper':
        need(_WEB_SUCCESSOR_PIN is not None, 'Web successor is unbound; no Phone or lock operation admitted')
        need(args.selection_mode == 'web-helper' and args.target_user == 0 and args.target_package == 'org.trillionnium.hepta.webhelper'
             and args.instruction == '查询南航官网2027年1月20日北京到上海的单程机票，1名成人。' and args.expected_profile == 'qwen3.5-4b-q4_0'
             and args.expected_compute == 'npu', 'fixed ordinary Web owner only')
    if args.command == 'scroll-web-apps':
        require_web_apps_scroll_arguments(args)
    if args.command in ('scroll-apps', 'scroll-general-apps'):
        require_apps_scroll_arguments(args)
    load_protocol()
    session = args.session
    session_root = Path(__file__).resolve().parent / 'sessions'
    need(session.is_absolute() and session.resolve() == session and session.parent == session_root
         and re.fullmatch('[A-Za-z0-9._-]+', session.name), 'new isolated ordinary session path required')
    if args.command == 'create':
        need(hcsn_profile_admitted(args.expected_profile,args.expected_compute,args.target_package,args.target_user,args.selection_mode) and args.note_target_set is None, 'only original user10 HCSN General tasks are admitted')
        need(args.dex is not None, 'create requires exact pinned dex')
        need(type(args.instruction) is str and 0 < len(args.instruction.encode()) <= 8192 and '\x00' not in args.instruction,
             'an explicit instruction for this new outer UI is required')
        need(type(args.target_package) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', args.target_package)
             and args.target_user in (0, 10), 'explicit test target package/user required')
        if args.selection_mode == 'general':
            need(args.target_user == 10 and type(args.expected_profile) is str and args.expected_profile
                 and args.expected_compute in ('gpu', 'npu'),
                 'general create requires work-profile10 and exact expected local profile/compute')
        need(type(args.version_code) is int and args.version_code == 568766032, 'exact explicit 032 functional product version required')
        need(type(args.version_name) is str and re.fullmatch('0\\.568766032\\.0\\-hcsn\\-local\\-bg', args.version_name),
             'explicit expected version name required')
        need(type(args.apk_sha256) is str and re.fullmatch('[0-9a-f]{64}', args.apk_sha256), 'explicit installed APK SHA required')
        activation_api().require_product({'apk_sha256': args.apk_sha256, 'version_code': args.version_code,
            'version_name': args.version_name})
        session.mkdir(mode=0o700, parents=False, exist_ok=False)
    else:
        need(session.is_dir() and not session.is_symlink(), 'existing own ordinary session required')
    out = session / ('entry-' + str(time.time_ns()) + '-' + args.command)
    out.mkdir(mode=0o700)
    fd, locked, state, phone = None, False, None, None
    result = {'schema': SCHEMA + '.result', 'command': args.command, 'passed': False,
        'main_screen_inputs': 0, 'cover_screen_inputs': 0, 'business_app_inputs': 0,
        'host_external_model_requests': 0, 'direct_private_mutations': 0, 'old_history_reconstructed': False,
        'missing_history_declared_pass': False, 'automatic_retry': False, 'evidence_dir': str(out)}
    try:
        a = LOCK.lstat()
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_uid == a.st_gid == 1000
             and stat.S_IMODE(a.st_mode) == 0o600, 'canonical shared lock required')
        fd = os.open(LOCK, os.O_RDWR | os.O_NOFOLLOW)
        lock_deadline = operation_lock_deadline(args, session, time.monotonic())
        result['operation_lock_wait'] = {}
        acquire_operation_lock(fd, a, lock_deadline, result['operation_lock_wait'])
        locked = True
        operation_lock_identity(fd, a)
        need(time.monotonic() < lock_deadline, 'original operation lock deadline expired after acquisition')
        need((a.st_dev, a.st_ino) == (os.fstat(fd).st_dev, os.fstat(fd).st_ino), 'mutex replaced while opening')
        if args.command == 'create':
            state = {'schema': SCHEMA, 'session_id': uuid.uuid4().hex, 'apk_sha256': args.apk_sha256, 'version_code': args.version_code, 'version_name': args.version_name,
                'controller_protocol': CONTROLLER_PROTOCOL, 'controller_evidence_route': CONTROLLER_EVIDENCE_ROUTE,
                'controller_product_binding_sha256': HTP316_BUILD_BINDING_SHA256,
                'host_boot': Path('/proc/sys/kernel/random/boot_id').read_text().strip(), 'phone_boot': None,
                'host_started_monotonic': time.monotonic(), 'remote': '/data/local/tmp/hepta-vdisplay-profile-' + uuid.uuid4().hex,
                'instruction': args.instruction, 'instruction_sha256': sha(args.instruction.encode()),
                'target_package': args.target_package, 'target_user': args.target_user,
                'selection_mode': args.selection_mode, 'expected_profile': args.expected_profile, 'expected_compute': args.expected_compute,
                'hepta_ui_inputs': 0, 'used_inspections': [], 'physical_change_latched': False,
                'physical_observation_policy': PHYSICAL_OBSERVATION_POLICY,
                'start_refusal_protocol': start_refusal_api().PROTOCOL,
                'start_attempted': False, 'business_start_observed': False, 'business_task_id': None,
                'status': 'CREATING_FRESH_ORDINARY_UI', 'released': False}
            if args.ordinary_main_vd:
                state['controller_entry_mode'] = MAIN_VD_MODE
            if args.note_target_set is not None:
                freeze_note_target_set(args.note_target_set, state, session)
        else:
            raw = regular(session / 'STATE.json')
            put(out / 'STATE-LOADED.json', raw)
            state = json.loads(raw)
            need(state.get('schema') == SCHEMA and type(state.get('version_code')) is int and state['version_code'] >= 150
                 and type(state.get('version_name')) is str and re.fullmatch('0\\.568766032\\.0\\-hcsn\\-local\\-bg', state['version_name'])
                 and re.fullmatch('[0-9a-f]{64}', str(state.get('apk_sha256')))
                 and type(state.get('instruction')) is str and sha(state['instruction'].encode()) == state.get('instruction_sha256'),
                 'state is not this explicit ordinary instruction')
        need(hcsn_profile_admitted(state.get('expected_profile'),state.get('expected_compute'),state.get('target_package'),state.get('target_user'),state.get('selection_mode')), 'retired or foreign controller state')
        htp316_require_state(state)
        ordinary_main_mode(state)
        need(state.get('start_refusal_protocol') == start_refusal_api().PROTOCOL, 'this controller requires its original new-session protocol')
        activation_api().require_product(state)
        if state.get('selection_mode') == 'web-helper':
            need(_WEB_SUCCESSOR_PIN is not None, 'Web successor is unbound; no Phone operation admitted')
            web_helper_api().ready(state)
        if args.command != 'create':
            activation_api().bound(state, helper_api)
        put(out / 'STATE-BEFORE.json', encoded(state))
        wait_general_start_quiet(state, session)
        wait_general_recovery_quiet(state, session)
        phone = Phone(out, fd, state)
        result['installed_current'] = phone.installed()
        if args.command == 'create':
            result.update(create(phone, state, out, session, args.dex))
        elif args.command == 'capture':
            before = physical(phone, out, 'before-capture')
            bind_task(before['tasks'], state)
            review = out / 'review'
            review.mkdir(mode=0o700)
            result['inspection'] = inspect(phone, state, review)
            after = physical(phone, out, 'after-capture')
            bind_task(after['tasks'], state)
            app = app_observation(phone, out, 'after-capture')
            result['app_observation'] = app
            result['business'] = reconcile_business(app, state)
            if args.idle_proof:
                result['idle_ui_proof'] = idle_ui_proof(phone, state, out, app)
        elif args.command == 'tap':
            need(args.inspection and args.frame_sha256 and (args.text or args.node_id),
                 'tap requires a reviewed inspection, frame SHA and exact Hepta control selector')
            result.update(tap(phone, state, out, session, args))
        elif args.command == 'scroll-settings':
            need(args.inspection and args.frame_sha256 and args.dialog_title and args.list_bounds and args.direction,
                 'settings scroll requires reviewed inspection/frame, exact dialog/ListView and direction')
            result.update(scroll_settings(phone, state, out, session, args))
        elif args.command == 'scroll-web-apps':
            result.update(scroll_web_apps(phone, state, out, session, args))
        elif args.command in ('scroll-apps', 'scroll-general-apps'):
            result.update(scroll_apps(phone, state, out, session, args))
        elif args.command == 'scroll-main':
            need(args.inspection and args.frame_sha256 and args.viewport_bounds and args.direction
                 and args.anchor_text and args.anchor_bounds,
                 'main scroll requires reviewed frame, exact viewport and noninteractive DOWN anchor')
            result.update(scroll_main(phone, state, out, session, args))
        else:
            app = app_observation(phone, out, 'release-admission')
            require_idle(app)
            if state.get('start_attempted'):
                if state.get('selection_mode') == 'general':
                    business = general_release_start_admission(app, state)
                    result['business'] = business
                else:
                    need(state.get('business_start_observed') is True, 'uncertain Start must be reconciled before ordinary release')
                    result['business'] = reconcile_business(app, state)
            result.update(release(phone, state, out, session))
        phone.installed()
        result['passed'] = True
    except BaseException as error:
        result.update(error=type(error).__name__ + ': ' + str(error), traceback=traceback.format_exc())
    finally:
        try:
            if locked and state is not None:
                persist(session, state)
                put(out / 'STATE-AFTER.json', encoded(state))
                result['state'] = reference(out / 'STATE-AFTER.json')
        finally:
            if fd is not None:
                if locked:
                    fcntl.flock(fd, fcntl.LOCK_UN)
                os.close(fd)
        result['operation_lock_acquired'] = locked
        if phone is not None:
            result['observation_transport_diagnostics'] = {
                'schema': 'hepta.observation-transport-diagnostic.v1',
                'wire_cohorts': getattr(phone, '_observation_wire_diagnostics', []),
                'policy_admissions': getattr(phone, '_policy_admission_diagnostics', []),
                'diagnostics_grant_authority': False,
                'persisted_after_operation': True}
        put(out / 'RESULT.json', encoded(result))
        print(json.dumps(result, ensure_ascii=False))
    return 0 if result['passed'] else 1


_NATIVE_TOOL_PIN = {'bytes': 55814, 'sha256': '599f2cf61a3a0cfe2a78855af4e2abe5c404f3182fdce890635affb3e0357fce'}
_CALCULATOR_TOOL_PIN = {'bytes': 41590, 'sha256': '91c9e653e24785183d0d0ffa51d42ef012d1bf98202ed14a4f05ed8f81fbf855'}
_CALCULATOR_VERIFIER_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/math/MATH-VERIFIER568759696.json', 'bytes': 2316, 'sha256': 'fcfc28e1ba8dad7053e359710a12cd69f8fedaeb03268b2a51bb4190f2f831a8'}
_native_tool_module=None
_calculator_tool_module=None
def native_tool_receipts_api():
    global _native_tool_module
    if _native_tool_module is None:
        path=Path(__file__).resolve().parent/'ordinary_native_tool_receipts.py'
        raw=regular(path,65536)
        need(len(raw)==_NATIVE_TOOL_PIN['bytes'] and sha(raw)==_NATIVE_TOOL_PIN['sha256'],'Native tool consumer source changed')
        value=types.ModuleType('hepta_native_tool_receipts_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure_grounding(general_read_result_api())
        general_read_result_api().configure_native_receipts(value)
        _native_tool_module=value
    return _native_tool_module
def calculator_workflow_api():
    global _calculator_tool_module
    if _calculator_tool_module is None:
        path=Path(__file__).resolve().parent/'ordinary_calculator_workflow.py'
        raw=regular(path,65536)
        need(len(raw)==_CALCULATOR_TOOL_PIN['bytes'] and sha(raw)==_CALCULATOR_TOOL_PIN['sha256'],'Calculator consumer source changed')
        value=types.ModuleType('hepta_calculator_workflow_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(native_tool_receipts_api(),_CALCULATOR_VERIFIER_PIN['path'],_CALCULATOR_VERIFIER_PIN['sha256'],litert_cleanup_api())
        _calculator_tool_module=value
    return _calculator_tool_module


_WEB_SUCCESSOR_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/web/WEB-SUCCESSOR-INPUT.json', 'bytes': 1167, 'sha256': '1a626f675ca842d29f2b21f07c28fb53fc439fa3e8b850b26ebae85328dcdde0'}
_WEB_CONSUMER_PIN = {'bytes': 52382, 'sha256': '27943cbca425972bda4fc0177b938d06bb16c5becdcc9fda81b1dfc988df981f'}
_web_module = None
def web_helper_api():
    global _web_module
    if _web_module is None:
        path=Path(__file__).resolve().parent/'ordinary_webflight.py'
        raw=regular(path,131072)
        need(len(raw)==_WEB_CONSUMER_PIN['bytes'] and sha(raw)==_WEB_CONSUMER_PIN['sha256'],'Web consumer changed')
        value=types.ModuleType('hepta_ordinary_webflight_pinned')
        value.__file__=str(path)
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.BINDING_PIN=_WEB_SUCCESSOR_PIN
        explicit=explicit_readonly_api()
        value.configure(types.SimpleNamespace(put=put,encoded=encoded,reference=reference,read_reference=read_reference,
            preferences=preferences,runtime_configuration=runtime_configuration,regular=regular,focused=focused,
            selected_button=selected_button,private_script=explicit.private_script,parse_private=explicit.parse_private,
            require_same_task=require_same_task,require_idle=require_idle),native_tool_receipts_api())
        _web_module=value
    return _web_module

def require_web_apps_scroll_arguments(args):
    need(args.command=='scroll-web-apps' and args.dialog_title=='个人空间后台应用（最多 6 个）'
         and args.node_id=='android:id/select_dialog_listview','exact normal personal helper catalogue required')
    need(args.inspection is not None and type(args.frame_sha256) is str
         and re.fullmatch('[0-9a-f]{64}',args.frame_sha256)
         and type(args.list_bounds) is str and args.direction in ('forward','backward'),'reviewed Web catalogue frame required')
    need(all(getattr(args,k,None) is None for k in ('x','y','end_x','end_y','viewport_bounds','anchor_text','anchor_bounds'))
         and not args.start_task and not args.stop_task and not args.owner_task_ui,'Web catalogue uses its derived gesture only')

def web_apps_swipe_command(state,target,direction):
    need(state.get('selection_mode')=='web-helper' and state.get('target_user')==0
         and state.get('target_package')=='org.trillionnium.hepta.webhelper','fixed user0 helper only')
    need(type(state.get('display_id')) is int and state['display_id']>1,'owned outer only')
    need(type(target) is dict and target.get('package')==PKG and target.get('class')=='android.widget.ListView'
         and target.get('dialog_title')=='个人空间后台应用（最多 6 个）'
         and target.get('id')=='android:id/select_dialog_listview'
         and all(target.get(k) is True for k in ('visible','enabled','scrollable')),'exact Web catalogue ListView')
    match=re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)',str(target.get('bounds')))
    need(match is not None and direction in ('forward','backward'),'Web catalogue geometry')
    left,top,right,bottom=map(int,match.groups())
    need(0<=left<right<=720 and 0<=top<bottom<=1280 and right-left>48 and bottom-top>176,'Web catalogue bounds')
    distance=min(240,(bottom-top-48)//2);x,middle=(left+right)//2,(top+bottom)//2
    y=middle+distance//2 if direction=='forward' else middle-distance//2
    end_y=y-distance if direction=='forward' else y+distance
    need(64<=abs(end_y-y)<=min(480,(bottom-top-48)//2)
         and left+24<=x<=right-24 and top+24<=y<=bottom-24 and top+24<=end_y<=bottom-24,'bounded Web catalogue gesture')
    return ['input','-d',str(state['display_id']),'swipe',str(x),str(y),str(x),str(end_y),'250']

def selected_web_apps_list(observation,state,title,bounds,node_id=None):
    need(title=='个人空间后台应用（最多 6 个）' and node_id=='android:id/select_dialog_listview','Web normal personal dialogue only')
    nodes=focused(observation,state)
    need(sum(n.get('text')==title and n.get('visible') is True for n in nodes)==1,'one Web catalogue heading')
    lists=[n for n in nodes if n.get('class')=='android.widget.ListView' and n.get('visible') is True]
    need(len(lists)==1,'one visible Web catalogue')
    n=lists[0]
    need(n.get('id')==node_id and n.get('bounds')==bounds and n.get('enabled') is True and n.get('scrollable') is True,'same Web catalogue')
    value={k:n.get(k) for k in ('window_id','package','class','id','bounds','visible','enabled','scrollable')}
    value['dialog_title']=title
    web_apps_swipe_command(state,value,'forward')
    return value

WEB_CATALOGUE_SCROLL_LIMIT = 16

def web_catalogue_page(observation, state, target):
    need(observation.get('display_id') == state['display_id']
         and observation.get('generation') == state['generation']
         and observation.get('non_suppressing') is True, 'current Web catalogue observation identity')
    need(selected_web_apps_list(observation, state, target['dialog_title'], target['bounds'], target['id']) == target,
         'same owned personal catalogue window and bounds')
    nodes = focused(observation, state)
    headings = [n for n in nodes if n.get('text') == target['dialog_title'] and n.get('visible') is True]
    need(len(headings) == 1 and headings[0].get('class') == 'android.widget.TextView'
         and headings[0].get('id') == 'android:id/alertTitle'
         and headings[0].get('window_id') == target['window_id'], 'exact personal catalogue heading role')
    left, top, right, bottom = map(int, target['bounds'].split())
    rows = []
    for node in nodes:
        if node.get('class') != 'android.widget.CheckedTextView' or node.get('visible') is not True:
            continue
        need(node.get('window_id') == target['window_id'] and node.get('package') == PKG
             and node.get('id') == 'android:id/text1' and node.get('enabled') is True
             and node.get('checkable') is True, 'current personal catalogue row role')
        match = re.fullmatch(r'(-?\d+) (-?\d+) (-?\d+) (-?\d+)', str(node.get('bounds')))
        need(match is not None, 'catalogue row bounds required')
        l, t, r, b = map(int, match.groups())
        need(left <= l < r <= right and top <= t < b <= bottom, 'catalogue row outside current ListView')
        # Android clips edge rows. Only interior rows establish pagination progress.
        if t == top or b == bottom:
            continue
        value = node.get('text')
        need(type(value) is str and ' · ' in value, 'complete catalogue package label required')
        label, package = value.rsplit(' · ', 1)
        need(label and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', package),
             'exact package suffix in catalogue row')
        rows.append((t, b, package))
    rows.sort()
    packages = [row[2] for row in rows]
    need(2 <= len(rows) <= 128 and len(set(packages)) == len(packages)
         and all(rows[i-1][1] <= rows[i][0] for i in range(1, len(rows))),
         'distinct complete nonoverlapping catalogue rows required')
    return {'schema': 'hepta.web-catalogue-page.v1', 'session_id': state['session_id'],
            'generation': state['generation'], 'display_id': state['display_id'],
            'task': dict(state['task']), 'apk_sha256': state['apk_sha256'],
            'window_id': target['window_id'], 'list_bounds': target['bounds'],
            'packages': packages, 'row_set_sha256': sha(encoded(sorted(packages)))}

def web_catalogue_history(state, pending=False):
    count = state.get('web_catalogue_scrolls', 0)
    need(type(count) is int and 0 <= count <= WEB_CATALOGUE_SCROLL_LIMIT, 'Web catalogue cumulative scroll count')
    pages = state.get('web_catalogue_pages', [])
    expected = count if pending else (count+1 if count else 0)
    need(type(pages) is list and len(pages) == expected,
         'Web catalogue history must close every previous original scroll')
    seen = set()
    keys = {'schema', 'session_id', 'generation', 'display_id', 'task', 'apk_sha256',
            'window_id', 'list_bounds', 'packages', 'row_set_sha256'}
    for page in pages:
        need(type(page) is dict and set(page) == keys and page['schema'] == 'hepta.web-catalogue-page.v1'
             and all(page[k] == state[k] for k in ('session_id', 'generation', 'display_id', 'task', 'apk_sha256'))
             and type(page['window_id']) is int and page['window_id'] > 0
             and re.fullmatch(r'\d+ \d+ \d+ \d+', str(page['list_bounds'])), 'same scope catalogue history')
        packages = page['packages']
        need(type(packages) is list and 2 <= len(packages) <= 128
             and all(type(x) is str and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z][A-Za-z0-9_]*)+', x) for x in packages)
             and len(set(packages)) == len(packages)
             and page['row_set_sha256'] == sha(encoded(sorted(packages))), 'complete catalogue history row set')
        need(page['row_set_sha256'] not in seen, 'catalogue page cycle in retained history')
        seen.add(page['row_set_sha256'])
    return pages

def web_catalogue_progress(before, after, pages, direction):
    need(direction in ('forward', 'backward') and pages and before == pages[-1],
         'original catalogue direction and page required')
    need(all(before[k] == after[k] for k in ('schema', 'session_id', 'generation', 'display_id',
         'task', 'apk_sha256', 'window_id', 'list_bounds')), 'catalogue identity changed after scroll')
    old, new = before['packages'], after['packages']
    need(after['row_set_sha256'] != before['row_set_sha256'], 'catalogue scroll made no complete-row progress')
    need(all(after['row_set_sha256'] != p['row_set_sha256'] for p in pages), 'catalogue scroll revisited a previous page')
    shared = [x for x in old if x in new]
    need(shared and shared == [x for x in new if x in old] and set(new)-set(old),
         'adjacent catalogue pages require ordered overlap and new complete rows')
    if direction == 'forward':
        need(new[0] > old[0] and new[-1] > old[-1], 'catalogue did not move forward')
    else:
        need(new[0] < old[0] and new[-1] < old[-1], 'catalogue did not move backward')

def web_scroll_admission(state,record):
    need(record.get('kind')=='WEB_HELPER_CATALOGUE_SCROLL' and state.get('selection_mode')=='web-helper'
         and not state.get('physical_change_latched') and not state.get('start_attempted')
         and not state.get('explicit_readonly_attempt'),'idle owned Web catalogue')
    reviewed=record.get('inspection');used=state.get('used_inspections')
    need(type(reviewed) is dict and re.fullmatch('[0-9a-f]{64}',str(reviewed.get('sha256')))
         and state.get('latest_inspection') is None and type(used) is list and used
         and used[-1]==reviewed['sha256'] and used.count(reviewed['sha256'])==1,'just-consumed Web inspection')
    count=state.get('web_catalogue_scrolls')
    need(type(count) is int and 1<=count<=WEB_CATALOGUE_SCROLL_LIMIT,'Web catalogue fixed sixteen-scroll ceiling')
    pages=web_catalogue_history(state,pending=True)
    need(pages and record.get('catalogue_page_before')==pages[-1]
         and record.get('catalogue_progress_verified') is False
         and record.get('dispatch_outcome')=='UNKNOWN_UNTIL_COMMAND_COMPLETES', 'original pending catalogue input only')
    expected=web_apps_swipe_command(state,record.get('target'),record.get('direction'))
    coordinates=[record.get(k) for k in ('x','y','end_x','end_y')]
    need(all(type(v) is int for v in coordinates) and coordinates==list(map(int,expected[4:8])),'same derived Web gesture')
    return expected

def scroll_web_apps(phone, state, out, session, args):
    require_web_apps_scroll_arguments(args)
    need(state.get('selection_mode') == 'web-helper' and state.get('target_user') == 0
         and state.get('target_package') == 'org.trillionnium.hepta.webhelper', 'fixed user0 helper catalogue')
    need(type(state.get('web_catalogue_scrolls', 0)) is int and 0 <= state.get('web_catalogue_scrolls', 0) < WEB_CATALOGUE_SCROLL_LIMIT,
         'Web catalogue has sixteen single-use scrolls at most')
    need(not state.get('physical_change_latched'), 'previous isolation check failed')
    need(not state.get('start_attempted') and not state.get('explicit_readonly_attempt'),
         'catalogue scrolling is allowed only before this original goal/request dispatch')
    receipt_ref = reference(args.inspection)
    need(receipt_ref == state.get('latest_inspection') and receipt_ref['sha256'] not in state['used_inspections'],
         'inspection is stale or already consumed')
    receipt = json.loads(read_reference(receipt_ref))
    need(receipt['session_id'] == state['session_id'] and receipt['task'] == state['task']
         and receipt['generation'] == state['generation'] and receipt['display_id'] == state['display_id']
         and receipt['apk_sha256'] == state['apk_sha256']
         and 0 <= time.monotonic()-receipt['observed_host_monotonic'] <= 120,
         'reviewed frame lifetime/identity differs')
    need(sha(read_reference(receipt['frame'])) == args.frame_sha256, 'reviewed PNG SHA differs')
    old_ob = json.loads(read_reference(receipt['observation']))
    original = selected_web_apps_list(old_ob, state, args.dialog_title, args.list_bounds, args.node_id)
    page = web_catalogue_page(old_ob, state, original)
    pages = web_catalogue_history(state)
    need(not pages or page == pages[-1], 'catalogue page changed outside the last completed original scroll')
    command = web_apps_swipe_command(state, original, args.direction)
    x, y, end_x, end_y = map(int, command[4:8])
    before = physical(phone, out, 'before-apps-scroll')
    bind_task(before['tasks'], state)
    prior = app_observation(phone, out, 'before-apps-scroll')
    require_idle(prior)
    require_main_workers(phone, state, out, 'before-apps-scroll-workers')
    fresh_dir = out / 'fresh-reviewed-frame'
    fresh_dir.mkdir(mode=0o700)
    actual_ref = inspect(phone, state, fresh_dir)
    actual = json.loads(read_reference(actual_ref))
    actual_ob = json.loads(read_reference(actual['observation']))
    need(actual['frame']['sha256'] == args.frame_sha256, 'frame changed since review; inspect the fresh frame before scrolling')
    need(selected_web_apps_list(actual_ob, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'reviewed app catalogue ListView changed')
    need(web_catalogue_page(actual_ob, state, original) == page, 'reviewed catalogue complete rows changed')
    live(phone, state, out, 'policy-apps-scroll')
    latest = app_observation(phone, out, 'immediately-before-apps-scroll')
    require_idle(latest)
    require_main_workers(phone, state, out, 'immediately-before-apps-scroll-workers')
    need(latest['control'] == prior['control'] and latest.get('runtime') == prior.get('runtime'),
         'idle controller or runtime changed before settings scroll')
    observation_dir = out / 'final-observation'
    observation_dir.mkdir(mode=0o700)
    final_deadline = min(time.monotonic()+1.5, receipt['observed_host_monotonic']+120,
                         state['host_started_monotonic']+900)
    observation = p.observe(phone, state, observation_dir, helper_api)
    need(time.monotonic() < final_deadline, 'final AX exceeded original 1.5-second input admission budget')
    need(selected_web_apps_list(observation, state, args.dialog_title, args.list_bounds, args.node_id) == original,
         'app catalogue ListView changed at final AX')
    need(web_catalogue_page(observation, state, original) == page, 'catalogue complete rows changed at final AX')
    def windows(value):
        return [{k: w.get(k) for k in ('id', 'display_id', 'focused', 'active', 'title')} for w in value['windows']]
    need(windows(observation) == windows(actual_ob) == windows(old_ob), 'owned app catalogue window identity changed')
    state['used_inspections'].append(receipt_ref['sha256'])
    state['latest_inspection'] = None
    if not pages:
        state['web_catalogue_pages'] = [page]
    state['web_catalogue_scrolls'] = state.get('web_catalogue_scrolls', 0) + 1
    state['last_input'] = {'kind': 'WEB_HELPER_CATALOGUE_SCROLL', 'target': original, 'direction': args.direction,
        'x': x, 'y': y, 'end_x': end_x, 'end_y': end_y, 'duration_ms': 250,
        'inspection': receipt_ref, 'dispatch_outcome': 'UNKNOWN_UNTIL_COMMAND_COMPLETES',
        'catalogue_page_before': page, 'catalogue_progress_verified': False}
    persist(session, state)
    phone.input_token = command
    phone.input_deadline = final_deadline
    phone.command(command.copy(), 'ordinary-app-catalogue-list-scroll', timeout=1.5)
    state['last_input']['dispatch_outcome'] = 'INPUT_COMMAND_RETURNED_ZERO'
    state['hepta_ui_inputs'] += 1
    persist(session, state)
    after = physical(phone, out, 'after-apps-scroll')
    bind_task(after['tasks'], state)
    app = app_observation(phone, out, 'after-apps-scroll')
    require_idle(app)
    require_main_workers(phone, state, out, 'after-apps-scroll-workers')
    need(time.monotonic() < state['host_started_monotonic']+900, 'original outer lease expired before catalogue progress read')
    progress_dir = out / 'after-scroll-progress'
    progress_dir.mkdir(mode=0o700)
    progress_ob = p.observe(phone, state, progress_dir, helper_api)
    need(time.monotonic() < state['host_started_monotonic']+900, 'original outer lease expired during catalogue progress read')
    need(windows(progress_ob) == windows(observation), 'catalogue window changed after original scroll')
    after_page = web_catalogue_page(progress_ob, state, original)
    web_catalogue_progress(page, after_page, state['web_catalogue_pages'], args.direction)
    state['web_catalogue_pages'].append(after_page)
    state['last_input']['catalogue_progress_verified'] = True
    state['last_input']['catalogue_observation'] = reference(progress_dir / 'observation.json')
    persist(session, state)
    return {'apps_scroll_dispatched': True, 'target': original, 'direction': args.direction,
            'catalogue_progress_verified': True, 'cumulative_scrolls': state['web_catalogue_scrolls'],
            'scope_scroll_limit': WEB_CATALOGUE_SCROLL_LIMIT, 'catalogue_page_after': after_page,
            'duration_ms': 250, 'derived_gesture': dict(x=x, y=y, end_x=end_x, end_y=end_y),
            'app_observation': app, 'host_business_app_inputs': 0,
            'business_result_claimed': False, 'automatic_repeat': False,
            'next_step': 'capture and review the newly visible app catalogue rows before any further input'}




GENERAL_DETACHED_HISTORY_PIN = {'bytes': 19185, 'sha256': 'eb5be089715e531c61b7ba760110e5c53ad49220271d65ffd90b48c3e90f5a00'}

GENERAL_DETACHED_HISTORY_INPUTS_PIN = {'path': '/home/qq/hepta-razr-f555c7f2aaeb-final568759696-r1/controller568759696-r3/deps/detached-history/REPLAY-INPUTS.json', 'bytes': 1412, 'sha256': 'da3b2a1a9a8d20217b986577a6b8997b2556ee0d49435de5a498019afd1139d3'}

_general_detached_history_module = None

def general_detached_history_api():
    global _general_detached_history_module
    if _general_detached_history_module is None:
        path=Path(__file__).resolve().parent/'ordinary_general_detached_history.py'
        raw=regular(path,GENERAL_DETACHED_HISTORY_PIN['bytes'])
        need(len(raw)==GENERAL_DETACHED_HISTORY_PIN['bytes'] and sha(raw)==GENERAL_DETACHED_HISTORY_PIN['sha256'],
             'General detached-history consumer source changed')
        value=types.ModuleType('ordinary_general_detached_history_pinned')
        exec(compile(raw,str(path),'exec'),value.__dict__)
        value.configure(explicit_readonly_api(),general_journal_identity,GENERAL_DETACHED_HISTORY_INPUTS_PIN)
        _general_detached_history_module=value
    return _general_detached_history_module

GENERAL_RECOVERY_HOST_QUIET_SECONDS = 30.0

_GENERAL_RECOVERY_QUIET_SUBJECT = ('session_id', 'host_boot', 'phone_boot',
    'apk_sha256', 'instruction_sha256', 'generation', 'display_id', 'task', 'general_task_id')

def general_recovery_quiet_record(state):
    dispatch = state.get('general_recovery_dispatch')
    value = state.get('general_recovery_host_quiet')
    if dispatch is None:
        need(value is None, 'Recovery quiet has no original dispatch')
        return None
    identity = {key: state.get(key) for key in _GENERAL_RECOVERY_QUIET_SUBJECT}
    used = state.get('used_inspections')
    need(type(dispatch) is dict and set(dispatch) == {'schema', 'subject', 'inspection_sha256',
         'button', 'automatic_retry', 'input_authority_extended'}
         and dispatch.get('schema') == SCHEMA + '.general-recovery-dispatch.v1'
         and state.get('selection_mode') == 'general' and dispatch.get('subject') == identity
         and type(dispatch.get('inspection_sha256')) is str
         and re.fullmatch('[0-9a-f]{64}', dispatch['inspection_sha256'])
         and type(used) is list and used.count(dispatch['inspection_sha256']) == 1
         and dispatch.get('button') in RECOVERY_LABELS
         and dispatch.get('automatic_retry') is False and dispatch.get('input_authority_extended') is False,
         'original General recovery dispatch differs')
    if value is None:
        return None
    need(type(value) is dict and set(value) == {'schema', 'dispatch_sha256', 'duration_seconds',
         'started_host_monotonic', 'deadline_host_monotonic', 'reason', 'completed',
         'finished_host_monotonic', 'automatic_retry', 'input_authority_extended'}
         and value.get('schema') == SCHEMA + '.general-recovery-host-quiet.v1'
         and value.get('dispatch_sha256') == sha(encoded(dispatch))
         and value.get('duration_seconds') == GENERAL_RECOVERY_HOST_QUIET_SECONDS
         and type(value.get('started_host_monotonic')) in (int, float)
         and math.isfinite(value['started_host_monotonic']) and value['started_host_monotonic'] >= 0
         and type(value.get('deadline_host_monotonic')) in (int, float)
         and math.isfinite(value['deadline_host_monotonic'])
         and value['deadline_host_monotonic'] == value['started_host_monotonic'] + GENERAL_RECOVERY_HOST_QUIET_SECONDS
         and value.get('reason') in ('INPUT_COMMAND_RETURNED_ZERO', 'UNKNOWN_DISPATCH_OUTCOME', 'RESUME_UNRECORDED_OUTCOME')
         and type(value.get('completed')) is bool and value.get('automatic_retry') is False
         and value.get('input_authority_extended') is False,
         'original General recovery quiet record differs')
    now = time.monotonic()
    need(math.isfinite(now) and now >= value['started_host_monotonic'], 'Recovery HOST quiet clock reversed')
    if value['completed']:
        ended = value.get('finished_host_monotonic')
        need(type(ended) in (int, float) and math.isfinite(ended)
             and value['deadline_host_monotonic'] <= ended <= now, 'Recovery HOST quiet completion is premature')
    else:
        need(value.get('finished_host_monotonic') is None, 'unfinished Recovery quiet has completion time')
    return value

def arm_general_recovery_quiet(state, session, inspection, button):
    previous = general_recovery_quiet_record(state)
    old_dispatch = state.get('general_recovery_dispatch')
    need(old_dispatch is None or previous is not None and previous['completed'] is True,
         'previous General recovery quiet is not complete')
    last = state.get('last_input', {})
    need(state.get('selection_mode') == 'general' and type(inspection) is dict
         and type(inspection.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}', inspection['sha256'])
         and last.get('inspection') == inspection and last.get('target') == button
         and last.get('dispatch_outcome') == 'UNKNOWN_UNTIL_COMMAND_COMPLETES'
         and state.get('latest_inspection') is None and type(state.get('used_inspections')) is list
         and state['used_inspections'].count(inspection['sha256']) == 1
         and type(button) is dict and button.get('text') in RECOVERY_LABELS
         and (old_dispatch is None or old_dispatch['inspection_sha256'] != inspection['sha256']),
         'Recovery quiet requires this just-consumed reviewed recovery input')
    state['general_recovery_dispatch'] = dict(schema=SCHEMA + '.general-recovery-dispatch.v1',
        subject={key: state.get(key) for key in _GENERAL_RECOVERY_QUIET_SUBJECT},
        inspection_sha256=inspection['sha256'], button=button['text'],
        automatic_retry=False, input_authority_extended=False)
    state['general_recovery_host_quiet'] = None
    # This durable, single-use marker precedes the original input. A failed
    # write cannot dispatch input. A resumed marker only permits waiting.
    persist(session, state)

def wait_general_recovery_quiet(state, session, reason='RESUME_UNRECORDED_OUTCOME'):
    value = general_recovery_quiet_record(state)
    if state.get('general_recovery_dispatch') is None:
        return
    first_error = None
    if value is None:
        need(reason in ('INPUT_COMMAND_RETURNED_ZERO', 'UNKNOWN_DISPATCH_OUTCOME', 'RESUME_UNRECORDED_OUTCOME'),
             'known Recovery ACK outcome required')
        started = time.monotonic()
        need(math.isfinite(started) and started >= 0, 'Recovery HOST quiet clock is invalid')
        value = dict(schema=SCHEMA + '.general-recovery-host-quiet.v1',
            dispatch_sha256=sha(encoded(state['general_recovery_dispatch'])),
            duration_seconds=GENERAL_RECOVERY_HOST_QUIET_SECONDS, started_host_monotonic=started,
            deadline_host_monotonic=started + GENERAL_RECOVERY_HOST_QUIET_SECONDS, reason=reason,
            completed=False, finished_host_monotonic=None, automatic_retry=False, input_authority_extended=False)
        state['general_recovery_host_quiet'] = value
        try:
            persist(session, state)
        except BaseException as error:
            # Input may already have happened. A logging/storage failure must
            # not shorten the same-lock quiet interval or trigger another input.
            first_error = error
    if value['completed']:
        return
    previous = value['started_host_monotonic']
    while True:
        now = time.monotonic()
        need(math.isfinite(now) and now >= previous, 'Recovery HOST quiet clock reversed')
        previous = now
        remaining = value['deadline_host_monotonic'] - now
        if remaining <= 0:
            break
        try:
            time.sleep(min(0.25, remaining))
        except BaseException as error:
            # Keep the original lock and deadline even when waiting is
            # interrupted. Report the first failure only after quiet finishes.
            if first_error is None:
                first_error = error
    value['completed'] = True
    value['finished_host_monotonic'] = time.monotonic()
    try:
        persist(session, state)
        general_recovery_quiet_record(state)
    except BaseException:
        value['completed'] = False
        value['finished_host_monotonic'] = None
        raise
    if first_error is not None:
        raise first_error

def require_general_recovery_phone_quiet_finished(state):
    value = general_recovery_quiet_record(state)
    if state.get('general_recovery_dispatch') is not None:
        need(value is not None and value['completed'] is True,
             'General recovery HOST quiet forbids Phone operations until the original 30 seconds finish')

def _general_retired_runtime_handoff(start, end, identity, origin, terminal=None, resource=None):
    """Original stopped-owner records only; never a live permission or absence proof."""
    journal = identity['raw_journal']
    def keys(value, names):
        need(type(value) is dict and set(value) == set(names.split()),
             'GeneralApp retired handoff closed fields differ')
    def integer(value, name):
        v = value.get(name)
        need(type(v) is int and -9223372036854775808 <= v <= 9223372036854775807,
             'GeneralApp retired handoff integer differs: ' + name)
        return v
    def flag(value, name, expected):
        need(value.get(name) is expected, 'GeneralApp retired handoff flag differs: ' + name)
    def text(value, name):
        v = value.get(name)
        need(type(v) is str, 'GeneralApp retired handoff text differs: ' + name)
        return v
    keys(start, 'schema task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 target_sha256 scope_sha256 preparation_id started_elapsed_ms deadline_elapsed_ms owner_goal controller_ui_locator controller_locator_is_authority business_model_used permission_grant_supported automatic_retry controller_runtime_handoff start_attempt_id start_attempt_request_sha256 runtime_handoff_observed root_handoff_is_pending serialized_evidence_is_authority')
    keys(end, 'schema task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 target_sha256 scope_sha256 preparation_id started_elapsed_ms deadline_elapsed_ms preparation_completed worker_admitted worker_drained retired worker permission_grant_supported business_model_used business_success_claimed grants_action_authority error finished_elapsed_ms controller_runtime_handoff start_attempt_id start_attempt_request_sha256 runtime_handoff_observed runtime_handoff_initial runtime_handoff_latest serialized_evidence_is_authority')
    handoff_domain = 'same-owner-after-visible-bind.v1'
    need(text(start, 'controller_runtime_handoff') == text(end, 'controller_runtime_handoff') == handoff_domain
         and re.fullmatch('[0-9a-f]{32}', text(start, 'start_attempt_id'))
         and re.fullmatch('[0-9a-f]{64}', text(start, 'start_attempt_request_sha256'))
         and start['start_attempt_id'] == text(end, 'start_attempt_id')
         and start['start_attempt_request_sha256'] == text(end, 'start_attempt_request_sha256'),
         'GeneralApp retired handoff Start identity differs')
    for value, name, wanted in ((start, 'runtime_handoff_observed', False),
            (start, 'root_handoff_is_pending', True), (start, 'serialized_evidence_is_authority', False),
            (end, 'serialized_evidence_is_authority', False)):
        flag(value, name, wanted)
    need(type(end['runtime_handoff_observed']) is bool, 'GeneralApp retired handoff observed flag malformed')
    need(type(end.get('preparation_completed')) is bool and type(end.get('worker_admitted')) is bool
         and (end.get('error') is None or type(end.get('error')) is str),
         'GeneralApp retired handoff terminal types differ')

    wire = text(start, 'controller_ui_locator')
    need(len(wire.encode('utf-16-be')) // 2 <= 1700, 'GeneralApp retired handoff locator bound differs')
    parts = wire.split('|')
    domains = {
        'hepta.main-activity-start-locator.v1': ('main_activity_user_button', 8, False),
        'hepta.background-control-start-locator.v1': ('background_control_user_button', 11, True),
        'hepta.ordinary-main-vd-start-locator.v1': ('ordinary_main_vd_user_button', 11, True)}
    domain = domains.get(parts[0])
    need(domain is not None and len(parts) == domain[1] and parts[1] == domain[0],
         'GeneralApp retired handoff locator domain differs')
    need(all(re.fullmatch('0|[1-9][0-9]*', x) for x in parts[2:7]),
         'GeneralApp retired handoff locator integer form differs')
    uid, pid, task_id, display_id, captured = map(int, parts[2:7])
    need(10000 <= uid < 90000 and 0 < pid <= 2147483647 and 0 < task_id <= 2147483647
         and 0 <= display_id <= 2147483647 and 0 <= captured <= 9223372036854775807
         and (display_id > 1 if domain[2] else display_id in (0, 1))
         and re.fullmatch('[0-9a-f]{64}', parts[7]),
         'GeneralApp retired handoff locator values differ')
    if domain[2]:
        need(re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', parts[8]),
             'GeneralApp retired handoff control generation differs')
        labels = []
        for encoded in parts[9:11]:
            need(re.fullmatch('[A-Za-z0-9_-]+', encoded), 'GeneralApp retired handoff label encoding differs')
            raw = base64.b64decode(encoded + '=' * ((-len(encoded)) % 4), altchars=b'-_', validate=True)
            value = raw.decode('utf-8', 'strict')
            need(base64.urlsafe_b64encode(raw).rstrip(b'=').decode('ascii') == encoded
                 and 0 < len(value.encode('utf-16-be')) // 2 <= 256 and len(raw) <= 512
                 and all(ord(c) >= 32 and ord(c) != 127 for c in value),
                 'GeneralApp retired handoff label is not canonical')
            labels.append(value)
        need(labels[0].startswith('virtual:'), 'GeneralApp retired handoff virtual identity missing')
    component = 'org.trillionnium.hepta.local/org.trillionnium.hepta.local.' + (
        'BackgroundControlActivity' if parts[0] == 'hepta.background-control-start-locator.v1' else 'MainActivity')
    locator_sha = sha(wire.encode('utf-8'))
    need(uid == journal['owner_uid'] and parts[7] == identity['owner_sha256']
         and display_id != journal['display_id'] and captured <= journal['created_elapsed_ms']
         and identity['target']['package'] == 'ctrip.android.view'
         and integer(start, 'deadline_elapsed_ms') <= journal['expires_elapsed_ms'] - 30000,
         'GeneralApp retired handoff controller differs')
    goal = start.get('owner_goal')
    need(type(goal) is dict and goal.get('schema') == 'hepta.native-app-owner.v1'
         and goal.get('kind') == 'native_flight_results'
         and goal.get('package_name') == identity['target']['package']
         and goal.get('owner_sha256') == identity['owner_sha256']
         and goal.get('contract_sha256') == start['owner_goal_sha256'],
         'GeneralApp retired handoff owner goal differs')
    for key in ('owner_rewritten', 'grants_tool_authority', 'query_executed', 'business_verified'):
        flag(goal, key, False)
    if end['worker_admitted']:
        worker = end.get('worker')
        keys(worker, 'schema task_id worker_pending worker_drained retired owner_deny_button_requested attempt_reserved attempt_result_written publication_sha256 publication_elapsed_ms owner_visible_choice_registered deadline_elapsed_ms business_model_used permission_grant_supported automatic_retry visible_pixels_verified ordinary_ui_state_published initial_window_coordination')
        need(all(type(worker[k]) is bool for k in ('retired', 'visible_pixels_verified', 'ordinary_ui_state_published'))
             and (worker['initial_window_coordination'] is None or type(worker['initial_window_coordination']) is dict)
             and worker['schema'] == 'hepta.permission-preparation-worker.v1'
             and worker['task_id'] == identity['task_id']
             and integer(start, 'started_elapsed_ms') < integer(worker, 'deadline_elapsed_ms') <= integer(start, 'deadline_elapsed_ms'),
             'GeneralApp retired handoff worker identity differs')
        flag(worker, 'worker_pending', False); flag(worker, 'worker_drained', True)
        for key in ('business_model_used', 'permission_grant_supported', 'automatic_retry',
                    'owner_deny_button_requested', 'attempt_reserved', 'attempt_result_written', 'owner_visible_choice_registered'):
            flag(worker, key, False)
    else:
        need(end.get('worker') is None, 'GeneralApp retired handoff unadmitted worker differs')

    if end['runtime_handoff_observed'] is False:
        # Failed before runtime handoff: recognize only the original failed
        # terminal pair. This is not an absence proof or runtime admission.
        # The caller still validates the exact original bytes and independently
        # validates the two current-absence samples before accepting cleanup.
        need(end['preparation_completed'] is False and end['worker_admitted'] is False
             and end['worker'] is None and end['worker_drained'] is True and end['retired'] is True
             and end['runtime_handoff_initial'] is None and end['runtime_handoff_latest'] is None
             and type(end['error']) is str and bool(end['error'].strip())
             and end['started_elapsed_ms'] <= end['finished_elapsed_ms'] <= end['deadline_elapsed_ms'],
             'GeneralApp retired pre-handoff failure is incomplete')
        need(type(terminal) is dict and type(resource) is dict
             and terminal.get('error') == end['error'] == resource.get('original_task_error')
             and resource.get('error') == end['error']
             and terminal.get('goal_verified') is False
             and terminal.get('model_reported_complete') is False
             and terminal.get('tool_workflow_complete') is False
             and resource.get('business_goal_verified') is False
             and terminal.get('cleanup_known') is False and resource.get('cleanup_known') is False
             and terminal.get('steps') == [] and terminal.get('grounding_rejections') == []
             and terminal.get('result_proof') is None
             and all(type(terminal.get(k)) is int and terminal[k] == 0 for k in
                     ('model_rounds', 'routing_model_requests', 'action_attempts', 'physical_input_count'))
             and type(resource.get('action_attempts')) is int and resource['action_attempts'] == 0
             and type(resource.get('physical_input_count')) is int and resource['physical_input_count'] == 0,
             'GeneralApp retired pre-handoff original failure differs')
        need(all(terminal.get(k) is None for k in
                 ('calculator_tool_workflow', 'moto_notes_tool_workflow', 'notally_tool_workflow',
                  'product_search_tool_workflow', 'hcsn_jd_query_workflow', 'hcsn_flight_preparation',
                  'product_detail_tool_workflow', 'flight_city_tool_workflow', 'calendar_date_tool',
                  'flight_query_tool_workflow', 'calendar_read_grant')),
             'GeneralApp retired pre-handoff failure contains a business proof')
        return

    def validate_controller(proof):
        need(type(proof) is dict, 'GeneralApp retired handoff observation absent')
        preselected = proof.get('schema') == 'hepta.permission-controller-runtime-preselection-observation.v1'
        need(preselected or proof.get('schema') == 'hepta.permission-controller-runtime-observation.v1',
             'GeneralApp retired handoff observation domain differs')
        fields = 'schema generation scope_sha256 locator_sha256 owner_uid owner_pid task_id display_id owned_display_id component actual_task_token_retained observed_elapsed_ms serialized_locator_grants_authority physical_input_authorized observation_valid start_visible_observed_elapsed_ms handoff_elapsed_ms preparation_id preparation_deadline_elapsed_ms controller_runtime_handoff start_visibility_required runtime_visibility_required controller_currently_visible handoff_one_use user_permission_choice_authorized serialized_evidence_is_authority'
        keys(proof, fields + (' owner_preselection' if preselected else ''))
        need(text(proof, 'generation') == identity['generation']
             and text(proof, 'scope_sha256') == identity['scope_sha256']
             and text(proof, 'locator_sha256') == locator_sha
             and integer(proof, 'owner_uid') == uid and integer(proof, 'owner_pid') == pid
             and integer(proof, 'task_id') == task_id and integer(proof, 'display_id') == display_id
             and integer(proof, 'owned_display_id') == journal['display_id']
             and text(proof, 'component') == component
             and text(proof, 'preparation_id') == start['preparation_id']
             and integer(proof, 'preparation_deadline_elapsed_ms') == start['deadline_elapsed_ms']
             and text(proof, 'controller_runtime_handoff') == handoff_domain,
             'GeneralApp retired handoff observation identity differs')
        for key in ('actual_task_token_retained', 'observation_valid', 'start_visibility_required', 'handoff_one_use'):
            flag(proof, key, True)
        for key in ('runtime_visibility_required', 'user_permission_choice_authorized', 'serialized_locator_grants_authority',
                    'serialized_evidence_is_authority', 'physical_input_authorized'):
            flag(proof, key, False)
        need(type(proof['controller_currently_visible']) is bool, 'GeneralApp retired handoff visibility type differs')
        visible = integer(proof, 'start_visible_observed_elapsed_ms')
        handoff = integer(proof, 'handoff_elapsed_ms')
        observed = integer(proof, 'observed_elapsed_ms')
        need(captured <= visible <= captured + 15000 and handoff >= visible
             and handoff >= start['started_elapsed_ms'] and handoff <= observed < start['deadline_elapsed_ms']
             and observed <= end['finished_elapsed_ms'], 'GeneralApp retired handoff observation clock differs')
        if not preselected:
            need(visible >= journal['created_elapsed_ms'] and handoff - captured <= 15000,
                 'GeneralApp retired handoff visible bind clock differs')
            return
        owner = proof['owner_preselection']
        keys(owner, 'schema phase task_id generation owner_sha256 authorization_sha256 owner_goal_sha256 start_attempt_id start_attempt_request_sha256 owner_uid owner_pid boot_count locator_sha256 locator_captured_elapsed_ms preparation_created_elapsed_ms preparation_deadline_elapsed_ms budget_id budget_sha256 initial_lease_ttl_ms start_visible_observed_elapsed_ms observed_elapsed_ms target_bound target_commit_attempted target_committed_elapsed_ms target_sha256 display_scope_sha256 owned_display_id runtime_handoff_attempted retired refused terminal_reason actual_task_token_retained preselection_created_display preselection_launched_app permission_input_authorized physical_input_authorized cleanup_authorized serialized_evidence_is_authority target_commit_one_use runtime_handoff_one_use')
        budget = general_task_budget(journal.get('budget_id', 'standard_5m_20r'))
        need(text(owner, 'schema') == 'hepta.general-owner-preselection.v1'
             and text(owner, 'phase') == 'RUNTIME_HANDOFF_CONSUMED'
             and text(owner, 'task_id') == identity['task_id'] and text(owner, 'generation') == identity['generation']
             and text(owner, 'owner_sha256') == identity['owner_sha256']
             and text(owner, 'authorization_sha256') == journal['authorization_sha256']
             and text(owner, 'owner_goal_sha256') == start['owner_goal_sha256']
             and text(owner, 'start_attempt_id') == start['start_attempt_id']
             and text(owner, 'start_attempt_request_sha256') == start['start_attempt_request_sha256']
             and integer(owner, 'owner_uid') == uid and integer(owner, 'owner_pid') == pid
             and integer(owner, 'boot_count') == journal['boot_count']
             and text(owner, 'locator_sha256') == locator_sha
             and integer(owner, 'locator_captured_elapsed_ms') == captured
             and text(owner, 'budget_id') == budget['budget_id'] and text(owner, 'budget_sha256') == budget['budget_sha256']
             and integer(owner, 'initial_lease_ttl_ms') == budget['lease_ttl_ms']
             and text(owner, 'target_sha256') == identity['target']['wire_bytes_sha256']
             and text(owner, 'display_scope_sha256') == identity['scope_sha256']
             and integer(owner, 'owned_display_id') == journal['display_id'],
             'GeneralApp retired handoff preselection identity differs')
        for key in ('target_bound', 'target_commit_attempted', 'runtime_handoff_attempted', 'actual_task_token_retained',
                    'target_commit_one_use', 'runtime_handoff_one_use'):
            flag(owner, key, True)
        for key in ('retired', 'refused', 'preselection_created_display', 'preselection_launched_app',
                    'permission_input_authorized', 'physical_input_authorized', 'cleanup_authorized', 'serialized_evidence_is_authority'):
            flag(owner, key, False)
        need(owner['terminal_reason'] is None, 'GeneralApp retired handoff preselection terminal differs')
        created = integer(owner, 'preparation_created_elapsed_ms')
        deadline = integer(owner, 'preparation_deadline_elapsed_ms')
        committed = integer(owner, 'target_committed_elapsed_ms')
        need(captured <= created <= 9223372036854775807 - 90000 and deadline == created + 90000
             and created <= integer(owner, 'start_visible_observed_elapsed_ms') == visible <= journal['created_elapsed_ms']
             and journal['created_elapsed_ms'] <= committed <= handoff < deadline
             and integer(owner, 'observed_elapsed_ms') == handoff,
             'GeneralApp retired handoff preselection clock differs')
    first, last = end['runtime_handoff_initial'], end['runtime_handoff_latest']
    validate_controller(first); validate_controller(last)
    stable = ('schema', 'generation', 'scope_sha256', 'locator_sha256', 'owner_uid', 'owner_pid', 'task_id',
              'display_id', 'owned_display_id', 'component', 'start_visible_observed_elapsed_ms', 'handoff_elapsed_ms',
              'preparation_id', 'preparation_deadline_elapsed_ms', 'controller_runtime_handoff')
    need(all(first[k] == last[k] for k in stable), 'GeneralApp retired handoff pair changed')
    need(first['observed_elapsed_ms'] <= last['observed_elapsed_ms'] <= origin['observed_elapsed_ms'],
         'GeneralApp retired handoff pair clock differs')
    if 'owner_preselection' in first:
        need(first['owner_preselection'] == last['owner_preselection'], 'GeneralApp retired handoff preselection changed')

if __name__ == '__main__':
    raise SystemExit(main())
