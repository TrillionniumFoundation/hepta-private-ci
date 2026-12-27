"""Protocol fixtures for complete batching; these are not native qualification."""
import copy
import json
from pathlib import Path
import shutil
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

HIA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HIA))
import native_source_batches as B
import native_source_producer as P


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def rows(members):
    raw = bytearray(b"HIAREL01" + struct.pack("<QQ", len(members), 0))
    for name, value in members.items():
        label = name.encode("ascii")
        raw += struct.pack("<QQQ", len(label), 0o400, len(value)) + label + value
    return bytes(raw)


class Batching(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="labelled-batch-protocol-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.selected = self.root / "native-producer"
        self.source.mkdir()
        self.selected.mkdir()
        self.compiler = self.root / "labelled-compiler-fixture.bin"
        self.compiler.write_bytes(b"protocol fixture, never executable\n")
        self.compiler_sha = B.sha(self.compiler.read_bytes())
        self.sources = {}
        for i in range(139):
            name = f"member_{i:03d}"
            raw = f"hia-asm.v1 hepta.hia.program.v9 {name}\nlabelled fixture {i}\n".encode()
            (self.source / (name + ".hepta")).write_bytes(raw)
            self.sources[name] = raw.split(b"\n", 1)[0].rsplit(b" ", 1)[0] + b" selfhost_elf\n" + raw.split(b"\n", 1)[1]
        for file in {*P.SOURCES.values(), "native_source_batches.py"}:
            (self.source / file).write_bytes((HIA / file).read_bytes())
        checks = {"export_manifest_matches_qualification", "isolated_python_without_site",
            "nested_full_qualification_pass", "nested_process_exit_zero", "no_ancestor_git_identity",
            "no_bytecode_cache_created", "no_inherited_home_or_python_cache",
            "no_inherited_seed_or_successor_images", "origin_hashes_preserved",
            "owned_process_tree_cleanup_confirmed", "source_export_hashes_preserved"}
        cold = {"schema": "hepta.hia.selfhost-cold-replay.v1", "status": "COLD_SELFHOST_REPLAY_PASS",
            "returncode": 0, "source_manifest": {"labelled-fixture": "not-a-qualification"},
            "checks": dict.fromkeys(checks, True), "generation_sha256": [self.compiler_sha] * 3}
        producer = b"labelled source-producer fixture, never executable\n"
        cold = encoded(cold)
        manifest = encoded({"schema": "hepta.hia.source-build-bootstrap.v1", "status": "NATIVE_SOURCE_BUILDER_BUILT",
            "source_manifest": json.loads(cold)["source_manifest"], "compiler_sha256": self.compiler_sha,
            "executable_sha256": B.sha(producer), "cold_report_sha256": B.sha(cold), "native_self_repack_equal": True})
        values = {"producer.elf": producer, "cold.json": cold, "manifest.json": manifest}
        config = {"schema": "codex.hia.native-source-selection.v1"}
        for role, file in (("producer", "producer.elf"), ("manifest", "manifest.json"), ("cold_report", "cold.json")):
            config[role] = {"path": str(self.selected / file), "sha256": B.sha(values[file])}
        values["selection.json"] = encoded(config)
        self.common = values
        for file, raw in values.items():
            (self.selected / file).write_bytes(raw)
        self.fixed = {"status": "built", "build_mode": P.MODE, "compiler_sha256": self.compiler_sha,
            "budget_profile": P.budget.PROFILE, "limits": copy.deepcopy(P.budget.LIMITS),
            "returncode": 0, "stderr_bytes": 0, "seals": 15, "inputs_unchanged": True,
            "runtime_python": False, "whole_native_delivery_qualified": False, "environment": {"PATH": ""}}
        self.fixed.update({"budget_" + k: v for k, v in P.budget.LIMITS.items()})
        self.fixed.update({key: B.sha((HIA / file).read_bytes()) for key, file in P.SOURCES.items()})
        self.fixed.update({key: B.sha(values[file]) for key, file in B.COMMON.items()})
        self.groups = B.partition(self.sources)
        self.receipt = {**self.fixed, "schema": B.SCHEMA, "budget_scope": B.SCOPE, "batching_policy": B.POLICY,
            "batch_driver_sha256": B.sha((HIA / "native_source_batches.py").read_bytes()),
            "batch_count": len(self.groups), "module_count": len(self.sources), "module_order": list(self.sources),
            "cumulative_cpu_nanoseconds": 1, "cumulative_wall_nanoseconds": 2,
            "sources": {n: B.sha(raw) for n, raw in self.sources.items()}, "objects": {}}
        self.leaves = []
        for index, group in enumerate(self.groups):
            leaf = self.write_leaf(self.selected / B.batch_directory(index), group)
            self.leaves.append(leaf)
            self.receipt[B.batch_key(index)] = B.sha(encoded(leaf))
            self.receipt["objects"].update(leaf["objects"])

    def write_leaf(self, path, group):
        path.mkdir(parents=True)
        for file, raw in self.common.items():
            (path / file).write_bytes(raw)
        objects = {}
        for name, source in group.items():
            obj = bytearray(64)
            obj[:7] = b"\x7fELF\x02\x01\x01"
            struct.pack_into("<HH", obj, 16, 1, 62)
            objects[name] = bytes(obj) + B.sha(source).encode()
        output = {n + suffix: value for n, source in group.items()
                  for suffix, value in ((".hepta", source), (".hepta.bin", objects[n]))}
        payloads = {"sources.hiapack": P.package(group), "result.hiapack": rows(output),
                    "execution.elf": b"labelled non-executed image fixture", "stderr.log": b""}
        for file, raw in payloads.items():
            (path / file).write_bytes(raw)
        leaf = {**self.fixed, "schema": "codex.hia.native-source-producer.v2",
                "sources": {n: B.sha(v) for n, v in group.items()},
                "objects": {n: {"sha256": B.sha(v), "bytes": len(v)} for n, v in objects.items()}}
        leaf.update({key: B.sha((path / file).read_bytes()) for key, file in P.EVIDENCE.items()})
        (path / "producer-receipt.json").write_bytes(encoded(leaf))
        return leaf

    def admit(self, receipt=None):
        return B.admit(self.selected, self.receipt if receipt is None else receipt,
            compiler_sha256=self.compiler_sha, source_root=self.source, names=list(self.sources))

    def rehash_leaf(self, index, leaf):
        raw = encoded(leaf)
        (self.selected / B.batch_directory(index) / "producer-receipt.json").write_bytes(raw)
        self.receipt[B.batch_key(index)] = B.sha(raw)

    def test_complete_139_inventory_and_original_package_bound(self):
        self.assertEqual([len(g) for g in self.groups], [128, 11])
        self.assertEqual(list(self.admit()["sources"]), list(self.sources))
        with self.assertRaisesRegex(ValueError, "1..128"):
            P.package(self.sources)

    def test_greedy_partition_also_retains_the_original_byte_bound(self):
        large = {f"large_{i}": b"x" * P.MEMBER_LIMIT for i in range(64)}
        groups = B.partition(large)
        self.assertEqual([len(g) for g in groups], [63, 1])
        self.assertTrue(all(len(P.package(g)) <= P.LIMIT for g in groups))
        self.assertEqual([n for g in groups for n in g], list(large))

    def test_invalid_member_or_empty_inventory_never_launches(self):
        for sources in ({}, {"../escape": b"x"}, {"valid": b""}, {"valid": bytearray(b"x")},
                        {"valid": b"x" * (P.MEMBER_LIMIT + 1)}):
            with self.subTest(sources_count=len(sources)), mock.patch.object(P, "_compile_one") as child:
                with self.assertRaises(ValueError):
                    B.partition(sources)
                child.assert_not_called()
        for source in (b"", bytearray(b"x"), b"x" * (P.MEMBER_LIMIT + 1)):
            late = {**self.sources, "last_invalid_member": source}
            with mock.patch.object(P, "_compile_one") as child:
                with self.assertRaises(ValueError):
                    P.compile_components(None, self.compiler, late, self.root / "unused")
                child.assert_not_called()

    def test_missing_extra_reordered_and_duplicate_batches_are_rejected(self):
        for change in (lambda r: r.pop(B.batch_key(1)),
                       lambda r: r.__setitem__(B.batch_key(2), r[B.batch_key(1)]),
                       lambda r: r.__setitem__(B.batch_key(1), r[B.batch_key(0)]),
                       lambda r: r.__setitem__("module_order", list(reversed(r["module_order"]))),
                       lambda r: r.__setitem__("module_count", 128)):
            mutated = copy.deepcopy(self.receipt)
            change(mutated)
            with self.assertRaises(ValueError):
                self.admit(mutated)

    def test_rehashed_late_child_failure_or_limit_change_is_rejected(self):
        for key, value in (("status", "failed"), ("returncode", 1), ("seals", 0),
                           ("budget_cpu_seconds", 11), ("runtime_python", True)):
            leaf = copy.deepcopy(self.leaves[1])
            leaf[key] = value
            self.rehash_leaf(1, leaf)
            with self.assertRaises(ValueError):
                self.admit()
        self.rehash_leaf(1, self.leaves[1])
        self.assertEqual(len(self.admit()["objects"]), 139)

    def test_rehashed_wire_change_is_rejected(self):
        path = self.selected / B.batch_directory(1) / "result.hiapack"
        path.write_bytes(path.read_bytes() + b"trailing")
        leaf = copy.deepcopy(self.leaves[1])
        leaf["result_sha256"] = B.sha(path.read_bytes())
        self.rehash_leaf(1, leaf)
        with self.assertRaises(ValueError):
            self.admit()

    def test_current_source_change_cannot_reuse_a_complete_receipt(self):
        path = self.source / "member_138.hepta"
        path.write_bytes(path.read_bytes() + b"changed\n")
        with self.assertRaisesRegex(ValueError, "current HIA source"):
            self.admit()

    def test_expanded_or_nontyped_cumulative_budgets_are_rejected(self):
        for key, value in (("cumulative_cpu_nanoseconds", 10_000_000_001),
                           ("cumulative_wall_nanoseconds", 20_000_000_001),
                           ("cumulative_wall_nanoseconds", -1),
                           ("cumulative_cpu_nanoseconds", True), ("batch_count", True)):
            mutated = copy.deepcopy(self.receipt)
            mutated[key] = value
            with self.assertRaises(ValueError):
                self.admit(mutated)
        mutated = copy.deepcopy(self.receipt)
        mutated["limits"]["core_dumpable"] = 0
        with self.assertRaises(ValueError):
            self.admit(mutated)

    def test_selected_native_startup_cannot_silently_fall_back(self):
        for kwargs in ({"text_builder": object()}, {"text_builder": object(), "source_framer": object()}):
            with mock.patch.object(P, "_compile_one") as child, \
                 mock.patch.object(B, "compile_components", side_effect=ValueError("selected native batch refused")) as selected:
                with self.assertRaisesRegex(ValueError, "selected native batch refused"):
                    P.compile_components(None, self.compiler, self.sources, self.root / "unused", **kwargs)
                self.assertEqual(selected.call_args.kwargs["text_builder"], kwargs.get("text_builder"))
                self.assertEqual(selected.call_args.kwargs["source_framer"], kwargs.get("source_framer"))
                child.assert_not_called()

    def test_every_original_single_batch_backend_keeps_its_route(self):
        source = {"one": b"labelled source fixture"}
        for kwargs in ({}, {"text_builder": object()}, {"text_builder": object(), "source_framer": object()}):
            with mock.patch.object(P, "_compile_one", return_value="original") as child:
                self.assertEqual(P.compile_components(None, self.compiler, source, self.root, **kwargs), "original")
                self.assertEqual(child.call_args.kwargs["text_builder"], kwargs.get("text_builder"))
                self.assertEqual(child.call_args.kwargs["source_framer"], kwargs.get("source_framer"))

    def fake_child(self, config, compiler, group, output, *, deadline_ns):
        index = len(self.calls)
        self.calls.append((index, list(group), deadline_ns))
        raw = self.selected / B.batch_directory(index)
        shutil.copytree(raw, output / "native-producer")
        return None, B.sha((raw / "producer-receipt.json").read_bytes()), {}

    def test_all_children_finish_before_any_component_is_exposed(self):
        output = self.root / "aggregate-output"
        output.mkdir()
        self.calls = []
        with mock.patch.object(P, "_compile_one", side_effect=self.fake_child):
            stage, digest, _ = P.compile_components(None, self.compiler, self.sources, output)
        self.assertEqual([len(c[1]) for c in self.calls], [128, 11])
        self.assertEqual(len({c[2] for c in self.calls}), 1)
        self.assertEqual(list(output.glob("*.o")), [])
        for name, source in self.sources.items():
            path, record = stage(output, name, self.compiler, source, output_extension=".o")
            self.assertTrue(path.is_file())
            self.assertEqual(record["producer_receipt_sha256"], digest)
        self.assertEqual(len(list(output.glob("*.o"))), 139)

    def test_late_child_failure_retains_evidence_without_partial_stage_or_retry(self):
        output = self.root / "failed-output"
        output.mkdir()
        self.calls = []
        def child(*args, **kwargs):
            if self.calls:
                self.calls.append("failed-second-child")
                raise RuntimeError("labelled second-child failure")
            return self.fake_child(*args, **kwargs)
        with mock.patch.object(P, "_compile_one", side_effect=child):
            with self.assertRaisesRegex(RuntimeError, "second-child failure"):
                P.compile_components(None, self.compiler, self.sources, output)
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(list(output.glob("*.o")), [])
        receipt = json.loads((output / "native-producer/producer-receipt.json").read_bytes())
        self.assertEqual(receipt["status"], "failed")
        self.assertTrue((output / "native-producer" / B.batch_directory(0) / "producer-receipt.json").is_file())

    def test_exhausted_cumulative_cpu_never_starts_another_child(self):
        output = self.root / "cpu-failure"
        output.mkdir()
        usage = [SimpleNamespace(ru_utime=0, ru_stime=0), SimpleNamespace(ru_utime=11, ru_stime=0)]
        with mock.patch.object(B.resource, "getrusage", side_effect=usage), mock.patch.object(P, "_compile_one") as child:
            with self.assertRaisesRegex(ValueError, "cumulative budget"):
                P.compile_components(None, self.compiler, self.sources, output)
            child.assert_not_called()
        self.assertEqual(json.loads((output / "native-producer/producer-receipt.json").read_bytes())["status"], "failed")

    def producing_fixture(self):
        import native_source_preparation as preparation
        directory = self.root / "portable-source-fixture"
        directory.mkdir()
        shutil.copytree(self.selected, directory / "producing-batches")
        for role, file in (("selection", "selection.json"), ("producer", "producer.elf"),
                           ("manifest", "manifest.json"), ("cold_report", "cold.json")):
            target = directory / preparation.ROLES[role]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.common[file])
        (self.source / "build.py").write_bytes((HIA / "build.py").read_bytes())
        names = list(self.sources)
        lock = {"modules": names[:137], "platform_components": names[137:], "revision": "a" * 40,
                "bootstrap_sha256": self.compiler_sha}
        (self.source / "toolchain.json").write_bytes(encoded(lock))
        producer_raw = encoded(self.receipt)
        (directory / "producing-receipt.json").write_bytes(producer_raw)
        build = {"schema": P.SCHEMA, "status": "built", "build_mode": P.MODE,
            "toolchain": lock, "compiler_fixed_point": True, "compiler_sha256": self.compiler_sha,
            "toolchain_lock_sha256": B.sha(encoded(lock)), "build_driver_sha256": B.sha((HIA / "build.py").read_bytes()),
            "native_producer_receipt_sha256": B.sha(producer_raw), "archive_backend": "gnu-ar-crsD",
            "object_naming": "gnu-objcopy-f0", "modules": {}, "platform_components": {}}
        for field in ("modules", "platform_components"):
            for name in lock[field]:
                raw, obj = self.sources[name], self.receipt["objects"][name]
                build[field][name] = {"compilation": {"schema": "codex.hia.native-source-compilation.v1", "case": name,
                    "status": "produced", "transport": "sealed-native-source-cli", "source_unchanged": True,
                    "producer_receipt_sha256": B.sha(producer_raw), "compiler_sha256": self.compiler_sha,
                    "source_sha256": B.sha(raw), "input_sha256": B.sha(raw), "input_bytes": len(raw),
                    "produced_sha256": obj["sha256"], "produced_bytes": obj["bytes"]}}
        (directory / "producing-build.json").write_bytes(encoded(build))
        prepared = {"identity": {"compiler_sha256": self.compiler_sha},
                    "selection_sha256": B.sha(self.common["selection.json"]), "preparation_sha256": "b" * 64}
        return preparation, directory, prepared, build

    def test_portable_preparation_replays_every_actual_child_and_compilation(self):
        preparation, directory, prepared, _ = self.producing_fixture()
        with mock.patch.object(preparation, "HIA", self.source):
            report = preparation.producing_build(directory, prepared)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["checks"], 17)
        self.assertFalse(report["whole_native_delivery_qualified"])
        missing = directory / "producing-batches" / B.batch_directory(1) / "result.hiapack"
        missing.unlink()
        with mock.patch.object(preparation, "HIA", self.source):
            with self.assertRaisesRegex(ValueError, "missing"):
                preparation.producing_build(directory, prepared)

    def test_build_cannot_claim_complete_with_an_unstaged_or_wrong_compilation(self):
        preparation, directory, prepared, build = self.producing_fixture()
        for mutation in (lambda b: b["modules"].pop("member_000"),
                         lambda b: b["platform_components"]["member_138"]["compilation"].__setitem__("produced_sha256", "0" * 64)):
            changed = copy.deepcopy(build)
            mutation(changed)
            (directory / "producing-build.json").write_bytes(encoded(changed))
            with mock.patch.object(preparation, "HIA", self.source):
                with self.assertRaisesRegex(ValueError, "omitted locked|actual source batch"):
                    preparation.producing_build(directory, prepared)


