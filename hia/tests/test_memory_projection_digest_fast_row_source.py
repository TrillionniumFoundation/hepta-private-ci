#!/usr/bin/env python3
"""Complete source admission and negative controls for the typed row fast path."""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
ADDED_INPUTS = (
    "hia/memory_projection_digest_fast_row.py",
    "hia/memory_projection_digest_fast_row_reference.py",
    "hia/tests/test_memory_projection_digest_fast_row_source.py",
)
INPUT_LINES = "  \"hia/memory_projection_digest_fast_row.py\",\n  \"hia/memory_projection_digest_fast_row_reference.py\",\n  \"hia/tests/test_memory_projection_digest_fast_row_source.py\",\n"
ABI_BLOCK = "        fast_row_check = run_logged(\n            [sys.executable, \"-I\", \"-B\", str(HERE / \"test_memory_projection_digest_fast_row_source.py\")],\n            directory, \"complete-row-source-admission\", 60)\n        assert fast_row_check.returncode == 0, fast_row_check.stderr[-4096:]\n        fast_row_counts = re.findall(rb\"Ran ([0-9]+) tests? in \", fast_row_check.stderr)\n        assert fast_row_counts == [b\"8\"] and b\"OK\" in fast_row_check.stderr\n        report[\"complete_row_source_admission\"] = {\n            \"tests\": 8, \"native_calls\": 0, \"original_qualification_transferred\": False,\n            \"stdout\": identity(directory / \"complete-row-source-admission.stdout.log\"),\n            \"stderr\": identity(directory / \"complete-row-source-admission.stderr.log\"),\n        }\n"
MEMO_INVERSE = "    if hashlib.sha256(raw).hexdigest() != \"518a9fba052c4da847f62044b5419bd849ad42211b2bdee5a48bbb7b175b267a\":\n        inverse = module_at(\"memo_complete_row_source_inverse\", ROOT / \"hia/memory_projection_digest_fast_row.py\")\n        raw = inverse.recover(ROOT, raw)\n"
ORIGINAL_METHODS = {
  "hia/tests/test_memory_projection_digest_composition.py": [
    "test_canonical_role_source_metadata_and_unrelated_roles_reject",
    "test_every_complete_production_image_is_bound_before_inverse",
    "test_exact_composition_returns_original_189_and_all_seven_preimages",
    "test_manifest_bytes_and_historical_authority_cannot_be_rebound",
    "test_original_189_registration_remains_exact_and_idempotent",
    "test_projection_is_nonmutating_and_transfers_no_qualification",
    "test_unknown_modules_reordering_duplicates_and_profile_changes_reject",
    "test_unrelated_complete_toolchain_and_role_root_changes_reject"
  ],
  "hia/tests/test_memory_projection_digest_memo_source.py": [
    "test_all_eighteen_original_hia_functions_are_retained_exactly",
    "test_complete_ffi_postimage_is_bound_before_the_unique_inverse",
    "test_full_real_report_and_every_group_have_strict_count_admission",
    "test_full_workspace_and_original_protocol_have_separate_bounds",
    "test_profile_removal_preserves_the_whole_original_registration"
  ],
  "hia/tests/test_memory_projection_digest_source.py": [
    "test_all_seven_modified_production_files_have_exact_complete_original_inverses",
    "test_complete_author_reproduces_source_and_every_retained_sha_helper",
    "test_complete_raw_corpus_retains_populations_boundaries_and_independent_call_counts",
    "test_original_rust_oracles_all_fields_and_existing_consumer_tests_are_unchanged",
    "test_previous_188_roles_and_toolchain_are_exact_after_one_registration_inverse"
  ]
}
ORIGINAL_FILES = {
    "hia/tests/test_memory_projection_digest_source.py": "a21d633a15d169804447a8da86e5c1c443da07611380cb1649857475b50626e5",
    "hia/tests/test_memory_projection_digest_abi.py": "b8542faeba047f4bdba25da9fb46f07a57cd27221dcad45b8950a01b3abf94b8",
    "hia/tests/test_memory_projection_digest_memo_source.py": "8fc0e78ab18ba3aa6cd953b2ad9cdd952672e75029c9eb3c7b967f7b58a2efbc",
    "hia/tests/test_memory_projection_digest_composition.py": "4e9a67e7d4af11d41583b8ab96209a8f6c0b884ad95aef7b74ed3c6d343c1922",
}

