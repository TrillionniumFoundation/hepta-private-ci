#!/usr/bin/env python3
"""Reject unexplained changes in the actual model-cache Cargo dependency graph."""
import copy
from pathlib import Path
import unittest

import model_cache_freshness_oracle as oracle


def captured_graph():
    root = oracle.ROOT / "codex-rs"
    shared = {name: "/captured/deps/lib" + name + "-ab00.rmeta"
              for name in ("serde", "serde_json", "tokio", "tracing", "time", "iana_time_zone", "tz")}
    versions = {}
    for mode, marker in (("default", "aa"), ("native", "bb")):
        native = mode == "native"
        metadata = {**shared, **{name: "/captured/deps/lib" + name + "-" + marker + "01.rmeta"
                                 for name in (*oracle.WORKSPACE_CRATES, "codex_utils_hia_native")}}
        names = oracle.DIRECT_DEPENDENCIES | ({"codex_utils_hia_native"} if native else set())
        units, dependencies, workspace = {}, {}, {}
        for name in names | set(oracle.WORKSPACE_CRATES):
            relative = oracle.WORKSPACE_CRATES.get(name, name + "/src/lib.rs")
            features = (["hia-native"] if native and name in ("codex_utils_time", "codex_models_manager") else [])
            if name == "codex_utils_hia_native":
                # Complete actual compiler-artifact features from the frozen
                # D750 native Cargo run, including its two non-archive switches.
                features = ["default", "hia-native", "model-cache-freshness", "model-metadata-lookup",
                            "timestamp-arithmetic", "timestamp-calendar", "timestamp-deadline",
                            "timestamp-epoch", "timestamp-format", "timestamp-validation"]
            units[name] = {"package_id": "path+file://" + str(root / name),
                           "target": {"name": name, "src_path": str(root / relative), "kind": ["lib"]},
                           "features": features, "profile": {"opt_level": "0", "overflow_checks": True},
                           "filenames": [metadata[name], str(Path(metadata[name]).with_suffix(".rlib"))]}
            if name in names:
                dependencies[name] = {"path": units[name]["filenames"][1], "bytes": 100,
                                      "sha256": "1" * 64, "git_blob": "2" * 40}
        manager_externs = {name: metadata[name] for name in names}
        for name, relative in oracle.WORKSPACE_CRATES.items():
            externs = manager_externs if name == "codex_models_manager" else (
                {"codex_utils_time": metadata["codex_utils_time"], "serde": shared["serde"]}
                if name == "codex_protocol" else
                {key: shared[key] for key in ("serde", "time", "iana_time_zone", "tz")})
            if native and name == "codex_utils_time":
                externs = {**externs, "codex_utils_hia_native": metadata["codex_utils_hia_native"]}
            args = ["--crate-name", name, "--edition=2024", relative,
                    "--crate-type", "lib", "--emit=dep-info,metadata,link",
                    "-C", "metadata=" + marker + "01", "-C", "extra-filename=-" + marker + "01",
                    "--out-dir", "/captured/deps", "-C", "opt-level=0", "-L", "dependency=/captured/deps"]
            if units[name]["features"]:
                args += ["--cfg", 'feature="hia-native"']
            for dependency, path in sorted(externs.items()):
                args += ["--extern", dependency + "=" + path]
            if native:
                args += ["-L", "native=/captured/build/hia/out"]
            workspace[name] = {"capture": {"compiler": "/toolchain/rustc", "cwd": str(root),
                                            "argv": args, "externs": externs},
                               "unit": units[name],
                               "source": {"path": str(root / relative), "bytes": 100,
                                          "sha256": "3" * 64, "git_blob": "4" * 40}}
        versions[mode] = {"dependencies": dependencies,
                          "dependency_units": {name: units[name] for name in names},
                          "compiler_externs": manager_externs,
                          "workspace_compilations": workspace,
                          "native_library_searches": ["native=/captured/build/hia/out"] if native else []}
    return versions


