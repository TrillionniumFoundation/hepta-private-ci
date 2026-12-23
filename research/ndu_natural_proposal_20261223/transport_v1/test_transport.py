"""Standard-library contract tests only; no model/provider/receipt execution."""
import ast
import base64
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

import bank_archive as bank
import build_cloud_candidate as builder
import cloud_contract as contract
import proposal_binding as binding
from zip_volumes import canonical

HERE = Path(__file__).resolve().parent
NUMERICAL = (HERE.parent/'NUMERICAL_QUALIFICATION_PROTOCOL.json').read_bytes()
ENVIRONMENT = json.loads((HERE/'test_fixture_environment.json').read_bytes())


def config(mode='qualify-only'):
    return dict(schema='natural-proposal-private600-execution-v1', owning_task='synthetic-only',
        mode=mode, arm='phase_trainable', cooperative_seconds=576,
        resource_profile=contract.PROFILE, resource_contract_sha256=contract.CONTRACT_SHA,
        input_manifest_sha256='1'*64, bank_input=dict(contract.BANK_INPUT),
        core_manifest_sha256='2'*64, environment=copy.deepcopy(ENVIRONMENT),
        expected_initial_sha256=contract.INITIAL_SHA, expected_base_sha256=contract.BASE_SHA,
        proposal_source_manifest_sha256='3'*64,
        proposal_protocol_sha256=contract.PARENT_PROTOCOL_SHA,
        numerical_protocol_sha256=contract.NUMERICAL_PROTOCOL_SHA,
        independent_reader_manifest_sha256='4'*64,
        loss_qualification_input=None if mode == 'qualify-only' else dict(
            name='loss-qualification.json', bytes=1, sha256='5'*64))


def synthetic_admission(c):
    return dict(schema='natural-proposal-loss-admission-v1', passed=True, mode='qualify-only',
        proposal_source_manifest_sha256=c['proposal_source_manifest_sha256'],
        numerical_protocol_sha256=c['numerical_protocol_sha256'],
        core_snapshot_sha256=contract.CORE_SNAPSHOT_SHA,
        core_manifest_sha256=c['core_manifest_sha256'],
        environment_identity_sha256=contract.ENVIRONMENT_SHA,
        bank_manifest_sha256=bank.BANK_SHA, initial_checkpoint_sha256=contract.INITIAL_SHA,
        original_archive=dict(bytes=12345, sha256='6'*64),
        independent_audit=dict(bytes=1234, sha256='7'*64,
            source_manifest_sha256=c['independent_reader_manifest_sha256']),
        complete_collection=dict(passed=True, full_original_files=30,
            two_durable_copies_verified=True, original_logs_retained=True),
        optimizer_updates=0, evaluation_payload_reads=0,
        qualified_case_counts=binding.qualification_counts(json.loads(NUMERICAL)),
        science_replayed_by_auditor=False)


def bind_synthetic(c, value):
    raw = canonical(value)
    c['loss_qualification_input'] = dict(name='loss-qualification.json', **binding.identity(raw))
    return raw