class SourceDispatchBounds(unittest.TestCase):
    def test_byte_overflow_below_member_cap_uses_bounded_selected_batches(self):
        payload = b"x" * P.MEMBER_LIMIT
        sources = {f"member_{index:03d}": payload for index in range(64)}

        def single(config, compiler, members, output, **options):
            return [list(members)], [len(P.package(members))]

        def multiple(config, compiler, members, output, groups, **options):
            return [list(group) for group in groups], [len(P.package(group)) for group in groups]

        for selection in ({}, {"text_builder": object()},
                          {"text_builder": object(), "source_framer": object()}):
            with self.subTest(selection=list(selection)), \
                 mock.patch.object(P, "_compile_one", side_effect=single) as child, \
                 mock.patch.object(B, "compile_components", side_effect=multiple) as batches:
                names, sizes = P.compile_components(None, None, sources, Path("unused"), **selection)
                self.assertEqual([len(group) for group in names], [63, 1])
                self.assertEqual([name for group in names for name in group], list(sources))
                self.assertTrue(all(size <= P.LIMIT for size in sizes))
                self.assertIs(batches.call_args.kwargs["text_builder"], selection.get("text_builder"))
                self.assertIs(batches.call_args.kwargs["source_framer"], selection.get("source_framer"))
                child.assert_not_called()

    def test_exact_wire_bound_keeps_original_single_package(self):
        payload = b"x" * P.MEMBER_LIMIT
        sources = {f"member_{index:03d}": payload for index in range(64)}
        overhead = 24 + sum(24 + len(name) + len(".hepta") for name in sources)
        sources["member_063"] = payload[:-overhead]

        def single(config, compiler, members, output, **options):
            return P.package(members)

        with mock.patch.object(P, "_compile_one", side_effect=single) as child, \
             mock.patch.object(B, "compile_components") as batches:
            wire = P.compile_components(None, None, sources, Path("unused"))
            self.assertEqual(len(wire), P.LIMIT)
            self.assertEqual(list(P.unpack(wire)), [name + ".hepta" for name in sources])
            child.assert_called_once()
            batches.assert_not_called()

    def test_overlarge_member_retains_original_one_mib_refusal(self):
        sources = {"valid": b"x" * (P.MEMBER_LIMIT + 1)}
        with tempfile.TemporaryDirectory() as directory, \
             mock.patch.object(P, "select", return_value=({}, {})), \
             mock.patch.object(P.subprocess, "run") as process, \
             mock.patch.object(B, "compile_components") as batches:
            with self.assertRaisesRegex(ValueError, "source exceeds original 1 MiB bound"):
                P.compile_components(None, None, sources, Path(directory))
            process.assert_not_called()
            batches.assert_not_called()
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_malformed_selected_layout_retains_original_admission(self):
        layout = mock.Mock()
        layout.package.side_effect = ValueError("original selected layout refusal")
        with tempfile.TemporaryDirectory() as directory, \
             mock.patch.object(P, "select", return_value=({}, {})), \
             mock.patch.object(P.subprocess, "run") as process, \
             mock.patch.object(B, "compile_components") as batches:
            with self.assertRaisesRegex(ValueError, "original selected layout refusal"):
                P.compile_components(None, None, {"valid": b""}, Path(directory),
                                     text_builder=object(), source_framer=layout)
            layout.package.assert_called_once_with({"valid": b""})
            process.assert_not_called()
            batches.assert_not_called()



if __name__ == "__main__":
    unittest.main()