def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    value = importlib.util.module_from_spec(spec)
    sys.modules[name] = value
    spec.loader.exec_module(value)
    return value

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def source_inputs(raw):
    matches = [node for node in ast.parse(raw).body if isinstance(node, ast.Assign)
               and any(isinstance(target, ast.Name) and target.id == "CURRENT_INPUTS" for target in node.targets)]
    assert len(matches) == 1
    return ast.literal_eval(matches[0].value)

class CompleteRowSourceControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert not sys.flags.optimize
        cls.inverse = module_at("complete_row_exact_inverse", ROOT / "hia/memory_projection_digest_fast_row.py")
        cls.current = (ROOT / cls.inverse.SOURCE_PATH).read_bytes()
        cls.before = cls.inverse.recover(ROOT, cls.current)
        cls.contract = json.loads((ROOT / "hia/memory_projection_digest.buffer_contract.json").read_bytes())

    def test_complete_inverse_preserves_all_other_functions_and_their_order(self):
        self.assertEqual(self.inverse.identity(self.before), self.inverse.PREDECESSOR)
        self.assertEqual(self.inverse.identity(self.current), self.inverse.CURRENT)
        old = self.inverse.functions(self.before)
        new = self.inverse.functions(self.current)
        self.assertEqual(len(old), 36)
        self.assertEqual(len(new), 45)
        self.assertEqual([name for name in new if name not in self.inverse.ADDED_FUNCTIONS], list(old))
        self.assertEqual(tuple(name for name in old if old[name] != new[name]),
                         ("projection_chunk", "projection_chunk_cached"))
        self.assertEqual(set(new) - set(old), set(self.inverse.ADDED_FUNCTIONS))

    def test_every_full_current_function_and_extent_mutation_rejects(self):
        positions = [0, len(self.current) - 1]
        positions.extend(match.start() for match in re.finditer(rb"(?m)^fn ", self.current))
        for position in positions:
            changed = bytearray(self.current); changed[position] ^= 1
            with self.subTest(position=position), self.assertRaises(ValueError):
                self.inverse.recover(ROOT, bytes(changed))
        for changed in (self.before, self.current[:-1], self.current + b"\n",
                        bytearray(self.current), memoryview(self.current), None):
            with self.subTest(kind=type(changed).__name__), self.assertRaises(ValueError):
                self.inverse.recover(ROOT, changed)

    def test_reference_author_and_both_complete_dependencies_reject_mutation(self):
        sources = (self.inverse.REFERENCE_PATH, self.inverse.MEMO_PATH, self.inverse.SHA_PATH)
        for target in sources:
            with tempfile.TemporaryDirectory(prefix="row-source-") as temporary:
                root = Path(temporary)
                for name in sources:
                    path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes((ROOT / name).read_bytes())
                path = root / target; path.write_bytes(path.read_bytes() + b"\n")
                with self.subTest(path=target), self.assertRaises(ValueError):
                    self.inverse.recover(root, self.current)

    def test_all_eighteen_existing_method_asts_are_unchanged(self):
        for path, expected_names in ORIGINAL_METHODS.items():
            current = (ROOT / path).read_text()
            before = current
            if path.endswith("_digest_source.py"):
                self.assertEqual(before.count(INPUT_LINES), 1)
                before = before.replace(INPUT_LINES, "", 1)
            if path.endswith("_digest_memo_source.py"):
                self.assertEqual(before.count(MEMO_INVERSE), 1)
                before = before.replace(MEMO_INVERSE, "", 1)
            self.assertEqual(sha(before.encode()), ORIGINAL_FILES[path])
            observed = []
            for text in (before, current):
                methods = {}
                for cls in ast.parse(text).body:
                    if not isinstance(cls, ast.ClassDef):
                        continue
                    for node in cls.body:
                        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                            methods[node.name] = ast.dump(node, include_attributes=False)
                observed.append(methods)
            self.assertEqual(observed[0], observed[1], path)
            self.assertEqual(set(observed[1]), set(expected_names), path)
        self.assertEqual(sum(len(value) for value in ORIGINAL_METHODS.values()), 18)

    def test_original_admission_files_have_exact_complete_inverses(self):
        for path, digest in ORIGINAL_FILES.items():
            text = (ROOT / path).read_text()
            if path.endswith(("_digest_source.py", "_digest_abi.py")):
                self.assertEqual(text.count(INPUT_LINES), 1)
                text = text.replace(INPUT_LINES, "", 1)
            if path.endswith("_digest_abi.py"):
                self.assertEqual(text.count(ABI_BLOCK), 1)
                text = text.replace(ABI_BLOCK, "", 1)
            if path.endswith("_digest_memo_source.py"):
                self.assertEqual(text.count(MEMO_INVERSE), 1)
                text = text.replace(MEMO_INVERSE, "", 1)
            self.assertEqual(sha(text.encode()), digest, path)

    def test_new_sources_are_bound_by_both_full_current_admissions(self):
        source = source_inputs((ROOT / "hia/tests/test_memory_projection_digest_source.py").read_bytes())
        abi = source_inputs((ROOT / "hia/tests/test_memory_projection_digest_abi.py").read_bytes())
        self.assertEqual(source, abi)
        self.assertEqual(tuple(source[-3:]), ADDED_INPUTS)
        self.assertEqual(len(source), len(set(source)))
        rows = self.contract["qualification_inputs"]
        self.assertEqual([row["path"] for row in rows], source)
        for path in ADDED_INPUTS:
            row, = [row for row in rows if row["path"] == path]
            self.assertEqual({key:row[key] for key in ("bytes","sha256","git_blob")},
                             self.inverse.identity((ROOT / path).read_bytes()))

    def test_original_raw_populations_and_standard_sha_helpers_stay_exact(self):
        for path, digest in (
            ("hia/tests/memory_projection_digest_raw.py", "ddcdc7dfe034f20d505d57884679b9468a6046e201090e47903e9d3329d564ab"),
            ("hia/tests/memory_projection_digest_memo_raw.py", "a70bfbdb703e9834767965a406c18faf654ad259fd5528e53dfa3c787d89dac3"),
        ):
            self.assertEqual(sha((ROOT / path).read_bytes()), digest)
        old, new = self.inverse.functions(self.before), self.inverse.functions(self.current)
        helpers = self.contract["retained_complete_functions"]
        self.assertEqual(len(helpers), 9)
        for name, expected in helpers.items():
            self.assertEqual(old[name], new[name], name)
            self.assertEqual({"bytes":len(new[name]), "sha256":sha(new[name])}, expected)
        for row in self.contract["frozen_unchanged_sources"]:
            self.assertEqual(self.inverse.identity((ROOT / row["path"]).read_bytes()),
                             {key:row[key] for key in ("bytes","sha256","git_blob")})

    def test_original_bounds_budgets_and_no_qualification_transfer_remain(self):
        self.assertEqual(self.contract["original_owner_population_bounds"],
                         {"heads":10000,"nodes":10000,"edges":50000})
        self.assertEqual(self.contract["maximum_source_bytes"], 1048576)
        self.assertEqual(self.contract["workspace_required_bytes"], 608)
        self.assertEqual(self.contract["raw_abi_scope"]["per_symbol_timeout_seconds"], 60)
        self.assertEqual(self.contract["owned_memo"]["per_symbol_timeout_seconds"], 60)
        self.assertEqual(self.contract["owned_memo"]["workspace"]["maximum_workspace_bytes"], 100664480)
        self.assertEqual(self.contract["owned_memo"]["expected_native_calls_per_export"], 17557)
        self.assertIs(self.contract["historical_qualification_transferred"], False)
        self.assertIs(self.contract["owned_memo"]["original_qualification_transferred"], False)
        self.assertIs(self.contract["owned_memo"]["capacity_qualified"], False)

if __name__ == "__main__":
    unittest.main()
