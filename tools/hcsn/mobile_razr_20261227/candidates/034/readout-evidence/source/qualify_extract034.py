#!/usr/bin/env python3
"""Actual historical B1 regression and actual signed034 payload qualification.

No new device execution, new labels, fitting, or permission to deploy follows
from this HOST-only result. Negative cases modify only in-memory test copies.
"""
import copy
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_actual034 as a

B1_SHA = '11122f4b8d24ad8348dbae1c72a62163c55a3a9a72057b2f5923b930808eb0d6'
B1 = Path('/home/qq/hepta-razr-daf91a-20261231/release022/controller568766027-r1/runtime/controller/sessions/notes027-npu029-b1/entry-1798802067394922274-capture')


def main():
    out = HERE / 'qualification-r1'
    out.mkdir(exist_ok=False)
    report = {'schema': 'hepta.actual034.readout-extractor-host-qualification.v1',
              'passed': False, 'checks': [], 'actual034_episodes_extracted': 0,
              'phone_operations': 0, 'fitting_executed': False,
              'weights_written': False, 'source_authority_extended': False,
              'new_hardware_measurement': False}
    try:
        canonical = a.load_pinned_module(HERE / 'extract_leased316_b1.py', a.BASE_SHA,
                                         'hepta_actual_b1_canonical_regression')
        published_raw = a.read(HERE / 'ACTUAL-B1-EPISODE.json', B1_SHA)
        published = a.strict(published_raw)
        report['checks'].append({'name': 'canonical_source_and_published_actual_B1_bytes', 'passed': True})
        original = a.directory_originals(canonical, B1)
        for row in published['candidates']:
            r = row['source']
            a.need(original.index[r['archive_member']]['sha256'] == r['sha256']
                   and original.index[r['archive_member']]['bytes'] == r['bytes'],
                   'ORIGINAL_WORKFLOW_MATCHES_PUBLISHED_B1')
        payload = a.DRIVER.parent.parent / 'deps/htp316'
        head = a.read(payload / 'phone-readout-edited.f32le', a.HEAD_SHA)
        stem = a.read(payload / 'leased-stem-java-f64.bin', a.STEM_SHA)
        a.need(len(head) == 7952 and len(stem) == 151768, 'ACTUAL_PAYLOAD_LENGTH')
        weights = struct.unpack('<1988f', head)
        old_rows, old_effects = canonical.extract(original, weights)
        a.need(old_rows == published['candidates'] and old_effects == published['independent_effects'],
               'CANONICAL_B1_ROWS_EFFECTS_EQUAL_PUBLISHED')
        report['checks'].append({'name': 'actual_B1_raw_dispatch_effect_owner_joins_and_336_F32_bits',
                                 'passed': True, 'rows': 12, 'positive_coordinates': 4,
                                 'unknown_coordinates': 332})
        native, native_index = canonical.native_audit(original)
        report['checks'].append({'name': 'actual_B1_original_195_JNI_receipts', 'passed': True,
                                 'native_audit': native})
        identity = {name: getattr(canonical, name) for name in
                    ('TASK', 'WORKFLOW', 'MODEL_RUN', 'RUNTIME', 'WORKER', 'OWNER', 'GENERATION',
                     'TARGET', 'AUTHORIZATION', 'APK', 'BINDING_SHA', 'PREFIX', 'WORKFLOW_MEMBER')}
        identity.update(SCOPED_DISPLAY=1044, SCOPED_ANDROID_TASK=3869,
                        SCOPED_PID=12734, SCOPED_TID=8016,
                        SCOPED_DEADLINE=897514384, SCOPED_TARGET_UID=1010490)
        adapted, audit = a.scoped_core(HERE / 'extract_leased316_b1.py', identity)
        new_rows, new_effects = adapted.extract(original, weights)
        new_native, new_index = adapted.native_audit(original)
        a.need(new_rows == old_rows and new_effects == old_effects
               and new_native == native and new_index == native_index,
               'IDENTITY_ADAPTER_PRESERVES_ALL_B1_EXTRACTION')
        report['checks'].append({'name': 'exact_nine_identity_sites_and_all_B1_outputs_equal',
                                 'passed': True, 'source_audit': audit})
        contract = a.load_pinned_module(a.CONTRACT, a.CONTRACT_SHA,
                                        'hepta_actual034_qualification_training_contract')
        summary = contract.validate_episode(published_raw)
        a.need(summary['positive_coordinates'] == 4 and summary['unknown_coordinates'] == 332,
               'ACTUAL_B1_CONTRACT_COUNTS')
        generic = copy.deepcopy(published)
        generic['schema'] = 'hepta.phone.effect-labelled-episode.v1'
        a.need(contract.validate_episode(a.encoded(generic)) == summary, 'GENERIC_SCHEMA_NO_LABEL_CHANGE')
        report['checks'].append({'name': 'existing_training_contract_actual_B1_and_generic_schema',
                                 'passed': True, 'source_authority_extended': False})
        with zipfile.ZipFile(a.APK) as apk:
            names = ('assets/hcsn/leased-stem/leased-stem-java-f64.bin',
                     'assets/hcsn/leased-stem/phone-readout-edited.f32le')
            a.need(apk.read(names[0]) == stem and apk.read(names[1]) == head,
                   'ACTUAL_SIGNED034_MODEL_BYTES')
            matching_jni = [name for name in apk.namelist()
                            if name.startswith('lib/arm64-v8a/') and
                            apk.getinfo(name).file_size == 229560 and a.sha(apk.read(name)) == a.JNI_SHA]
            a.need(len(matching_jni) == 1, 'ACTUAL_SIGNED034_JNI_BYTES')
            apk_evidence = [{'entry': name, 'bytes': len(apk.read(name)),
                             'sha256': a.sha(apk.read(name))} for name in names + tuple(matching_jni)]
        with a.APK.open('rb') as stream:
            apk_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
        a.need(apk_sha == a.APK_SHA, 'SIGNED034_APK_SHA')
        report['checks'].append({'name': 'actual_signed034_stem_head_JNI_match_B1', 'passed': True,
                                 'apk_sha256': apk_sha, 'entries': apk_evidence})
        negative = copy.deepcopy(original)
        workflow = negative.json[adapted.WORKFLOW_MEMBER]
        events = workflow['hcsn_policy']['owned_state_trace']['events']
        committed = next(e for e in events if e['kind'] == 'verified_effect_commit')
        committed['fact'] = 0
        try:
            adapted.extract(negative, weights)
        except ValueError as error:
            a.need(str(error) == 'same positive original state commit', 'EXPECTED_NEGATIVE_REFUSAL')
            report['checks'].append({'name': 'negative_in_memory_nonpositive_commit_refused',
                                     'passed': True, 'refusal': str(error)})
        else:
            raise ValueError('NONPOSITIVE_COMMIT_ACCEPTED')
        changed_identity = dict(identity, SCOPED_DISPLAY=1045)
        changed, _ = a.scoped_core(HERE / 'extract_leased316_b1.py', changed_identity)
        try:
            changed.extract(original, weights)
        except ValueError as error:
            a.need(str(error) == 'same historical scope: display_id', 'EXPECTED_IDENTITY_REFUSAL')
            report['checks'].append({'name': 'negative_wrong_new_episode_display_refused',
                                     'passed': True, 'refusal': str(error)})
        else:
            raise ValueError('WRONG_IDENTITY_ACCEPTED')
        a.READONLY_REPLAY = True
        try:
            a.readonly_audit('subprocess.Popen', ())
        except ValueError as error:
            a.need(str(error) == 'HOST_REPLAY_FORBIDS_PROCESS_NETWORK_OR_MUTATION', 'EXPECTED_IO_REFUSAL')
        else:
            raise ValueError('PROCESS_ALLOWED_DURING_PURE_REPLAY')
        finally:
            a.READONLY_REPLAY = False
        report['checks'].append({'name': 'pure_replay_process_dispatch_guard', 'passed': True,
                                 'actual_process_dispatched': False})
        report.update(passed=True, checks_passed=len(report['checks']),
                      sources=[a.ref(Path(__file__)), a.ref(HERE / 'extract_actual034.py'),
                               a.ref(HERE / 'extract_leased316_b1.py'),
                               a.ref(HERE / 'ACTUAL-B1-EPISODE.json'), a.ref(a.CONTRACT)],
                      actual_B1_failure_preserved=a.strict(a.read(B1 / 'RESULT.json'))['passed'] is False,
                      actual034_consumer_replay_tested=False,
                      pending='Actual independent N1/N2 completed captures are required; no episode is invented.')
    except (ValueError, KeyError, TypeError, AttributeError, RuntimeError, OSError) as error:
        report.update(passed=False, error=type(error).__name__ + ': ' + str(error))
    (out / 'RESULT.json').write_bytes(a.encoded(report))
    print(json.dumps({'passed': report['passed'], 'checks_passed': report.get('checks_passed'),
                      'result': a.ref(out / 'RESULT.json'), 'phone_operations': 0}))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