class ContractTests(unittest.TestCase):
    def test_exact_qualification_mode(self):
        c = config()
        contract.validate_config(c)
        self.assertEqual(contract.private_input_rows(c), [contract.BANK_INPUT])

    def test_old_contract_and_modes_rejected(self):
        for key, value in [('schema', 'natural-private600-execution-v2'),
                           ('mode', 'train'), ('mode', 'pilot'), ('arm', 'plain')]:
            c = config(); c[key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                contract.validate_config(c)

    def test_qualification_cannot_claim_prior_loss_receipt(self):
        c = config(); c['loss_qualification_input'] = config('capability-train')['loss_qualification_input']
        with self.assertRaises(ValueError):
            contract.validate_config(c)

    def test_training_requires_bounded_exact_receipt(self):
        for value in (None, {}, dict(name='loss-qualification.json', bytes=16385, sha256='a'*64),
                      dict(name='loss-qualification.json', bytes=True, sha256='a'*64)):
            c = config('capability-train'); c['loss_qualification_input'] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                contract.validate_config(c)

    def test_no_environment_or_initial_substitution(self):
        c = config(); c['environment']['packages']['numpy'] = '0.0'
        with self.assertRaises(ValueError):
            contract.validate_config(c)
        c = config(); c['expected_initial_sha256'] = 'a'*64
        with self.assertRaises(ValueError):
            contract.validate_config(c)

    def test_synthetic_complete_external_admission(self):
        c = config('capability-train'); value = synthetic_admission(c)
        raw = bind_synthetic(c, value)
        self.assertEqual(binding.verify_loss_admission(raw, c, NUMERICAL), value)
        self.assertEqual([r['name'] for r in contract.private_input_rows(c)],
                         ['loss-qualification.json', 'natural-bank.zip'])

    def test_original_receipt_hash_cannot_change(self):
        c = config('capability-train'); raw = bind_synthetic(c, synthetic_admission(c))
        with self.assertRaises(ValueError):
            binding.verify_loss_admission(raw+b' ', c, NUMERICAL)

    def test_rebound_wrong_source_and_audit_rejected(self):
        for key in ('proposal_source_manifest_sha256', 'numerical_protocol_sha256',
                    'core_snapshot_sha256', 'core_manifest_sha256', 'environment_identity_sha256',
                    'bank_manifest_sha256', 'initial_checkpoint_sha256'):
            c = config('capability-train'); value = synthetic_admission(c); value[key] = 'a'*64
            raw = bind_synthetic(c, value)
            with self.subTest(key=key), self.assertRaises(ValueError):
                binding.verify_loss_admission(raw, c, NUMERICAL)
        c = config('capability-train'); value = synthetic_admission(c)
        value['independent_audit']['source_manifest_sha256'] = 'a'*64
        with self.assertRaises(ValueError):
            binding.verify_loss_admission(bind_synthetic(c, value), c, NUMERICAL)

    def test_incomplete_collection_is_not_admission(self):
        for key, bad in [('passed', False), ('two_durable_copies_verified', False),
                         ('original_logs_retained', False), ('full_original_files', 29)]:
            c = config('capability-train'); value = synthetic_admission(c)
            value['complete_collection'][key] = bad
            with self.subTest(key=key), self.assertRaises(ValueError):
                binding.verify_loss_admission(bind_synthetic(c, value), c, NUMERICAL)

    def test_count_update_eval_and_boolean_alias_rejected(self):
        for mutate in (
                lambda v: v.update(optimizer_updates=1),
                lambda v: v.update(evaluation_payload_reads=True),
                lambda v: v.update(science_replayed_by_auditor=True),
                lambda v: v['qualified_case_counts'].update(finite_difference_objectives=31),
                lambda v: v['qualified_case_counts'].update(adam_active_coordinates=True)):
            c = config('capability-train'); value = synthetic_admission(c); mutate(value)
            with self.assertRaises(ValueError):
                binding.verify_loss_admission(bind_synthetic(c, value), c, NUMERICAL)

    def test_resource_guard_only_declared_input_expansion(self):
        old_path = HERE.parent.parent/'ndu_natural_phase_20261223/transport_v2/cloud_contract.py'
        original, new = old_path.read_text(), (HERE/'cloud_contract.py').read_text()
        def node(text, name):
            return next(x for x in ast.parse(text).body if isinstance(x, ast.FunctionDef) and x.name == name)
        for name in ('resource_guard', 'import_environment', 'provider_log_sizes'):
            function = ast.get_source_segment(new, node(new, name))
            function = function.replace("private_input_rows(config)", "[config['bank_input']]")
            function = function.replace("sum(row['bytes'] for row in [config['bank_input']])", "config['bank_input']['bytes']")
            function = function.replace("[row['name'] for row in [config['bank_input']]]", "['natural-bank.zip']")
            self.assertEqual(ast.dump(node(original, name)), ast.dump(node(function, name)))

    def test_exact_inherited_byte_and_volume_helpers(self):
        for name, expected in (
                ('bank_archive.py', '1a57f9e92748132f3cd0a934d4e05cdcdc8bf44b30a0aa96e2da1231a0e92363'),
                ('zip_volumes.py', '0e4f2d9ed88ebe7882de0ace51929a3152ed50fb21c0cc4ff9b25f94aa71adad')):
            self.assertEqual(hashlib.sha256((HERE/name).read_bytes()).hexdigest(), expected)

    def test_entry_roundtrip_without_execution(self):
        payload = canonical(dict(schema='synthetic-not-executable', files={}, config={}))
        source = builder.entry(zlib.compress(payload, 9))
        values = {n.targets[0].id: ast.literal_eval(n.value) for n in ast.parse(source).body
                  if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)
                  and n.targets[0].id in ('BLOB', 'BLOB_SHA')}
        packed = base64.b64decode(values['BLOB'], validate=True)
        self.assertEqual(hashlib.sha256(packed).hexdigest(), values['BLOB_SHA'])
        self.assertEqual(zlib.decompress(packed), payload)

    def test_public_source_read_keeps_private_reader_separate(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/'public.py'; p.write_bytes(b'# synthetic public source\n'); p.chmod(0o644)
            self.assertEqual(builder.source_read(p, 256), p.read_bytes())
            with self.assertRaises(ValueError):
                builder.source_read(p, 1)
            q = Path(root)/'link.py'; q.symlink_to(p)
            with self.assertRaises(ValueError):
                builder.source_read(q, 256)
            with self.assertRaises(ValueError):
                bank.read(p, 256)

    def test_private_snapshot_detects_mutation(self):
        with tempfile.TemporaryDirectory() as root:
            p = Path(root)/'natural-bank.zip'; p.write_bytes(b'synthetic bytes')
            p.chmod(0o600)
            c = config(); c['bank_input'] = dict(name=p.name, **binding.identity(p.read_bytes()))
            observed = {}; binding.private_input_snapshot(root, c, observed)
            p.write_bytes(b'changed bytes')
            with self.assertRaises(ValueError):
                binding.private_input_snapshot(root, c, {})

    def test_no_ML_or_provider_import(self):
        self.assertFalse({'numpy', 'torch', 'scipy', 'mpmath'} & set(sys.modules))


if __name__ == '__main__':
    unittest.main()
