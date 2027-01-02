#!/usr/bin/env python3
"""Source-only admission for the complete Memory projection digest candidate."""

import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
MODULE = "memory_projection_digest"
CONTRACT_PATH = ROOT / "hia/memory_projection_digest.buffer_contract.json"

SOURCE_BASE = "33b63dd09444742fa2329df2c0ab58c54d8f0bc5"

ORIGINAL_INVERSE_IDENTITIES = {
  "codex-rs/hepta-memory/src/cognitive_kg_store.rs": {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "bytes": 53037,
    "sha256": "aa5acdc0722dc1228a6a7d30d7d25e4649ea23a633e058039a7121b710212b6e",
    "git_blob": "044cbf45d69de5a73b40c7c73b9872d6b389d916"
  },
  "codex-rs/hepta-memory/src/cognitive_store.rs": {
    "path": "codex-rs/hepta-memory/src/cognitive_store.rs",
    "bytes": 75605,
    "sha256": "13ea489fc3e401f689b865087a0d103c1c881f69086f43ce35602220a8956f2d",
    "git_blob": "6b6aae13c98d6939f13066caafcf8c17c12fbfb7"
  },
  "codex-rs/hepta-memory/src/lib.rs": {
    "path": "codex-rs/hepta-memory/src/lib.rs",
    "bytes": 26382,
    "sha256": "7e97f205aea7dae4d813750a65a15b376428d5129865786691aa2f0a508c6f37",
    "git_blob": "803422a9299c48d42fe2da8f01a4d5486edcebcf"
  },
  "codex-rs/hepta-memory/Cargo.toml": {
    "path": "codex-rs/hepta-memory/Cargo.toml",
    "bytes": 2861,
    "sha256": "d0b8ee236835c5db23750f69e52d4ff0a0528931bb2edb334ca149835112716e",
    "git_blob": "067ad54b991d8737466385f8d2463d251a1e9489"
  },
  "codex-rs/utils/hia-native/Cargo.toml": {
    "path": "codex-rs/utils/hia-native/Cargo.toml",
    "bytes": 5908,
    "sha256": "04fcc0a9d9c896b8b26176ed605feb4c32568bf28bd920ffef774dee10ffa52c",
    "git_blob": "8215f9029da483065432615ad6a0c74ae9507fe0"
  },
  "codex-rs/utils/hia-native/build.rs": {
    "path": "codex-rs/utils/hia-native/build.rs",
    "bytes": 18348,
    "sha256": "05d26c3061acc5b83f743f90b3256669d4032fd09805862a322dc2e224c6a1ac",
    "git_blob": "a7e4376efe706e5800a271ca071c9e1361b45b68"
  },
  "codex-rs/utils/hia-native/src/lib.rs": {
    "path": "codex-rs/utils/hia-native/src/lib.rs",
    "bytes": 31696,
    "sha256": "08aa384ff588e6ca9eae05f10285be438eb8b59c46f03e789c1a72c6d3dd52bf",
    "git_blob": "f4ca9cc2ebeaf81adaa58d8a999c3b91e0594831"
  }
}

ORIGINAL_REGISTRATION_IDENTITIES = {
  "hia/toolchain.json": {
    "path": "hia/toolchain.json",
    "bytes": 6239,
    "sha256": "412deedb081a25c30953786c436002da80f739333d74a15cda7ed3dc242390eb",
    "git_blob": "f11eefc0cfd86005a7b4eb5e26c2a2ca6e3a4cc8"
  },
  "hia/joint_module_roles.json": {
    "path": "hia/joint_module_roles.json",
    "bytes": 307964,
    "sha256": "1557d911f1e9e50c5106df2f94ca56b9da0e3fbd690692dae5754607c5135b77",
    "git_blob": "8df85dd7b12389aa430f0210df43056e9a6a6dd7"
  }
}

