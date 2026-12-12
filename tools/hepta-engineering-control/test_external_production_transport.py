from dataclasses import asdict, replace
from email.message import Message
from pathlib import Path
import base64
import hashlib
import json
import ssl
import subprocess
import tempfile
import unittest
from unittest import mock

from control_engineering_v2 import HmacTrustStore
from control_engineering_v2.control_plane import EngineeringError
from control_engineering_v2.external_production_transport import (
    ExternalProductionReceipt,
    HttpsJsonReceiptProvider,
    MAX_EXTERNAL_RECEIPT_BYTES,
    OpenSslPublicKeyTrustStore,
    ProductionEvidenceDecision,
    PublicKeyBinding,
    REQUIRED_EXTERNAL_ROLES,
    load_external_receipts,
    verify_external_production_bundle,
)


class ExternalProductionTransportTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_000_000_000
        self.commit = "a" * 40
        self.tree = "b" * 40
        self.target = "c" * 64
        self.keys = {
            (f"issuer-{index}", f"identity-{index}"): f"key-{index}".encode()
            for index, _ in enumerate(REQUIRED_EXTERNAL_ROLES)
        }
        self.trust = HmacTrustStore(self.keys)

    def receipts(self):
        result = {}
        for index, role in enumerate(REQUIRED_EXTERNAL_ROLES):
            value = ExternalProductionReceipt(
                role,
                f"provider-{index}",
                f"provider-instance-{index}",
                f"issuer-{index}",
                f"identity-{index}",
                self.commit,
                self.tree,
                self.target,
                f"{index + 1:064x}",
                "external_observation",
                self.now,
                self.now + 60_000_000_000,
                f"nonce-{index}",
            )
            result[role] = replace(
                value,
                signature=self.trust.sign(value, value.issuer, value.signing_identity),
            )
        return result

    def test_complete_role_separated_bundle_verifies_only_its_envelopes(self):
        decision = verify_external_production_bundle(
            self.receipts(),
            self.trust,
            expected_source_commit=self.commit,
            expected_source_tree=self.tree,
            expected_target_digest=self.target,
            now_ns=self.now + 1,
        )
        self.assertIsInstance(decision, ProductionEvidenceDecision)
        self.assertEqual(decision.verified_roles, REQUIRED_EXTERNAL_ROLES)
        self.assertTrue(decision.envelope_verified)
        for name in (
            "production_evidence_complete",
            "deployment_observed",
            "rollback_rehearsed",
            "operator_accepted",
            "typed_acceptance_verified",
            "provider_authorization_verified",
            "signing_key_independence_verified",
            "runtime_authority",
            "merge_authority",
            "activation_authority",
            "promotion_authority",
            "release_authority",
            "external_effect_authority",
        ):
            with self.subTest(name=name):
                self.assertIs(getattr(decision, name), False)

    def test_receipt_file_round_trip_preserves_the_signed_dtos(self):
        expected = self.receipts()
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "receipts.json"
            source.write_text(
                json.dumps({role: asdict(value) for role, value in expected.items()})
            )
            self.assertEqual(load_external_receipts(source), expected)

    def test_https_uses_authenticated_context_and_bounded_mock_response(self):
        expected = self.receipts()[REQUIRED_EXTERNAL_ROLES[0]]
        raw = json.dumps(asdict(expected)).encode()
        context = ssl.create_default_context()
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "application/json"
        response.read.return_value = raw
        opener = mock.Mock()
        opener.open.return_value = response
        with mock.patch(
            "control_engineering_v2.external_production_transport.build_opener",
            return_value=opener,
        ):
            provider = HttpsJsonReceiptProvider(
                "https://receipts.example/evidence",
                allowed_hosts=("receipts.example",),
                ssl_context=context,
                maximum_response_bytes=4096,
            )
        self.assertEqual(provider.fetch({"source": self.commit}), expected)
        response.read.assert_called_once_with(4097)
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(json.loads(request.data), {"source": self.commit})
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertIs(context.check_hostname, True)

    def test_receipt_json_loading_has_unique_keys_and_an_input_byte_bound(self):
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "receipts.json"
            source.write_text('{"role": {}, "role": {}}')
            with self.assertRaisesRegex(EngineeringError, "external_evidence_file"):
                load_external_receipts(source)
            source.write_bytes(b" " * (MAX_EXTERNAL_RECEIPT_BYTES + 1))
            with self.assertRaisesRegex(EngineeringError, "external_evidence_file"):
                load_external_receipts(source)

    def test_https_configuration_requires_server_authentication(self):
        context = ssl.create_default_context()
        context.check_hostname = False
        with self.assertRaisesRegex(
            EngineeringError, "external_provider_tls_authentication"
        ):
            HttpsJsonReceiptProvider(
                "https://receipts.example/evidence",
                allowed_hosts=("receipts.example",),
                ssl_context=context,
            )

    def test_openssl_ed25519_verifier_uses_frozen_public_key_bytes(self):
        if not Path("/usr/bin/openssl").is_file():
            self.skipTest("OpenSSL unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            private_key = root / "private.pem"
            public_key = root / "public.pem"
            der_key = root / "public.der"
            payload = root / "payload"
            signature = root / "signature"
            value = self.receipts()[REQUIRED_EXTERNAL_ROLES[-1]]
            payload.write_bytes(HmacTrustStore.payload(value))

            def openssl(*args):
                subprocess.run(
                    ["/usr/bin/openssl", *args],
                    check=True,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )

            openssl("genpkey", "-algorithm", "ED25519", "-out", str(private_key))
            openssl("pkey", "-in", str(private_key), "-pubout", "-out", str(public_key))
            openssl(
                "pkey",
                "-pubin",
                "-in",
                str(public_key),
                "-pubout",
                "-outform",
                "DER",
                "-out",
                str(der_key),
            )
            openssl(
                "pkeyutl",
                "-sign",
                "-inkey",
                str(private_key),
                "-rawin",
                "-in",
                str(payload),
                "-out",
                str(signature),
            )
            signed = replace(
                value, signature=base64.b64encode(signature.read_bytes()).decode()
            )
            identity = (signed.issuer, signed.signing_identity)
            trust = OpenSslPublicKeyTrustStore(
                {identity: PublicKeyBinding(str(public_key), "ed25519")}
            )
            self.assertEqual(
                trust.public_key_fingerprints[identity],
                hashlib.sha256(der_key.read_bytes()).hexdigest(),
            )
            public_key.unlink()
            self.assertTrue(trust.verify(signed, *identity, signed.signature))
            with self.assertRaisesRegex(
                RuntimeError, "external_private_key_unavailable"
            ):
                trust.sign(signed, *identity)

    def test_missing_role_fixture_and_identity_collision_fail_closed(self):
        missing = self.receipts()
        missing.pop(REQUIRED_EXTERNAL_ROLES[-1])
        with self.assertRaisesRegex(EngineeringError, "external_evidence_role_set"):
            verify_external_production_bundle(
                missing,
                self.trust,
                expected_source_commit=self.commit,
                expected_source_tree=self.tree,
                expected_target_digest=self.target,
                now_ns=self.now + 1,
            )
        fixtures = self.receipts()
        role = REQUIRED_EXTERNAL_ROLES[0]
        fixtures[role] = replace(fixtures[role], provider="mock-provider")
        with self.assertRaisesRegex(EngineeringError, "external_evidence_fixture"):
            verify_external_production_bundle(
                fixtures,
                self.trust,
                expected_source_commit=self.commit,
                expected_source_tree=self.tree,
                expected_target_digest=self.target,
                now_ns=self.now + 1,
            )
        collision = self.receipts()
        first, second = REQUIRED_EXTERNAL_ROLES[:2]
        collision[second] = replace(
            collision[second],
            provider_instance=collision[first].provider_instance,
            signing_identity=collision[first].signing_identity,
        )
        with self.assertRaisesRegex(
            EngineeringError, "external_evidence_role_collision"
        ):
            verify_external_production_bundle(
                collision,
                self.trust,
                expected_source_commit=self.commit,
                expected_source_tree=self.tree,
                expected_target_digest=self.target,
                now_ns=self.now + 1,
            )


if __name__ == "__main__":
    unittest.main()
