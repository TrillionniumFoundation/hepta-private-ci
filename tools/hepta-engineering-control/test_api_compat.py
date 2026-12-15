import json
from pathlib import Path
import tempfile
import unittest

import control_engineering_v2
from control_engineering_v2.api_compat import verify_public_api


class PublicApiCompatibilityTests(unittest.TestCase):
    def test_selected_public_api_resolves_and_supports_an_additive_contract(self):
        exports = control_engineering_v2.__all__
        contract = {
            "schema": "hepta.control-engineering-public-api.v1",
            "module": "control.engineering",
            "requiredExports": exports,
            "forbiddenExports": [],
            "allowAdditionalExports": False,
        }
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            path.write_text(json.dumps(contract), encoding="utf-8")
            exact = verify_public_api(path)
            self.assertTrue(exact["compatible"])
            self.assertEqual(exact["observedExports"], len(exports))
            contract["requiredExports"] = exports[:1]
            contract["allowAdditionalExports"] = True
            path.write_text(json.dumps(contract), encoding="utf-8")
            additive = verify_public_api(path)
            self.assertEqual(additive["additionalExports"], sorted(exports[1:]))
            self.assertFalse(additive["authorityGranted"])

    def test_contract_failures_are_reported_against_the_selected_real_package(self):
        exports = control_engineering_v2.__all__
        cases = [
            (["ThisExportDoesNotExist"], [], True, "public_api_missing"),
            (exports, exports[:1], True, "public_api_forbidden"),
            (exports[:1], [], False, "public_api_additional"),
            (exports[:1], [], "true", "public_api_additional"),
        ]
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "contract.json"
            for required, forbidden, allow_additional, error in cases:
                with self.subTest(error=error, allow_additional=allow_additional):
                    path.write_text(
                        json.dumps(
                            {
                                "schema": "hepta.control-engineering-public-api.v1",
                                "module": "control.engineering",
                                "requiredExports": required,
                                "forbiddenExports": forbidden,
                                "allowAdditionalExports": allow_additional,
                            }
                        ),
                        encoding="utf-8",
                    )
                    with self.assertRaisesRegex(ValueError, error):
                        verify_public_api(path)


if __name__ == "__main__":
    unittest.main()