class CapturedDependencyAdmission(unittest.TestCase):
    def reject(self, change):
        graph = captured_graph()
        change(graph)
        with self.assertRaises((AssertionError, KeyError, IndexError, ValueError)):
            oracle.admit_dependency_graph(graph)

    def test_native_time_and_propagated_protocol_units_keep_complete_shared_graph(self):
        graph = captured_graph()
        before = copy.deepcopy(graph)
        result = oracle.admit_dependency_graph(graph)
        self.assertEqual(result, {
            "shared_dependencies_identical": ["serde", "serde_json", "tokio", "tracing"],
            "native_feature_edge": "codex_utils_time/hia-native",
            "propagated_dependency": "codex_protocol -> codex_utils_time",
            "complete_compiler_flags_compared": ["codex_utils_time", "codex_protocol"],
        })
        self.assertEqual(graph, before)
        for name in ("codex_protocol", "codex_utils_time"):
            self.assertNotEqual(graph["default"]["dependencies"][name], graph["native"]["dependencies"][name])

    def test_shared_dependency_bytes_and_cargo_profiles_remain_exact(self):
        for name in ("serde", "serde_json", "tokio", "tracing"):
            for field, value in (("bytes", 101), ("sha256", "9" * 64),
                                 ("git_blob", "8" * 40), ("path", "/different.rlib")):
                with self.subTest(name=name, field=field):
                    self.reject(lambda graph: graph["native"]["dependencies"][name].update({field: value}))
            for field, value in (("package_id", "another-package"), ("features", ["another-feature"]),
                                 ("profile", {"opt_level": "3"}), ("target", {"name": "another-target"})):
                with self.subTest(name=name, field=field):
                    self.reject(lambda graph: graph["native"]["dependency_units"][name].update({field: value}))

    def test_workspace_feature_source_profile_and_compiler_cannot_drift(self):
        for name in oracle.WORKSPACE_CRATES:
            for field, value in (("package_id", "different"), ("features", ["unreviewed"]),
                                 ("profile", {"opt_level": "3"}), ("target", {"name": "wrong"})):
                with self.subTest(name=name, field=field):
                    self.reject(lambda graph: graph["native"]["workspace_compilations"][name]["unit"].update({field: value}))
            for field, value in (("compiler", "/different/rustc"), ("cwd", "/different/source")):
                with self.subTest(name=name, field=field):
                    self.reject(lambda graph: graph["native"]["workspace_compilations"][name]["capture"].update({field: value}))
            self.reject(lambda graph: graph["native"]["workspace_compilations"][name]["source"].update(sha256="0" * 64))

    def test_unexplained_flags_and_link_paths_are_rejected(self):
        mutations = (["--cfg", "unexpected"], ["-C", "overflow-checks=no"],
                     ["-C", "opt-level=3"], ["-L", "native=/unadmitted/archive"],
                     ["-C", "metadata=bb02"], ["--cfg", 'feature="hia-native"'])
        for name in ("codex_utils_time", "codex_protocol"):
            for flags in mutations:
                with self.subTest(name=name, flags=flags):
                    self.reject(lambda graph: graph["native"]["workspace_compilations"][name]["capture"]["argv"].extend(flags))

    def test_native_utility_edge_must_match_actual_manager_unit(self):
        for name, dependency in (("codex_protocol", "codex_utils_time"),
                                 ("codex_utils_time", "codex_utils_hia_native")):
            def change(graph):
                capture = graph["native"]["workspace_compilations"][name]["capture"]
                before = dependency + "=" + capture["externs"][dependency]
                capture["externs"][dependency] = "/wrong-unit.rmeta"
                capture["argv"][capture["argv"].index(before)] = dependency + "=/wrong-unit.rmeta"
            with self.subTest(name=name):
                self.reject(change)

    def test_native_archives_and_exact_selected_units_cannot_be_omitted(self):
        for mode in ("default", "native"):
            for name in oracle.WORKSPACE_CRATES:
                with self.subTest(mode=mode, name=name):
                    self.reject(lambda graph: graph[mode]["workspace_compilations"].pop(name))
            for name in oracle.DIRECT_DEPENDENCIES:
                with self.subTest(mode=mode, name=name):
                    self.reject(lambda graph: graph[mode]["dependencies"].pop(name))
        self.reject(lambda graph: graph["native"].update(native_library_searches=[]))
        self.reject(lambda graph: graph["default"].update(native_library_searches=["native=/unexpected"]))
        self.reject(lambda graph: graph["native"]["dependency_units"]["codex_utils_hia_native"].update(features=[]))
        features = captured_graph()["native"]["dependency_units"]["codex_utils_hia_native"]["features"]
        for feature in features:
            with self.subTest(missing_native_feature=feature):
                self.reject(lambda graph: graph["native"]["dependency_units"]["codex_utils_hia_native"]["features"].remove(feature))
        for feature in ("default", "hia-native", "unreviewed-native-feature"):
            with self.subTest(extra_native_feature=feature):
                self.reject(lambda graph: graph["native"]["dependency_units"]["codex_utils_hia_native"]["features"].append(feature))
        self.reject(lambda graph: graph["native"]["dependency_units"]["serde"]["filenames"].remove(graph["native"]["compiler_externs"]["serde"]))

    def test_compiler_capture_must_name_its_exact_cargo_artifact(self):
        for name in oracle.WORKSPACE_CRATES:
            for flag, replacement in (("--out-dir", "/different/deps"), ("--crate-name", "other_crate")):
                def change(graph):
                    args = graph["native"]["workspace_compilations"][name]["capture"]["argv"]
                    args[args.index(flag) + 1] = replacement
                with self.subTest(name=name, flag=flag):
                    self.reject(change)
        def duplicate(graph):
            capture = graph["native"]["workspace_compilations"]["codex_models_manager"]["capture"]
            capture["argv"] += ["--extern", "serde=" + capture["externs"]["serde"]]
        self.reject(duplicate)


if __name__ == "__main__":
    unittest.main()
