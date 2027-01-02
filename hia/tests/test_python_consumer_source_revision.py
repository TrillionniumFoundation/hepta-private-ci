"""Exercise the exact Python route after the reviewed Gaussian cfg change."""

import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
import python_consumer_manifest as PYTHON

CONTRACT = ROOT / PYTHON.CONTRACT
ROLES = ROOT / "hia/joint_module_roles.json"


class PythonConsumerSourceRevisionTests(unittest.TestCase):
    def test_current_python_route_reports_actual_source_identities(self):
        row, = [item for item in json.loads(ROLES.read_bytes())["modules"]
                if item["module"] == PYTHON.MODULE]
        owner, sources = PYTHON.python_consumer(ROOT, row)
        document = json.loads(CONTRACT.read_bytes())
        expected = {PYTHON.CONTRACT: hashlib.sha256(CONTRACT.read_bytes()).hexdigest()}
        expected.update({binding["path"]: hashlib.sha256(
            (ROOT / binding["path"]).read_bytes()).hexdigest()
            for binding in document["current_sources"]})
        self.assertEqual(sources, expected)
        self.assertEqual(owner, {
            **PYTHON.CONSUMER, "modules": [PYTHON.MODULE], "runtime": "python3",
            "qualification_gate": "test_external_system_manifest_encoding_abi.py",
            "production_artifact_selection": "separate exact-artifact admission",
            "whole_manifest_validation_complete": False,
        })
        self.assertFalse(document["source_origin"]["historical_qualification_transferred"])
        for field in ("current_locked_package_admitted", "namespaced_symbol_executed",
                      "public_owner_qualified", "formal_raw_abi_gate_passed",
                      "whole_product_qualified"):
            self.assertIs(document["qualification"]["status"][field], False)

    def test_source_tamper_and_previous_descriptor_remain_rejected(self):
        row, = [item for item in json.loads(ROLES.read_bytes())["modules"]
                if item["module"] == PYTHON.MODULE]
        original = json.loads(CONTRACT.read_bytes())
        revisions = original["source_origin"]["reviewed_source_revisions"]
        before = {item["path"]: (ROOT / item["path"]).read_bytes() for item in revisions}
        self.assertEqual(len(original["current_sources"]), 54)
        with tempfile.TemporaryDirectory(prefix="python-cfg-source-") as directory:
            repo = Path(directory)
            for binding in original["current_sources"]:
                destination = repo / binding["path"]
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / binding["path"], destination)
            contract = repo / PYTHON.CONTRACT
            contract.parent.mkdir(parents=True, exist_ok=True)
            for revision in revisions:
                path = revision["path"]
                original_source = before[path]
                target = repo / path
                for kind in ("append", "truncate", "previous-descriptor", "missing"):
                    with self.subTest(path=path, kind=kind):
                        target.write_bytes(original_source)
                        document = copy.deepcopy(original)
                        if kind == "append":
                            target.write_bytes(original_source + b"\n")
                        elif kind == "truncate":
                            target.write_bytes(original_source[:-1])
                        elif kind == "previous-descriptor":
                            binding, = [entry for entry in document["current_sources"]
                                        if entry["path"] == path]
                            binding.update(revision["previous_identity"])
                        else:
                            target.unlink()
                        contract.write_text(json.dumps(document, indent=2) + "\n")
                        with self.assertRaises((ValueError, FileNotFoundError)):
                            PYTHON.python_consumer(repo, row)
                target.write_bytes(original_source)
            contract.write_bytes(CONTRACT.read_bytes())
            self.assertEqual(PYTHON.python_consumer(repo, row),
                             PYTHON.python_consumer(ROOT, row))
        self.assertEqual({path: (ROOT / path).read_bytes() for path in before}, before)


if __name__ == "__main__":
    unittest.main()