ORIGINAL_ORACLES = [
  {
    "name": "input_heads_digest",
    "path": "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "bytes": 795,
    "sha256": "a664943cf0d2bb28f96379e65649345020922237e045df41af894f0c7287d38c",
    "git_blob": "98d17fb37e4acf29439fba24e7f1de6549f21870"
  },
  {
    "name": "output_digest",
    "path": "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "bytes": 2045,
    "sha256": "b07b3ef0550293070660d8ff881f83b1454f4f68372bc270a401063cf31d2eb3",
    "git_blob": "a8c366c6cdcc42097c9e6c87cc3e6972ed347569"
  },
  {
    "name": "finish_digest",
    "path": "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
    "bytes": 109,
    "sha256": "f72c9c09c1ca3344a7350152f6628aada31395baddaa69f162cbd39d79b5be82",
    "git_blob": "56587badfa7c7dba29f439f3a8d8ce941b583eaf"
  },
  {
    "name": "frame_part",
    "path": "codex-rs/hepta-memory/src/framing.rs",
    "bytes": 142,
    "sha256": "a38f482ae12e98b81acb30dcbfcf9ab562b0eabd1a422c75dc4aa06210b2bd54",
    "git_blob": "2c77ac12e3d08a86aeaa36eb84eb1bc46c2f7eb1"
  }
]

FROZEN_TEST_IDENTITIES = [
  {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_calculation_reference.rs",
    "bytes": 9903,
    "sha256": "11410bbf3b0795eaef1b9db85a15806b3e2ac739f2c270cf17e931a9e4968d49",
    "git_blob": "e048c4e4584d634cc21779388907fd068d578648"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_store_tests.rs",
    "bytes": 5576,
    "sha256": "63bf89ec0d13eadf4f380182eadc6ea8b86336a2127b03c2fe331a88bf39b328",
    "git_blob": "4a322d333003a44930c275f908dfc8bf6900c9c6"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs",
    "bytes": 21192,
    "sha256": "abfb970c3931af5c7de8219762425fb2fe94d1c9455806976191c5044b390716",
    "git_blob": "44ef4b5f7357123fa6a3f4e2c12025508aab01a1"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs",
    "bytes": 9992,
    "sha256": "a1b1b0dd64ac6472f2e8504d921c73c16724e456388d94ebbb722e9b6a56105f",
    "git_blob": "6c25e1a74eb7e83751b2019ee1a04bf389f9a9b6"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_kg_oracle_tests.rs",
    "bytes": 20842,
    "sha256": "2b68fb785bc1278f173e913898ad9b5c3e161caa370a0f81db009a4e502d64ce",
    "git_blob": "2298a8a467918d0f484618a803019e38ed6ae358"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_store_tests.rs",
    "bytes": 44078,
    "sha256": "0ea9edce63c4073cb370353cf19afc64f3a192b7baf46173f80f6a4b6bae5e21",
    "git_blob": "5b6993b778883d1bc2f5e3e7bfcaa6e4c26360e3"
  },
  {
    "path": "codex-rs/hepta-memory/src/local_compact_executor_tests.rs",
    "bytes": 90072,
    "sha256": "06c68d472e875063cc89fccb25004f5d71a2bad9df9fd62966d508584f0ce8be",
    "git_blob": "ca204c87736108aa0b83847a187023cf7aa0d4a0"
  },
  {
    "path": "codex-rs/hepta-memory/src/cognitive_retrieval_tests.rs",
    "bytes": 24231,
    "sha256": "07ee84661d2d00019a1da776ed24913c19b70d875c8f89fa211ccbfee9657c03",
    "git_blob": "b0a0c3b6c9b73512624f877cb7d842dcb05e18fa"
  }
]

