#!/usr/bin/env python3
"""Prepare a concrete same-key 032-to-034 upgrade binding without phone I/O.

The final installer must already contain the completed recovery's actual pins.
Its check-only mode performs the full independent HOST verification afterwards.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import types

TASK = Path('/home/qq/hepta-razr-7981e29f-unified034-r1')
RELEASE = TASK / 'release568766034-r1'
INSTALLER = TASK / 'installer-final-r1/install_hcsn_candidate034_functional_final_r1.py'
SOURCE_DELTA = TASK / 'installer-final-r1/SOURCE-DELTA.json'
PARENT = Path('/home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/INSTALL-BINDING.json')
PARENT_SHA = '30ae175c2d23526e17a5177bb4cbc80106b1e7df0d65f886ee310da97b6c19fd'
SIGNING_SHA = '1ee04a97e026bf70bee2675ea91005e09f4801decc9332f96b823de8836c72a4'
SIGNED_RESULT_SHA = '29526aaff5059de64a64b4dabd487d5cf0af0c42e6591144bbea8185632ed796'


def need(ok, why):
    if not ok:
        raise RuntimeError(why)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installer-sha256', required=True)
    parser.add_argument('--source-delta-sha256', required=True)
    args = parser.parse_args()
    need(sys.flags.isolated and sys.dont_write_bytecode and not sys.flags.optimize, 'python3 -I -B required')
    raw = INSTALLER.read_bytes()
    need(INSTALLER.resolve() == INSTALLER and hashlib.sha256(raw).hexdigest() == args.installer_sha256,
         'exact reviewed final034 installer source')
    api = types.ModuleType('hepta034_final_installer_binding')
    api.__file__ = str(INSTALLER)
    exec(compile(raw, str(INSTALLER), 'exec'), api.__dict__)
    delta_raw = api.read(SOURCE_DELTA)
    need(api.digest(delta_raw) == args.source_delta_sha256, 'reviewed installer source delta')
    delta = api.decode(delta_raw)
    need(delta['passed'] is True and delta['phone_operations'] == 0
         and delta['candidate_source'] == api.reference(INSTALLER)
         and delta['actual_parent_source_sha256'] == api.PARENT_INSTALLER_SHA,
         'actual final032 installer lineage')
    parent_raw = api.read(PARENT)
    need(api.digest(parent_raw) == PARENT_SHA, 'actual installed032 binding')
    parent = api.decode(parent_raw)
    signing_pin = api.reference(RELEASE / 'SIGNING-INPUT.json')
    signed_pin = api.reference(RELEASE / 'sign-r1/RESULT.json')
    need(signing_pin['sha256'] == SIGNING_SHA and signed_pin['sha256'] == SIGNED_RESULT_SHA,
         'actual034 same-key signing records')
    signing = api.decode(api.pinned(signing_pin))
    signed = api.decode(api.pinned(signed_pin))
    recovery = delta['recovery_binding']
    need(recovery['verifier'] == api.RECOVERY_VERIFIER and recovery['archive'] == api.RECOVERY_PROOF
         and recovery['schema'] == api.RECOVERY_SCHEMA, 'final recovery references frozen in installer')
    recovered = api.decode(api.pinned(api.RECOVERY_PROOF))
    api.pinned(api.RECOVERY_VERIFIER)
    need(recovered.get('passed') is True and recovered.get('cleanup_known') is True
         and recovered.get('resources_released') is True and recovered.get('journal_retired') is True,
         'actual completed original032 recovery')
    binding = copy.deepcopy(parent)
    binding.update(schema=api.UPGRADE_SCHEMA, installer=api.reference(INSTALLER),
                   parent_install_binding=api.PARENT_INSTALL_BINDING,
                   parent_install_result=api.PARENT_INSTALL_RESULT,
                   signature_input=signing_pin, signature_result=signed_pin,
                   signed_apk=signed['actual_signed_apk'],
                   build_result=signing['evidence']['actual034_build'], evidence=signing['evidence'],
                   functional_successor_gate=api.FUNCTIONAL_GATE,
                   original_owner_recovery=api.RECOVERY_PROOF, recovery_verifier=api.RECOVERY_VERIFIER)
    need(set(binding) == api.UPGRADE_KEYS and binding['runtime_config'] == api.RUNTIME_SNAPSHOT,
         'complete original guard/runtime binding')
    for key in ('dependencies', 'tools', 'serial', 'boot_id', 'transport', 'certificate_sha256',
                'runtime_config', 'accessibility_binding_gate', 'accessibility_restoration'):
        need(binding[key] == parent[key], 'original installed032 input preserved: ' + key)
    need(api.read(INSTALLER) == raw and api.read(PARENT) == parent_raw, 'inputs unchanged')
    binding_ref = api.write_new(RELEASE / 'INSTALL-BINDING.json', binding)
    result = {'schema': 'hepta.034.install-binding-preparation.v1', 'passed': True,
              'binding': binding_ref, 'installer': binding['installer'],
              'source_delta': api.reference(SOURCE_DELTA), 'parent_binding': api.PARENT_INSTALL_BINDING,
              'parent_result': api.PARENT_INSTALL_RESULT, 'recovery_archive': api.RECOVERY_PROOF,
              'recovery_verifier': api.RECOVERY_VERIFIER, 'signed_apk': binding['signed_apk'],
              'phone_operations': 0, 'installed': False, 'full_host_check_only_required': True,
              'fresh_phone_preflight_required': True}
    result_ref = api.write_new(RELEASE / 'INSTALL-BINDING-PREPARATION.json', result)
    print(json.dumps({'result': result_ref, **result}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
