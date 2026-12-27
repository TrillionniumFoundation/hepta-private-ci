"""Reject missing, misprofiled or unexecuted Agentd cases and provider overclaims."""

import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

import test_validate as fixture
import agentd_fixture_policy as policy
import runtime_test_support as runtime
from test_agentd_fixture_inputs import make_inputs


class AgentdProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="hia-agentd-selection-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        repository = Path(__file__).resolve().parents[2]
        for name in policy.SOURCES:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repository / name, target)
        shutil.copyfile(repository / "codex-rs/hepta-agentd/Cargo.toml",
                        self.root / "codex-rs/hepta-agentd/Cargo.toml")
        common = {*policy.REQUIRED, *policy.READ_ONLY, *policy.QUALIFICATION,
                  policy.CHILD, policy.SAME_DOMAIN_CHILD, *policy.EXTERNAL, (policy.PACKAGE, "ordinary_owner_case")}
        self.data, self.paths = {}, {}
        for profile in policy.PROFILES:
            keys = set(common)
            if profile == "production":
                keys.update(policy.PRODUCTION)
            else:
                keys.add((policy.PACKAGE, profile.replace("-", "_") + "_cfg_case"))
            ignored = {policy.CHILD, policy.SAME_DOMAIN_CHILD, *policy.EXTERNAL, policy.HISTORY,
                       *(policy.READ_ONLY if profile == "qualification" else policy.QUALIFICATION)}
            suites = {}
            for binary, name in sorted(keys):
                suite = suites.setdefault(binary, {
                    "binary-id": binary, "package-name": policy.PACKAGE,
                    "status": "listed", "testcases": {}})
                suite["testcases"][name] = {
                    "kind": "test", "ignored": (binary, name) in ignored,
                    "filter-match": {"status": "matches"}}
            self.data[profile] = {"test-count": len(keys), "rust-suites": suites}
            self.paths[profile] = self.root / (profile + ".json")
        self.save()
        self.junit = self.root / "junit.xml"
        self.log = self.root / "stderr"

    def save(self):
        for profile, data in self.data.items():
            self.paths[profile].write_text(json.dumps(data))

    def plan(self):
        return policy.plan_selections({profile: policy.admit_inventory(self.root, path, profile)
                                       for profile, path in self.paths.items()})

    def case(self, profile, key):
        return self.data[profile]["rust-suites"][key[0]]["testcases"][key[1]]

    def result(self, selection, keys=None, skipped=None):
        keys = selection["selected_test_ids"] if keys is None else keys
        skipped = selection["reported_test_skip_count"] if skipped is None else skipped
        binaries = len(selection["skipped_binary_ids"])
        suite = ET.Element("testsuite", tests=str(len(keys)), failures="0", errors="0", skipped="0")
        for binary, name in keys:
            ET.SubElement(suite, "testcase", classname=binary, name=name)
        ET.ElementTree(suite).write(self.junit)
        self.log.write_text(f"Starting {len(keys)} tests ({skipped} tests and {binaries} binaries skipped)\n"
                            f"Summary: {len(keys)} tests run, {len(keys)} passed, {skipped} skipped\n")
        return fixture.validate.junit_result(self.junit, self.log, selection)

    def test_exact_union_runs_history_and_profiles_without_qualifying_providers(self):
        plan = self.plan()
        selected = plan["profiles"]
        self.assertIn(list(policy.HISTORY), selected["production"]["selected_test_ids"])
        self.assertIn(list(policy.PARENT), selected["production"]["selected_test_ids"])
        self.assertIn(list(policy.SAME_DOMAIN_PARENT), selected["production"]["selected_test_ids"])
        self.assertNotIn(list(policy.SAME_DOMAIN_CHILD), plan["offline_test_ids"])
        self.assertEqual([selected[p]["selected_test_count"] for p in policy.PROFILES], [9, 3, 3])
        for key in policy.READ_ONLY:
            self.assertIn(list(key), selected["read-only"]["selected_test_ids"])
        for key in policy.QUALIFICATION:
            self.assertIn(list(key), selected["qualification"]["selected_test_ids"])
        results = {p: self.result(row) for p, row in selected.items()}
        report = policy.admit_coverage(self.root, plan, results)
        self.assertEqual(report["executed_test_count"], 15)
        self.assertEqual(report["excluded_test_ids"], policy.excluded_ids())
        self.assertIs(report["whole_product_qualified"], False)
        self.assertTrue(all(row["qualified"] is False for row in report["provider_obligations"]))

    def test_history_watchdog_and_exclusive_slots_change_only_the_exact_case(self):
        original = self.root / "original-nextest.toml"
        repository = Path(__file__).resolve().parents[2]
        original.write_text((repository / "codex-rs/.config/nextest.toml").read_text())
        before = tomllib.loads(original.read_text())
        output = self.root / "agentd-nextest.toml"
        report = policy.write_configuration(original, output)
        after = tomllib.loads(output.read_text())
        overrides = after["profile"]["local"].pop("overrides")
        if "overrides" in before["profile"]["local"]:
            after["profile"]["local"]["overrides"] = overrides[1:]
        self.assertEqual(after, before)
        self.assertEqual(overrides[:1], [{
            "filter": "binary_id(=" + policy.HISTORY[0] + ") & test(=" + policy.HISTORY[1] + ")",
            "slow-timeout": {"period": "30s", "terminate-after": 20},
            "threads-required": "num-test-threads", "retries": 0}])
        self.assertEqual(report["history_watchdog_seconds"], 600)
        self.assertTrue(report["workloads_and_internal_deadlines_unchanged"])
        with self.assertRaises(FileExistsError):
            policy.write_configuration(original, output)
        original.write_text(original.read_text() +
                            "\n[[profile.local.overrides]]\nfilter='all()'\nretries=1\n")
        extended = self.root / "extended.toml"
        policy.write_configuration(original, extended)
        rules = tomllib.loads(extended.read_text())["profile"]["local"]["overrides"]
        self.assertEqual(rules[0], overrides[0])
        self.assertEqual(rules[-1], {"filter": "all()", "retries": 1})

    def test_source_drift_requires_renewed_review(self):
        for name in policy.SOURCES:
            with self.subTest(source=name):
                path = self.root / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n// changed fixture\n")
                with self.assertRaisesRegex(ValueError, "renewed review"):
                    self.plan()
                path.write_bytes(original)

    def test_writer_feature_changes_are_not_silently_admitted(self):
        path = self.root / "codex-rs/hepta-agentd/Cargo.toml"
        original = path.read_text()
        for before, after in (("default = [\"production-cognitive-write\"]", "default = []"),
                              ("qualification-cognitive-write = [\"production-cognitive-write\"]",
                               "qualification-cognitive-write = []")):
            path.write_text(original.replace(before, after))
            with self.assertRaisesRegex(ValueError, "writer profiles need renewed review"):
                self.plan()
        path.write_text(original)

    def test_missing_mandatory_cases_fail_in_every_compiled_profile(self):
        original = copy.deepcopy(self.data)
        for profile in policy.PROFILES:
            for key in (*policy.REQUIRED, *policy.READ_ONLY, *policy.QUALIFICATION,
                        policy.CHILD, policy.SAME_DOMAIN_CHILD, *policy.EXTERNAL,
                        *(policy.PRODUCTION if profile == "production" else ())):
                with self.subTest(profile=profile, key=key):
                    self.data = copy.deepcopy(original)
                    del self.data[profile]["rust-suites"][key[0]]["testcases"][key[1]]
                    self.data[profile]["test-count"] -= 1
                    self.save()
                    with self.assertRaisesRegex(ValueError, "required Agentd"):
                        self.plan()

    def test_production_process_case_cannot_move_to_another_writer_profile(self):
        original = copy.deepcopy(self.data)
        for profile in ("read-only", "qualification"):
            for binary, name in policy.PRODUCTION:
                with self.subTest(profile=profile, case=name):
                    self.data = copy.deepcopy(original)
                    cases = self.data[profile]["rust-suites"][binary]["testcases"]
                    cases[name] = copy.deepcopy(self.case("production", (binary, name)))
                    self.data[profile]["test-count"] += 1
                    self.save()
                    with self.assertRaisesRegex(ValueError, "different writer profile"):
                        self.plan()

    def test_unknown_ignored_filtered_or_foreign_cases_are_rejected(self):
        original = copy.deepcopy(self.data)
        for change in ("ignored", "filter", "kind", "owner", "binary", "status", "count"):
            with self.subTest(change=change):
                self.data = copy.deepcopy(original)
                suite = self.data["production"]["rust-suites"][policy.PACKAGE]
                case = suite["testcases"]["ordinary_owner_case"]
                if change == "ignored":
                    case["ignored"] = True
                elif change == "filter":
                    case["filter-match"] = {"status": "mismatch", "reason": "expression"}
                elif change == "kind":
                    case["kind"] = "bench"
                elif change == "owner":
                    suite["package-name"] = "codex-other"
                elif change == "binary":
                    suite["binary-id"] = "codex-other"
                elif change == "status":
                    suite["status"] = "skipped"
                else:
                    self.data["production"]["test-count"] += 1
                self.save()
                with self.assertRaises(ValueError):
                    self.plan()

    def test_profile_ignore_semantics_cannot_be_substituted(self):
        original = copy.deepcopy(self.data)
        for profile in policy.PROFILES:
            for key in (policy.CHILD, policy.SAME_DOMAIN_CHILD, *policy.EXTERNAL, policy.HISTORY,
                        *policy.READ_ONLY, *policy.QUALIFICATION):
                with self.subTest(profile=profile, key=key):
                    self.data = copy.deepcopy(original)
                    self.case(profile, key)["ignored"] = not self.case(profile, key)["ignored"]
                    self.save()
                    with self.assertRaisesRegex(ValueError, "ignored identity"):
                        self.plan()

    def test_plan_requires_all_profiles_and_bound_configuration(self):
        rows = {profile: policy.admit_inventory(self.root, path, profile)
                for profile, path in self.paths.items()}
        for missing in policy.PROFILES:
            with self.assertRaisesRegex(ValueError, "three Agentd inventories"):
                policy.plan_selections({p: r for p, r in rows.items() if p != missing})
        for change in ({"feature_arguments": []}, {"profile": "production"},
                       {"source_hashes": {}}, {"compiled_test_count": 0}):
            altered = copy.deepcopy(rows)
            altered["qualification"].update(change)
            with self.assertRaises(ValueError):
                policy.plan_selections(altered)

    def test_junit_requires_each_actual_selected_case_exactly_once(self):
        for selection in self.plan()["profiles"].values():
            keys = selection["selected_test_ids"]
            for changed in (keys[:-1], keys + [keys[0]], keys + [list(policy.CHILD)],
                            keys + [list(policy.SAME_DOMAIN_CHILD)],
                            keys + [[policy.PACKAGE, "unlisted_case"]]):
                with self.assertRaisesRegex(ValueError, "JUnit cases differ"):
                    self.result(selection, changed)
            for skipped in (0, selection["reported_test_skip_count"] + 1):
                with self.assertRaisesRegex(ValueError, "skip count differs"):
                    self.result(selection, skipped=skipped)

    def test_colored_output_keeps_exact_test_and_binary_skip_counts(self):
        for selection in self.plan()["profiles"].values():
            with self.subTest(profile=selection["profile"]):
                expected = self.result(selection)
                skipped = selection["reported_test_skip_count"]
                binaries = len(selection["skipped_binary_ids"])
                text = (f"Starting 1 tests (\x1b[1m{skipped}\x1b[0m tests and "
                        f"\x1b[1m{binaries}\x1b[0m binaries \x1b[33;1mskipped\x1b[0m)\n"
                        f"Summary: \x1b[1m{skipped}\x1b[0m \x1b[33;1mskipped\x1b[0m\n")
                self.log.write_text(text)
                self.assertEqual(fixture.validate.junit_result(self.junit, self.log, selection), expected)
                self.assertEqual(self.log.read_text(), text)
                for before, after, reason in (
                    (f"\x1b[1m{skipped}\x1b[0m \x1b[33;1mskipped", "999 skipped", "skip count differs"),
                    (f"\x1b[1m{skipped}\x1b[0m \x1b[33;1mskipped", "unreported", "skip count differs"),
                    (f"\x1b[1m{binaries}\x1b[0m binaries", "999 binaries", "binary skip count differs"),
                    (f"\x1b[1m{binaries}\x1b[0m binaries", "unreported", "binary skip count differs"),
                ):
                    with self.subTest(changed=before, replacement=after):
                        self.log.write_text(text.replace(before, after))
                        if reason == "binary skip count differs" and binaries == 0 and after == "unreported":
                            self.assertEqual(
                                fixture.validate.junit_result(self.junit, self.log, selection), expected)
                        else:
                            with self.assertRaisesRegex(ValueError, reason):
                                fixture.validate.junit_result(self.junit, self.log, selection)

    def test_result_rejects_provider_overclaim_and_selection_drift(self):
        original = self.plan()["profiles"]["production"]
        for change in ("providers", "whole-product", "source", "count", "duplicate", "profile"):
            with self.subTest(change=change):
                selection = copy.deepcopy(original)
                if change == "providers":
                    selection["provider_obligations"][0]["qualified"] = True
                elif change == "whole-product":
                    selection["whole_product_qualified"] = True
                elif change == "source":
                    selection["source_hashes"] = {}
                elif change == "count":
                    selection["selected_test_count"] -= 1
                elif change == "duplicate":
                    selection["selected_test_ids"].append(selection["selected_test_ids"][0])
                else:
                    selection["profile"] = "unreviewed"
                with self.assertRaises(ValueError):
                    self.result(selection)

    def test_whole_binary_skips_cannot_hide_an_unreviewed_binary(self):
        selection = self.plan()["profiles"]["read-only"]
        self.result(selection)
        original = self.log.read_text()
        for replacement in ("", "999 binaries skipped"):
            self.log.write_text(original.replace(
                str(len(selection["skipped_binary_ids"])) + " binaries skipped", replacement))
            with self.assertRaisesRegex(ValueError, "binary skip count differs"):
                fixture.validate.junit_result(self.junit, self.log, selection)

    def test_final_coverage_rechecks_results_inventory_and_source(self):
        plan = self.plan()
        results = {p: self.result(row) for p, row in plan["profiles"].items()}
        for missing in policy.PROFILES:
            with self.assertRaisesRegex(ValueError, "incomplete Agentd"):
                policy.admit_coverage(self.root, plan, {p: r for p, r in results.items() if p != missing})
        altered = copy.deepcopy(results)
        altered["qualification"]["executed_test_ids"].pop()
        with self.assertRaisesRegex(ValueError, "execution differs"):
            policy.admit_coverage(self.root, plan, altered)
        self.paths["production"].write_text(self.paths["production"].read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "inputs changed"):
            policy.admit_coverage(self.root, plan, results)
        self.save()
        source = self.root / next(iter(policy.SOURCES))
        source.write_text(source.read_text() + "\n// changed after tests\n")
        with self.assertRaisesRegex(ValueError, "renewed review"):
            policy.admit_coverage(self.root, plan, results)

    def test_each_mode_uses_the_same_profile_and_native_is_only_an_added_feature(self):
        plan = self.plan()
        for profile, selection in plan["profiles"].items():
            default = fixture.validate.owner_command(policy.PACKAGE, False, "config", selection)
            native = fixture.validate.owner_command(policy.PACKAGE, True, "config", selection)
            self.assertEqual(native, default + ["--features", policy.PACKAGE + "/hia-native"])
            inventory = policy.inventory_command(profile, False, "config")
            self.assertEqual("--no-default-features" in default, profile == "read-only")
            self.assertEqual("--no-default-features" in inventory, profile == "read-only")
            self.assertEqual(policy.PACKAGE + "/qualification-cognitive-write" in default,
                             profile == "qualification")
            self.assertEqual(default[default.index("--run-ignored") + 1], "all")
            self.assertEqual(inventory[inventory.index("--run-ignored") + 1], "all")
        with self.assertRaisesRegex(ValueError, "compiled profile selection"):
            fixture.validate.owner_command(policy.PACKAGE, False, "config")
        other = fixture.validate.owner_command("codex-unrelated", False, "config")
        self.assertNotIn("-E", other)
        self.assertEqual(other[other.index("--run-ignored") + 1], "all")

    def test_real_nextest_executes_mutually_exclusive_profiles_and_cfg_only_cases(self):
        # A local Rust harness executes profile filtering and frozen process
        # bindings through the real pipeline. It is not an Agentd product receipt.
        workspace = self.root / "codex-rs"
        crate = workspace / "hepta-agentd"
        units = fixture.validate.agentd_test_support.UNITS
        members = ["hepta-agentd", "cli"] + [relative for package, relative in units.items()
                                             if package != policy.PACKAGE]
        (workspace / "Cargo.toml").write_text(
            '[workspace]\nmembers=' + json.dumps(members) + '\nresolver="2"\n')
        for package, relative in units.items():
            if package == policy.PACKAGE:
                continue
            dependency = workspace / relative
            (dependency / "src").mkdir(parents=True)
            (dependency / "Cargo.toml").write_text(
                f'[package]\nname="{package}"\nversion="0.0.0"\nedition="2021"\n'
                '[features]\nhia-native=[]\n')
            (dependency / "src/lib.rs").write_text("// Local feature-closure fixture.\n")
        native_features = ["dep:codex-utils-hia-native"] + [
            package + "/hia-native" for package in units if package != policy.PACKAGE]
        cli = workspace / "cli"
        cli.mkdir()
        (cli / "Cargo.toml").write_text(
            '[package]\nname="codex-cli"\nversion="0.0.0"\nedition="2021"\n'
            '[[bin]]\nname="codex"\npath="main.rs"\n[features]\n'
            'hia-native=["codex-app-server/hia-native"]\n'
            '[dependencies]\ncodex-app-server={path="../app-server"}\n')
        (workspace / "app-server/src/lib.rs").write_text(
            'pub fn native_mode() -> bool { cfg!(feature="hia-native") }\n')
        (cli / "main.rs").write_text(
            'fn main() { assert_eq!(cfg!(feature="hia-native"), codex_app_server::native_mode()); '
            'println!("{}", if cfg!(feature="hia-native") { "1" } else { "0" }); }\n')
        cargo = ('[package]\nname="codex-hepta-agentd"\nversion="0.0.0"\n'
                 'edition="2021"\nautotests=false\n[lib]\npath="fixture/lib.rs"\ndoctest=false\n'
                 '[features]\ndefault = ["production-cognitive-write"]\n'
                 'production-cognitive-write = []\n'
                 'qualification-cognitive-write = ["production-cognitive-write"]\nhia-native='
                 + json.dumps(native_features) + '\n'
                 '[[bin]]\nname="codex-hepta-agentd"\npath="fixture/main.rs"\ntest=false\n'
                 '[dependencies]\n')
        for package, relative in units.items():
            if package != policy.PACKAGE:
                optional = ", optional=true" if package == "codex-utils-hia-native" else ""
                cargo += f'{package}={{path="../{relative}"{optional}}}\n'
        for binary in ("optional_module_restart", "cognitive_product_e2e", "terminal_cell_owner",
                       "native_retrieval_terminal_capture_durable", "cfg_empty"):
            cargo += f'[[test]]\nname="{binary}"\npath="fixture/{binary}.rs"\n'
        (crate / "Cargo.toml").write_text(cargo)
        (crate / "fixture").mkdir()
        (crate / "fixture/main.rs").write_text(
            'fn main() { println!("{}:{}:{}", cfg!(feature="hia-native"), '
            'cfg!(feature="production-cognitive-write"), '
            'cfg!(feature="qualification-cognitive-write")); }\n')
        (crate / "fixture/cfg_empty.rs").write_text("// A compiled target with no cases.\n")
        (crate / "fixture/native_retrieval_terminal_capture_durable.rs").write_text(
            '#[test] fn ' + policy.RETRIEVAL_CAPTURE[1] +
            '() { assert_eq!(cfg!(feature="hia-native"), '
            'std::env::var("HIA_FIXTURE_NATIVE").unwrap()=="1"); }\n'
            'mod same_domain_candidate_loop {\n'
            '#[test] #[ignore] fn cold_child_reopens_admitted_host_and_revalidates_original_selection() { '
            'assert_eq!(std::env::var("HIA_FIXTURE_SAME_DOMAIN_CHILD").unwrap(), "1"); '
            'assert_eq!(cfg!(feature="hia-native"), std::env::var("HIA_FIXTURE_NATIVE").unwrap()=="1"); }\n'
            '#[test] fn same_query_memory_choices_reach_physical_learning_actual_evaluation_and_cold_selected_rank() { '
            'assert!(std::process::Command::new(std::env::current_exe().unwrap())'
            '.args(["--ignored", "--exact", '
            '"same_domain_candidate_loop::cold_child_reopens_admitted_host_and_revalidates_original_selection"])'
            '.env("HIA_FIXTURE_SAME_DOMAIN_CHILD", "1").status().unwrap().success()); }\n'
            '}\n')
        (crate / "fixture/lib.rs").write_text('''
#[cfg(test)] mod cognitive_context { mod core { mod tests {
#[test] fn context_reads_real_owner_content_and_removes_committed_tombstones() {}
#[test] fn final_use_binds_complete_owner_cut_not_only_memory_snapshot() {}
} } }
#[cfg(test)] mod cognitive_retrieval_learning { mod tests {
#[test] fn same_rpc_and_observation_replays_idempotently() {}
} }
#[test] fn ordinary_owner_case() {
    assert_eq!(cfg!(feature="hia-native"), std::env::var("HIA_FIXTURE_NATIVE").unwrap()=="1");
    let output = std::process::Command::new(std::env::var("HEPTA_COGNITIVE_TEST_CODEX_EXE").unwrap())
        .output().unwrap();
    assert!(output.status.success());
    assert_eq!(std::str::from_utf8(&output.stdout).unwrap().trim(),
               std::env::var("HIA_FIXTURE_NATIVE").unwrap());
}
#[cfg(not(feature="production-cognitive-write"))]
#[test] fn read_only_cfg_case() {}
#[cfg(feature="qualification-cognitive-write")]
#[test] fn qualification_cfg_case() {}
''')
        (crate / "fixture/optional_module_restart.rs").write_text(
            '#[test] #[ignore] fn optional_module_process_entrypoint() { '
            'assert_eq!(std::env::var("HIA_FIXTURE_CHILD").unwrap(),"1"); }\n'
            '#[test] fn ' + policy.PARENT[1] + '() { '
            'assert!(std::process::Command::new(std::env::current_exe().unwrap())'
            '.args(["--ignored","--exact","optional_module_process_entrypoint"])'
            '.env("HIA_FIXTURE_CHILD","1").status().unwrap().success()); }\n')
        product = '''
fn source_built_cli() {
    let agentd = std::env::var("CARGO_BIN_EXE_codex-hepta-agentd").unwrap();
    assert_eq!(agentd, std::env::var("CARGO_BIN_EXE_codex_hepta_agentd").unwrap());
    let output = std::process::Command::new(agentd).output().unwrap();
    assert!(output.status.success());
    assert_eq!(std::str::from_utf8(&output.stdout).unwrap().trim(),
        format!("{}:{}:{}", cfg!(feature="hia-native"), cfg!(feature="production-cognitive-write"),
            cfg!(feature="qualification-cognitive-write")));
    let output = std::process::Command::new(std::env::var("HEPTA_COGNITIVE_TEST_CODEX_EXE").unwrap())
        .output().unwrap();
    assert!(output.status.success());
    assert_eq!(std::str::from_utf8(&output.stdout).unwrap().trim(),
               std::env::var("HIA_FIXTURE_NATIVE").unwrap());
}
'''
        for _, name in policy.READ_ONLY:
            product += ('#[test] #[cfg_attr(feature="qualification-cognitive-write",ignore)] '
                        f'fn {name}() {{ source_built_cli(); assert!(!cfg!(feature="production-cognitive-write")); }}\n')
        for _, name in policy.QUALIFICATION:
            product += ('#[test] #[cfg_attr(not(feature="qualification-cognitive-write"),ignore)] '
                        f'fn {name}() {{ source_built_cli(); assert!(cfg!(feature="qualification-cognitive-write")); }}\n')
        for _, name in policy.PRODUCTION:
            module, function = name.split("::", 1)
            product += (
                '#[cfg(all(feature="production-cognitive-write", '
                'not(feature="qualification-cognitive-write")))] '
                f'mod {module} {{ #[test] fn {function}() {{ '
                'super::source_built_cli(); '
                'assert!(cfg!(feature="production-cognitive-write")); '
                'assert!(!cfg!(feature="qualification-cognitive-write")); } }\n')
        for _, name in policy.EXTERNAL:
            product += f'#[test] #[ignore] fn {name}() {{ panic!("provider must remain unqualified"); }}\n'
        (crate / "fixture/cognitive_product_e2e.rs").write_text(product)
        # Only this exact test may exceed the fixture's ordinary 200ms deadline.
        (crate / "fixture/terminal_cell_owner.rs").write_text(
            '#[test] #[ignore] fn ' + policy.HISTORY[1] +
            '() { std::thread::sleep(std::time::Duration::from_millis(350)); }\n')
        (self.root / "scripts").mkdir()
        shutil.copyfile(Path(__file__).resolve().parents[2] / "scripts/run-nextest.py",
                        self.root / "scripts/run-nextest.py")
        (workspace / "justfile").write_text(
            'set positional-arguments\ntest *args:\n    python3 ../scripts/run-nextest.py "$@"\n')
        (workspace / ".config").mkdir()
        (workspace / ".config/nextest.toml").write_text(
            '[profile.default]\nslow-timeout={period="100ms",terminate-after=2}\n'
            '[profile.default.junit]\npath="junit.xml"\n'
            '[profile.local]\ninherits="default"\n[profile.local.junit]\npath="junit.xml"\n')
        subprocess.run(["cargo", "generate-lockfile"], cwd=workspace, check=True,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        evidence = tempfile.TemporaryDirectory(prefix="hia-agentd-runtime-")
        self.addCleanup(evidence.cleanup)
        def prepare_harness_cli(run, repo, native, environment, dependencies):
            # Keep real compilation, feature selection, artifact retention and
            # CLI input admission without inventing a native policy receipt for
            # the zero-dependency fixture.
            environment = dict(environment)
            for name in (runtime.CLI_ENVIRONMENT, "RUSTC_WRAPPER",
                         "RUSTC_WORKSPACE_WRAPPER", "CODEX_HIA_SIMILAR_POLICY_CONFIG"):
                environment.pop(name, None)
            mode = "native" if native else "default"
            snapshot = run.output / "agentd-codex" / mode / "codex"

            def admit(item):
                result = runtime.bind_codex_cli(
                    repo, Path(item["stdout"]), Path(environment["CARGO_TARGET_DIR"]),
                    native, snapshot)
                return {**result, "qualification_scope": "zero-dependency-nextest-harness",
                        "native_policy_qualified": False}

            built = run.stage(mode + "-agentd-codex-build", runtime.codex_cli_command(native),
                              cwd=repo / "codex-rs", env=environment,
                              depends=dependencies, check=admit)
            if built["status"] == "passed":
                environment[runtime.CLI_ENVIRONMENT] = built["result"]["executable"]
                run.summary["external_artifact_hashes"].update(built["result"]["input_hashes"])
            return environment, built

        support = fixture.validate.agentd_test_support
        native_cli_cargo_log = support.native_cli_cargo_log
        # The zero-dependency owner harness exercises real Cargo/nextest and
        # fixture custody, but has no generation-engine implementation. Keep
        # its small pinned inputs explicit and mock only the engine probe.
        input_repo, input_environment, _, input_doc = make_inputs(self.root / "canonical", self.root)
        shutil.copytree(input_repo / "scripts", self.root / "scripts", dirs_exist_ok=True)
        inspect_output = support.fixture_inputs.encoded(input_doc["binding"])
        host_output = support.fixture_inputs.encoded({"sys_version": "zero-dependency-harness",
            "sys_prefix": "/host/python", "sys_base_prefix": "/host/python",
            "sys_executable": input_doc["runtime"]["python"], "platform": "test harness",
            "machine": "test harness", "isolated": 1, "no_site": 1, "dont_write_bytecode": True})

        def harness_native_cli_cargo_log(cli):
            # This zero-dependency fixture has no native policy qualification.
            # Production still rejects it; only this test supplies its real log.
            self.assertEqual(cli["result"]["qualification_scope"],
                             "zero-dependency-nextest-harness")
            self.assertIs(cli["result"]["native_policy_qualified"], False)
            self.assertEqual(cli["result"]["mode"], "native")
            self.assertIn("hia-native", cli["result"]["features"])
            with self.assertRaisesRegex(KeyError, "native_policy"):
                native_cli_cargo_log(cli)
            cargo_log = Path(cli["stdout"])
            self.assertEqual(support.file_record(cargo_log)["sha256"],
                             cli["result"]["input_hashes"][str(cargo_log)])
            return cargo_log

        for native in (False, True):
            output = Path(evidence.name) / ("native" if native else "default")
            output.mkdir()
            run = fixture.validate.Run(output)
            config = output / "nextest.toml"
            fixture.validate.write_nextest_configuration(self.root, config, output / "nextest")
            environment = {**os.environ, "CARGO_TERM_COLOR": "always",
                           "HIA_FIXTURE_NATIVE": "1" if native else "0",
                           "HEPTA_COGNITIVE_TEST_CODEX_EXE": "/unrecorded/cli-must-not-be-used"}
            environment.update(input_environment)
            with (patch.object(fixture.validate, "prepare_codex_cli", prepare_harness_cli),
                  patch.object(support.fixture_inputs, "inspect", return_value=inspect_output),
                  patch.object(support.fixture_inputs, "host_facts", return_value=host_output),
                  patch.object(support, "native_cli_cargo_log", side_effect=harness_native_cli_cargo_log)
                  as harness_log):
                fixture.validate.owner_tests(run, self.root, [{"package": policy.PACKAGE}],
                                             native, config, environment, ())
            self.assertEqual(harness_log.call_count, len(policy.PROFILES) if native else 0)
            failures = [{"name": item["name"], "error": item.get("error"),
                         "stderr": Path(item["stderr"]).read_text()[-4000:] if "stderr" in item else ""}
                        for item in run.summary["stages"] if item["status"] == "failed"]
            self.assertEqual(run.finish(), 0, failures)
            coverage = run.summary["stages"][-1]["result"]
            self.assertEqual(coverage["executed_test_count"], 15)
            self.assertEqual(coverage["excluded_test_ids"], policy.excluded_ids())
            self.assertIs(coverage["whole_product_qualified"], False)
            built = next(row for row in run.summary["stages"] if row["name"].endswith("-agentd-codex-build"))
            self.assertEqual("hia-native" in built["result"]["features"], native)
            self.assertEqual(built["result"]["qualification_scope"],
                             "zero-dependency-nextest-harness")
            self.assertIs(built["result"]["native_policy_qualified"], False)
            self.assertNotIn("native_policy", built["result"])
            self.assertIn(built["result"]["executable"], run.summary["external_artifact_hashes"])
            production = next(row for row in run.summary["stages"]
                              if row["name"].endswith(policy.PACKAGE + "-production"))
            history = next(case for case in ET.parse(production["result"]["junit"]).iter("testcase")
                           if case.get("name") == policy.HISTORY[1])
            self.assertGreaterEqual(float(history.get("time")), 0.3)
            prefix = ("native-" if native else "default-") + policy.PACKAGE
            planned = next(row["result"] for row in run.summary["stages"]
                           if row["name"] == prefix + "-offline-plan")
            for profile in policy.PROFILES:
                post = next(row["result"] for row in run.summary["stages"]
                            if row["name"] == prefix + "-" + profile + "-support-posthash")
                self.assertEqual(post["runtime"]["actual_bound_tests"],
                                 planned["profiles"][profile]["selected_test_count"])
            transport = output / "transported"
            for directory in ("logs", "reports", "agentd-fixture-inputs"):
                shutil.copytree(output / directory, transport / directory)
            target = Path(run.summary["cargo_targets"]["native" if native else "default"])
            target.rename(target.with_name(target.name + "-unavailable"))
            (output / "agentd-process-support").rename(output / "retired-process-support")
            (output / "agentd-fixture-inputs").rename(output / "retired-fixture-inputs")
            fixture.validate.validation_matrix.check_evidence(self.root, transport, {
                "stages": run.summary["stages"],
                "plan": {"consumer_modes": ["native" if native else "default"], "reports": {},
                         "junit": {prefix + "-" + profile: {
                             "package": policy.PACKAGE, "mode": "native" if native else "default",
                             "profile": profile} for profile in policy.PROFILES}}})


if __name__ == "__main__":
    unittest.main()