CURRENT_INPUTS = [
  "codex-rs/.config/nextest.toml",
  "codex-rs/Cargo.lock",
  "codex-rs/Cargo.toml",
  "codex-rs/hepta-contracts/src/receipt.rs",
  "codex-rs/hepta-memory/BUILD.bazel",
  "codex-rs/hepta-memory/Cargo.toml",
  "codex-rs/hepta-memory/src/cognitive_kg_benchmark_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_calculation_reference.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_history_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_oracle_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_store.rs",
  "codex-rs/hepta-memory/src/cognitive_kg_store_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_retrieval_tests.rs",
  "codex-rs/hepta-memory/src/cognitive_store.rs",
  "codex-rs/hepta-memory/src/cognitive_store_tests.rs",
  "codex-rs/hepta-memory/src/framing.rs",
  "codex-rs/hepta-memory/src/lib.rs",
  "codex-rs/hepta-memory/src/local_compact_executor_tests.rs",
  "codex-rs/hepta-memory/src/memory_projection_digest.rs",
  "codex-rs/hepta-memory/src/memory_projection_digest_native.rs",
  "codex-rs/hepta-memory/src/memory_projection_digest_native_tests.rs",
  "codex-rs/hepta-neuron/BUILD.bazel",
  "codex-rs/hepta-neuron/Cargo.toml",
  "codex-rs/hepta-neuron/src/cell_phase_belief_clone_tests.rs",
  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_evidence.rs",
  "codex-rs/hepta-neuron/src/cell_phase_belief_hia_tests.rs",
  "codex-rs/hepta-neuron/src/phase_belief_cell.rs",
  "codex-rs/hepta-neuron/src/phase_belief_clone.rs",
  "codex-rs/hepta-neuron/src/phase_belief_forecast.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native_test_calls.rs",
  "codex-rs/hepta-neuron/src/phase_belief_native_tests.rs",
  "codex-rs/rust-toolchain.toml",
  "codex-rs/utils/hia-native/BUILD.bazel",
  "codex-rs/utils/hia-native/Cargo.toml",
  "codex-rs/utils/hia-native/build.rs",
  "codex-rs/utils/hia-native/fixtures/phase_belief_oracle_v1.tsv",
  "codex-rs/utils/hia-native/src/borrowed.rs",
  "codex-rs/utils/hia-native/src/lib.rs",
  "codex-rs/utils/hia-native/src/memory_projection_digest.rs",
  "codex-rs/utils/hia-native/src/neuron_phase_belief.rs",
  "codex-rs/utils/hia-native/src/neuron_phase_belief_tests.rs",
  "hia/author_memory_projection_digest.py",
  "hia/build.py",
  "hia/cargo_build.rs",
  "hia/consumer_manifest.py",
  "hia/control_candidate_digest.hepta",
  "hia/joint_module_roles.json",
  "hia/memory_projection_canonicalize.hepta",
  "hia/memory_projection_digest.hepta",
  "hia/memory_projection_digest_composition.json",
  "hia/memory_projection_digest_composition.py",
  "hia/neuron_phase_belief.hepta",
  "hia/tests/memory_projection_digest_raw.py",
  "hia/tests/test_memory_projection_digest_abi.py",
  "hia/tests/test_memory_projection_digest_composition.py",
  "hia/tests/test_memory_projection_digest_source.py",
  "hia/tests/test_network_host_abi.py",
  "hia/tests/test_neuron_phase_belief_registration.py",
  "hia/toolchain.json",
  "justfile",
  "scripts/run-nextest.py"
]


def identity(content):
    return {
        "bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(content)).encode() + b"\0" + content).hexdigest(),
    }


def exact(expected, content):
    actual = identity(content)
    assert all(actual[key] == expected[key] for key in ("bytes", "sha256", "git_blob")), expected["path"]


