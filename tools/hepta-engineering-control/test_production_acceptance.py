from contextlib import redirect_stdout
from dataclasses import asdict, replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from control_engineering_v2.evidence import HmacTrustStore
from control_engineering_v2.external_production_transport import (
    ExternalProductionReceipt,
    REQUIRED_EXTERNAL_ROLES,
)
from control_engineering_v2.production_acceptance import _load_bindings, main


class ProductionAcceptanceCliTests(unittest.TestCase):
    def binding(self, **changes):
        return {
            "issuer": "issuer",
            "signingIdentity": "identity",
            "publicKeyPath": "public.pem",
            "algorithm": "ed25519",
            **changes,
        }

    def test_key_manifest_is_bounded_unique_and_relative_to_its_location(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "keys.json"
            path.write_text(json.dumps([self.binding()]), encoding="utf-8")
            bindings = _load_bindings(path)
            self.assertEqual(
                bindings[("issuer", "identity")].public_key_path,
                str(root / "public.pem"),
            )
            path.write_text(
                json.dumps([self.binding(), self.binding()]), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate public key identity"):
                _load_bindings(path)
            path.write_text('[{"issuer":"issuer","issuer":"other"}]', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                _load_bindings(path)
            path.write_bytes(b" " * (1_048_576 + 1))
            with self.assertRaisesRegex(ValueError, "manifest size"):
                _load_bindings(path)

    def args(self, root):
        return [
            "--receipts",
            str(root / "receipts.json"),
            "--public-keys",
            str(root / "keys.json"),
            "--source-commit",
            "a" * 40,
            "--source-tree",
            "b" * 40,
            "--target-digest",
            "c" * 64,
            "--now-ns",
            "1000000001",
            "--output",
            str(root / "decision.json"),
        ]

    def test_existing_output_is_preserved_before_reading_any_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            output = root / "decision.json"
            output.write_text("retain original report\n", encoding="utf-8")
            with (
                patch(
                    "control_engineering_v2.production_acceptance.OpenSslPublicKeyTrustStore"
                ) as trust,
                redirect_stdout(io.StringIO()),
            ):
                result = main(self.args(root))
            self.assertEqual(result, 1)
            trust.assert_not_called()
            self.assertEqual(output.read_text(), "retain original report\n")

    def test_real_envelopes_pass_without_becoming_typed_production_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            keys = {
                (f"issuer-{i}", f"identity-{i}"): f"local-key-{i}".encode()
                for i, _ in enumerate(REQUIRED_EXTERNAL_ROLES)
            }
            trust = HmacTrustStore(keys)
            receipts = {}
            bindings = []
            for i, role in enumerate(REQUIRED_EXTERNAL_ROLES):
                receipt = ExternalProductionReceipt(
                    role,
                    f"provider-{i}",
                    f"provider-instance-{i}",
                    f"issuer-{i}",
                    f"identity-{i}",
                    "a" * 40,
                    "b" * 40,
                    "c" * 64,
                    f"{i + 1:064x}",
                    "external_observation",
                    1_000_000_000,
                    61_000_000_000,
                    f"nonce-{i}",
                )
                receipt = replace(
                    receipt,
                    signature=trust.sign(
                        receipt, receipt.issuer, receipt.signing_identity
                    ),
                )
                receipts[role] = asdict(receipt)
                bindings.append(
                    self.binding(
                        issuer=receipt.issuer, signingIdentity=receipt.signing_identity
                    )
                )
            (root / "receipts.json").write_text(json.dumps(receipts), encoding="utf-8")
            (root / "keys.json").write_text(json.dumps(bindings), encoding="utf-8")
            # Only the PEM trust-store constructor is replaced. Parsing and
            # HMAC envelope verification exercise the actual CLI/transport.
            with patch(
                "control_engineering_v2.production_acceptance.OpenSslPublicKeyTrustStore",
                return_value=trust,
            ):
                result = main(self.args(root))
            self.assertEqual(result, 0)
            value = json.loads((root / "decision.json").read_text())
            self.assertEqual(
                value["verificationScope"], "external_receipt_envelopes_only"
            )
            self.assertFalse(value["typedAcceptancePerformed"])
            decision = value["decision"]
            self.assertTrue(decision["envelope_verified"])
            self.assertFalse(decision["typed_acceptance_verified"])
            self.assertEqual(
                {
                    key: decision[key]
                    for key in (
                        "production_evidence_complete",
                        "deployment_observed",
                        "rollback_rehearsed",
                        "operator_accepted",
                    )
                },
                {
                    "production_evidence_complete": False,
                    "deployment_observed": False,
                    "rollback_rehearsed": False,
                    "operator_accepted": False,
                },
            )


if __name__ == "__main__":
    unittest.main()