def module_at(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def function_text(text, name):
    match = re.search(r"(?m)^(?:pub\(crate\) )?fn " + re.escape(name) + r"\(", text)
    assert match is not None, name
    end = text.index("\n}\n", match.start()) + 3
    return text[match.start():end].encode()


class SourceAdmission(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sys.flags.optimize:
            raise RuntimeError("source admission requires active assertions")
        cls.contract = json.loads(CONTRACT_PATH.read_bytes())
        assert cls.contract["schema"] == "codex.hia.memory-projection-digest.buffer-contract.v1"
        assert cls.contract["source_base"] == SOURCE_BASE
        rows = cls.contract["qualification_inputs"]
        assert type(rows) is list and len(rows) == len(CURRENT_INPUTS)
        assert {row["path"] for row in rows} == set(CURRENT_INPUTS)
        revision = module_at("memory_cfg_source_revision",
                             ROOT / "hia/gaussian_cfg_source_revision.py")
        for row in rows:
            assert type(row) is dict and set(row) == {"path", "bytes", "sha256", "git_blob"}
            assert type(row["bytes"]) is int and row["bytes"] >= 0
            exact(row, revision.project(row["path"], (ROOT / row["path"]).read_bytes()))
        cls.composition = module_at(
            "memory_projection_digest_composition",
            ROOT / "hia/memory_projection_digest_composition.py",
        ).Composition(ROOT)
        cls.author = module_at("memory_projection_digest_author", ROOT / "hia/author_memory_projection_digest.py")
        cls.raw = module_at("memory_projection_digest_corpus", HERE / "memory_projection_digest_raw.py")

    def test_complete_author_reproduces_source_and_every_retained_sha_helper(self):
        source = (ROOT / "hia/control_candidate_digest.hepta").read_bytes()
        exact(self.contract["retained_standard_sha_source"], source)
        generated, manifest = self.author.generate(source)
        self.assertEqual(generated, (ROOT / "hia/memory_projection_digest.hepta").read_bytes())
        self.assertEqual(manifest["reused_complete_functions"], self.contract["retained_complete_functions"])
        self.assertEqual(manifest["native_calls"], 0)
        self.assertIs(manifest["hia_assembler_executed"], False)
        self.assertEqual(identity(generated), {
            "bytes": self.contract["source_bytes"],
            "sha256": self.contract["source_sha256"],
            "git_blob": self.contract["source_git_blob"],
        })

    def test_previous_188_roles_and_toolchain_are_exact_after_one_registration_inverse(self):
        before = {row["path"]: row for row in self.contract["previous_registration_inputs"]}
        self.assertEqual(before, ORIGINAL_REGISTRATION_IDENTITIES)
        lock = json.loads((ROOT / "hia/toolchain.json").read_bytes())
        roles = json.loads((ROOT / "hia/joint_module_roles.json").read_bytes())
        lock, roles, _ = self.composition.project_registrations(lock, roles)
        self.assertEqual(len(lock["modules"]), 189)
        self.assertEqual(len(set(lock["modules"])), 189)
        self.assertEqual(lock["modules"].pop(), MODULE)
        self.assertEqual(len(roles["modules"]), 189)
        role = roles["modules"].pop()
        self.assertEqual(role["module"], MODULE)
        self.assertIs(role["historical_qualification_transferred"], False)
        self.assertIs(role["production_protocol_superseded"], False)
        self.assertIs(role["performance_qualified"], False)
        self.assertEqual(role["source_git_blob"], self.contract["source_git_blob"])
        self.assertEqual(role["source_sha256"], self.contract["source_sha256"])
        self.assertEqual(role["entry_profile"], "borrowed-buffers-u32-v1")
        self.assertEqual(role["consumer_packages"], [{
            "package": "codex-hepta-memory", "path": "codex-rs/hepta-memory",
            "link_feature": "memory-projection-digest",
        }])
        for path, value in (("hia/toolchain.json", lock), ("hia/joint_module_roles.json", roles)):
            exact(before[path], (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode())

    def test_all_seven_modified_production_files_have_exact_complete_original_inverses(self):
        rows = self.contract["production_source_inverse"]
        self.assertEqual(len(rows), 7)
        self.assertEqual({row["path"] for row in rows}, set(ORIGINAL_INVERSE_IDENTITIES))
        for row in rows:
            self.assertEqual(row["original_identity"], ORIGINAL_INVERSE_IDENTITIES[row["path"]])
            content = self.composition.project_production(
                row["path"], (ROOT / row["path"]).read_bytes()
            ).decode("utf-8")
            for operation in row["operations"]:
                self.assertEqual(type(operation["occurrences"]), int)
                self.assertEqual(operation["occurrences"], 1)
                self.assertEqual(content.count(operation["current_text"]), 1, row["path"])
                content = content.replace(operation["current_text"], operation["original_text"], 1)
            exact(row["original_identity"], content.encode())
        current_path = "codex-rs/hepta-memory/src/cognitive_kg_store.rs"
        current = self.composition.project_production(
            current_path, (ROOT / current_path).read_bytes()
        ).decode("utf-8")
        self.assertEqual(current.count('#[cfg(any(not(feature = "hia-native"), test))]'), 6)
        self.assertEqual(current.count("crate::memory_projection_digest::input_heads_digest("), 1)
        self.assertEqual(current.count("crate::memory_projection_digest::output_digest("), 1)
        reopen = (ROOT / "codex-rs/hepta-memory/src/cognitive_store.rs").read_text()
        self.assertIn("let expected_input = input_heads_digest(&projection_scope, &heads)?;", reopen)
        self.assertIn("let expected_output = output_digest(&projection_scope, &expected_nodes, &expected_edges)?;", reopen)
        self.assertNotIn("use crate::cognitive_kg_store::input_heads_digest;", reopen)
        self.assertNotIn("use crate::cognitive_kg_store::output_digest;", reopen)

    def test_original_rust_oracles_all_fields_and_existing_consumer_tests_are_unchanged(self):
        slices = self.contract["original_function_slices"]
        self.assertEqual({row["name"] for row in slices},
                         {"input_heads_digest", "output_digest", "finish_digest", "frame_part"})
        self.assertEqual(slices, ORIGINAL_ORACLES)
        originals = {}
        for row in slices:
            text = (ROOT / row["path"]).read_text()
            body = function_text(text, row["name"])
            exact(row, body)
            originals[row["name"]] = body.decode()
        for name, function, variable in (
            ("heads", "input_heads_digest", "head"),
            ("nodes", "output_digest", "node"),
            ("edges", "output_digest", "edge"),
        ):
            observed = re.findall(r"\b" + variable + r"\.(\w+)", originals[function])
            self.assertEqual(observed, self.contract["typed_field_names"][name])
        frozen = self.contract["frozen_unchanged_sources"]
        self.assertEqual(frozen, FROZEN_TEST_IDENTITIES)
        for row in frozen:
            exact(row, self.composition.project_current_main_source(
                row["path"], (ROOT / row["path"]).read_bytes()))
        wrapper = (ROOT / "codex-rs/hepta-memory/src/memory_projection_digest.rs").read_text()
        self.assertEqual(wrapper.count('#[cfg(feature = "hia-native")]'), 3)
        self.assertEqual(wrapper.count('#[cfg(not(feature = "hia-native"))]'), 2)
        self.assertIn("native::input_heads_digest(scope, heads)", wrapper)
        self.assertIn("native::output_digest(scope, nodes, edges)", wrapper)

    def test_complete_raw_corpus_retains_populations_boundaries_and_independent_call_counts(self):
        plan = self.raw.census()
        self.assertIs(plan["native_executed"], False)
        self.assertEqual(plan["success_cases"], self.contract["raw_abi_scope"]["success_case_groups"])
        self.assertEqual(self.raw.NEGATIVE_CALLS,
                         self.contract["raw_abi_scope"]["negative_native_calls"])
        calls = plan["planned_native_calls"]
        self.assertEqual(set(calls), set(self.raw.SUCCESS_CASES) | set(self.raw.NEGATIVE_CALLS))
        self.assertTrue(all(type(count) is int and count > 0 for count in calls.values()))
        self.assertEqual(sum(calls.values()), plan["planned_native_call_total"])
        complete = [row for row in plan["complete_extents"] if row["group"] == "complete_population"]
        self.assertEqual([(row["domain"], row["first_rows"], row["second_rows"]) for row in complete],
                         [(1, 10_000, 0), (2, 10_000, 50_000)])
        self.assertGreater(complete[0]["typed_bytes"], 0)
        self.assertGreater(complete[1]["typed_bytes"], 1_048_576)
        large = [row for row in plan["complete_extents"] if row["group"] == "beyond_generic_extent"]
        self.assertEqual(len(large), 12)
        self.assertTrue(all(row["typed_bytes"] > 1_048_576 for row in large))
        self.assertTrue(all(row["chunk_bytes"] == 65_536 for row in plan["complete_extents"]))


if __name__ == "__main__":
    unittest.main()
