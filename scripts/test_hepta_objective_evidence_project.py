import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/hepta-objective-evidence-project.py"
SOURCE = "1" * 40
TREE = "2" * 40
LOG_BYTES = b"observed fixture output\n"
LOG = hashlib.sha256(LOG_BYTES).hexdigest()
BASE = "5" * 40
SPEC = importlib.util.spec_from_file_location("projector", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def current_state() -> dict:
    return {
        "schema": "hepta.objective-compiler-current-state.v2",
        "schemaVersion": 2,
        "module": "objective.compiler",
        "implementationState": {
            "core": "source_complete",
            "productComposition": "source_composed_durable_proof_bound_not_activated",
            "semanticHardening": "source_complete_pending_exact_candidate_receipts",
            "qualificationEvidence": "dynamic_receipt_projection_required",
            "independentAcceptance": "external_receipt_required",
            "canaryPromotionRollback": "source_policy_not_activated",
        },
        "truth": {
            "productionImplementation": False,
            "accepted": False,
            "activated": False,
            "released": False,
        },
        "evidenceProjection": {
            "schema": "hepta.objective-evidence-projection.v2",
            "producer": "scripts/hepta-objective-evidence-project.py",
            "dynamicClaims": [
                "sourceHeadQualification",
                "syntheticMergeQualification",
                "targetHostMeasurement",
            ],
            "manualPassFieldsForbidden": True,
        },
        "requiredChecks": ["source", "merge"],
        "externalGates": ["independent acceptance"],
    }


def exact_log_bytes(name: str) -> bytes:
    if name == "agentd-signed-product":
        names = MODULE.qualification_contract().SIGNED_PRODUCT_REQUIRED_CASES
        output = "".join(f"PASS [ 0.001s] package {case}\n" for case in names)
        output += f"Summary [ 0.010s] {len(names)} tests run: {len(names)} passed, 4 skipped\n"
        return output.encode()
    return LOG_BYTES


def candidate(kind: str, exit_code: int = 0) -> dict:
    return {
        "kind": kind,
        "clean": True,
        "tree": TREE,
        "commit": SOURCE
        if kind == "source-head"
        else MODULE.synthetic_commit_identity(TREE, BASE, SOURCE),
        "checks": [
            {
                "name": name,
                "argv": argv,
                "status": "completed",
                "exitCode": exit_code,
                "log": f"{name}.log",
                "logSha256": hashlib.sha256(exact_log_bytes(name)).hexdigest(),
            }
            for name, argv in MODULE.qualification_commands().items()
        ],
    }


def resources() -> dict:
    return {
        "schema": "hepta.objective-command-resource-observation.v1",
        "scope": "one isolated fixture command process tree",
        "peakResidentSetBytes": 4096,
        "userCpuNanoseconds": 10,
        "systemCpuNanoseconds": 5,
        "wallNanoseconds": 20,
        "minorPageFaults": 1,
        "majorPageFaults": 0,
        "voluntaryContextSwitches": 1,
        "involuntaryContextSwitches": 0,
    }


def workload_measurement(workload: str) -> dict:
    distribution = {"p50": 10, "p95": 20, "p99": 30}
    value = {
        "schema": "hepta.objective-target-measurement.v1",
        "path": workload,
        "samples": 3,
        "latencyNanoseconds": distribution,
    }
    if workload == "ordinary_authenticated_admission_compile":
        value.update(
            {
                "phaseLatencyNanoseconds": {
                    name: distribution
                    for name in (
                        "coldProfileValidation",
                        "warmAuthenticatedAdmission",
                        "nativeCompile",
                        "protocolEncode",
                        "protocolDecode",
                    )
                },
                "staticProfileReuseKey": {
                    "profileDigest": "profile",
                    "profileRevision": 1,
                    "compilerContractDigest": "contract",
                },
                "dynamicAuthorizationCached": False,
            }
        )
    elif workload == "maximum_conflict_extraction":
        value.update(constraintAtoms=256, oracleCallsPerSample=257)
    else:
        value.update(
            {
                "schema": "hepta.objective-product-target-measurement.v1",
                "phaseLatencyNanoseconds": {
                    name: distribution
                    for name in (
                        "signedIngressCompileDurableAppendCheckpointAndAgentdHandoff",
                        "compiledPublicationAndAgentdHandoff",
                        "contextAttachment",
                        "currentFinalUseProviderAndTerminalObservation",
                    )
                },
                "atomicOwnerBoundaryNotSplit": True,
                "executionSamples": 2,
                "executionLatencyNanoseconds": distribution,
                "exactReplayNanoseconds": 10,
                "executionExactReplayNanoseconds": 15,
                "restartReadyNanoseconds": 60,
                "physicalProviderSends": 2,
                "terminalObservations": 2,
                "durableCheckpointSequence": 5,
            }
        )
    return value


def native_metadata(workload: str) -> tuple[dict, dict]:
    product = workload == "signed_objective_daemon_round_trip"
    package = "codex-hepta-agentd" if product else "codex-hepta-objective"
    workspace = "/fixture/source/codex-rs"
    package_root = workspace + "/" + package.removeprefix("codex-")
    package_id = "path+file://" + package_root + "#0.0.0"
    binary_id = package + ("::objective_product_e2e" if product else "")
    cargo = {
        "workspace_root": workspace,
        "target_directory": "/fixture/target",
        "packages": [
            {
                "name": package,
                "id": package_id,
                "manifest_path": package_root + "/Cargo.toml",
            }
        ],
    }
    binaries = {
        "rust-build-meta": {"target-directory": "/fixture/target"},
        "rust-binaries": {
            binary_id: {
                "binary-id": binary_id,
                "binary-name": "objective_product_e2e"
                if product
                else "codex_hepta_objective",
                "package-id": package_id,
                "kind": "test" if product else "lib",
                "binary-path": "/fixture/test",
            }
        },
    }
    return cargo, binaries


def nextest_success_output(test: str, binary_id: str = "package") -> str:
    return (
        f"PASS [ 0.001s] {binary_id} {test}\n"
        "Summary [ 0.002s] 1 test run: 1 passed, 12 skipped\n"
    )


def native_transcripts(workload: str) -> dict[str, str]:
    product = workload == "signed_objective_daemon_round_trip"
    requested = {
        "ordinary_authenticated_admission_compile": "measurement_ordinary_admission_compile_v1",
        "maximum_conflict_extraction": "measurement_conflict_extraction_v1",
        "signed_objective_daemon_round_trip": "measurement_signed_objective_daemon_round_trip",
    }[workload]
    cargo, binaries = native_metadata(workload)
    binary_id, binary = next(iter(binaries["rust-binaries"].items()))
    test = "module::" + requested
    output = (
        ("OBJECTIVE_PRODUCT_MEASUREMENT=" if product else "OBJECTIVE_MEASUREMENT=")
        + json.dumps(workload_measurement(workload))
        + "\n"
        + nextest_success_output(test, binary_id)
    )
    package_root = str(Path(cargo["packages"][0]["manifest_path"]).parent)
    source = package_root + (
        "/tests/objective_product_e2e.rs" if product else "/src/lib.rs"
    )
    cargo_json = json.dumps(cargo, sort_keys=True) + "\n"
    binaries_json = json.dumps(binaries, sort_keys=True) + "\n"
    return {
        "cargoArtifactMessages": json.dumps(
            {
                "reason": "compiler-artifact",
                "package_id": cargo["packages"][0]["id"],
                "executable": "/fixture/test",
                "target": {
                    "name": binary["binary-name"],
                    "kind": [binary["kind"]],
                    "src_path": source,
                },
                "profile": {"test": True},
            }
        )
        + "\n",
        "cargoMetadata": cargo_json,
        "cargoMetadataOutput": cargo_json,
        "binariesMetadata": binaries_json,
        "binariesMetadataOutput": binaries_json,
        "testList": test + ": test\n",
        "executionOutput": output,
        "processOutput": output
        + "OBJECTIVE_PROCESS_RESOURCE="
        + json.dumps(resources())
        + "\n",
    }


def native_fixture(workload: str) -> dict:
    product = workload == "signed_objective_daemon_round_trip"
    package = "codex-hepta-agentd" if product else "codex-hepta-objective"
    target = "objective_product_e2e" if product else None
    logs = native_transcripts(workload)
    test = logs["testList"].removesuffix(": test\n")
    directory = Path("native-fixtures") / test.removeprefix("module::")
    original_directory = Path("/fixture/evidence") / directory
    cargo, binaries = native_metadata(workload)
    binary_id = next(iter(binaries["rust-binaries"]))
    cargo_path = str(original_directory / "cargo-metadata.json")
    binaries_path = str(original_directory / "binaries-metadata.json")
    cargo_argv = ["cargo", "metadata", "--format-version=1", "--locked"]
    binaries_argv = [
        "cargo",
        "nextest",
        "list",
        "--locked",
        "--cargo-profile",
        "release",
        "-p",
        package,
        *(["--test", target] if product else ["--lib"]),
        "--list-type",
        "binaries-only",
        "--message-format",
        "json",
    ]
    native = {
        "schema": "hepta.objective-native-fixture.v2",
        "sourceCommit": SOURCE,
        "sourceTree": TREE,
        "package": package,
        "target": target,
        "exitCode": 0,
        "artifactsUnchangedAfterExecution": True,
        "buildCostsExcludedFromFixtureResources": True,
        "fixtureIncludesNextestRunnerOverhead": True,
        "nativeFfiQualificationProved": False,
        "artifacts": [{"path": "/fixture/test", "sha256": LOG, "sizeBytes": 42}],
        "executable": "/fixture/test",
        "testName": test,
        "binaryId": binary_id,
        "executionCommand": [
            "just",
            "test",
            "--run-ignored",
            "only",
            "--no-capture",
            "--test-threads",
            "1",
            "--retries",
            "0",
            "--no-tests",
            "fail",
            "--cargo-metadata",
            cargo_path,
            "--binaries-metadata",
            binaries_path,
            "-E",
            f"binary_id(={binary_id}) & test(={test})",
        ],
        "buildCommand": [
            "just",
            "test",
            "--locked",
            "--cargo-profile",
            "release",
            "-p",
            package,
            *(["--test", target] if product else ["--lib"]),
            "--no-run",
            "--cargo-message-format=json",
        ],
        "cargoMetadataCommand": cargo_argv,
        "binariesMetadataCommand": binaries_argv,
        "retainedLogs": {
            key: str(directory / filename)
            for key, filename in (
                ("cargoArtifactMessages", "cargo-artifacts.log"),
                ("cargoMetadata", "cargo-metadata.json"),
                ("cargoMetadataOutput", "cargo-metadata.log"),
                ("binariesMetadata", "binaries-metadata.json"),
                ("binariesMetadataOutput", "binaries-metadata.log"),
                ("testList", "test-list.log"),
                ("executionOutput", "execution.log"),
                ("processOutput", "process.log"),
            )
        },
    }
    for key in (
        "cargoArtifactMessages",
        "cargoMetadataOutput",
        "binariesMetadataOutput",
        "testList",
        "executionOutput",
        "processOutput",
    ):
        native[key + "Sha256"] = hashlib.sha256(logs[key].encode()).hexdigest()
    for key, path in (
        ("cargoMetadata", cargo_path),
        ("binariesMetadata", binaries_path),
    ):
        native[key] = {
            "path": path,
            "sha256": hashlib.sha256(logs[key].encode()).hexdigest(),
            "sizeBytes": len(logs[key].encode()),
        }
    return native


def target_receipt() -> dict:
    paths = (
        "ordinary_authenticated_admission_compile",
        "maximum_conflict_extraction",
        "signed_objective_daemon_round_trip",
    )
    return {
        "schema": "hepta.objective-target-host-evidence.v2",
        "sourceCommit": SOURCE,
        "sourceTree": TREE,
        "workflowRunId": "18",
        "workflowRunAttempt": "1",
        "workflowCommit": "4" * 40,
        "workflowRef": "workflow@refs/heads/test",
        "hostProfileId": "ci-host",
        "measurements": [
            {
                **workload_measurement(path),
                "harnessWallNanoseconds": 20,
                "fixtureProcessResources": resources(),
                "nativeFixture": native_fixture(path),
            }
            for path in paths
        ],
        "interpretation": {
            "fixtureResourcesIsolatedByFreshHelperProcess": True,
            "buildCostsExcludedFromFixtureResources": True,
            "nativeArtifactsBoundBeforeAndAfterExecution": True,
            "fixtureIncludesNextestRunnerOverhead": True,
            "nativeFfiQualificationProved": False,
            "memoryIsNotPerInternalPhaseAllocation": True,
            "dynamicAuthorizationCachingAllowed": False,
            "atomicAppendCheckpointHandoffBoundaryPreserved": True,
        },
    }


def write_target_logs(root: Path) -> None:
    for item in target_receipt()["measurements"]:
        logs = native_transcripts(item["path"])
        for key, relative in item["nativeFixture"]["retainedLogs"].items():
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(logs[key].encode())


class EvidenceProjectionTest(unittest.TestCase):
    def run_projection(
        self,
        exact: dict | None,
        target: dict | None,
        state: dict | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], dict | None, bytes]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            state_value = current_state() if state is None else state
            state_bytes = (json.dumps(state_value) + "\n").encode()
            (root / "state.json").write_bytes(state_bytes)
            argv = [
                sys.executable,
                str(SCRIPT),
                "--source-commit",
                SOURCE,
                "--source-tree",
                TREE,
                "--current-state",
                str(root / "state.json"),
                "--output",
                str(root / "projection.json"),
            ]
            if exact is not None:
                for kind in ("source-head", "synthetic-merge"):
                    directory = root / kind
                    directory.mkdir()
                    for name in MODULE.qualification_commands():
                        (directory / f"{name}.log").write_bytes(exact_log_bytes(name))
                (root / "exact.json").write_text(json.dumps(exact), encoding="utf-8")
                argv += ["--exact-execution", str(root / "exact.json")]
            if target is not None:
                write_target_logs(root)
                (root / "target.json").write_text(json.dumps(target), encoding="utf-8")
                argv += ["--target-measurement", str(root / "target.json")]
            completed = subprocess.run(argv, text=True, capture_output=True)
            output = root / "projection.json"
            return (
                completed,
                json.loads(output.read_text()) if output.exists() else None,
                state_bytes,
            )

    def test_projects_receipts_without_promoting_acceptance(self) -> None:
        exact = {
            "schema": "hepta.objective.exact-execution.v1",
            "sourceClean": True,
            "mergeBase": BASE,
            "selectedTargetHostAccepted": False,
            "independentAcceptance": False,
            "activated": False,
            "released": False,
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "runId": "17",
            "runAttempt": "1",
            "workflowCommit": "4" * 40,
            "workflowRef": "workflow@refs/heads/test",
            "candidates": [candidate("source-head"), candidate("synthetic-merge")],
            "checksPassed": True,
            "errors": [],
        }
        completed, value, state_bytes = self.run_projection(exact, target_receipt())
        self.assertEqual(completed.returncode, 0, completed.stderr)
        assert value is not None
        self.assertEqual(value["status"]["sourceHeadQualification"], "passed")
        self.assertEqual(value["status"]["syntheticMergeQualification"], "passed")
        self.assertEqual(value["status"]["targetHostMeasurement"], "observed")
        self.assertEqual(
            value["executionEvidence"]["targetHostMeasurement"]["runId"], "18"
        )
        self.assertEqual(
            value["sourceState"]["artifactSha256"],
            hashlib.sha256(state_bytes).hexdigest(),
        )
        self.assertEqual(
            value["truth"],
            {
                "productionImplementation": False,
                "accepted": False,
                "activated": False,
                "released": False,
            },
        )

    def test_incomplete_candidate_is_failed_not_passed(self) -> None:
        exact = {
            "schema": "hepta.objective.exact-execution.v1",
            "sourceClean": True,
            "mergeBase": BASE,
            "selectedTargetHostAccepted": False,
            "independentAcceptance": False,
            "activated": False,
            "released": False,
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "candidates": [candidate("source-head", 1)],
            "checksPassed": False,
            "errors": ["observed failure"],
        }
        completed, value, _ = self.run_projection(exact, None)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        assert value is not None
        self.assertEqual(value["status"]["sourceHeadQualification"], "failed")
        self.assertEqual(value["status"]["syntheticMergeQualification"], "failed")
        self.assertFalse(value["executionEvidence"]["exactExecution"]["checksPassed"])

    def test_checks_passed_cannot_disagree_with_observed_checks(self) -> None:
        exact = {
            "schema": "hepta.objective.exact-execution.v1",
            "sourceClean": True,
            "mergeBase": BASE,
            "selectedTargetHostAccepted": False,
            "independentAcceptance": False,
            "activated": False,
            "released": False,
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "candidates": [candidate("source-head"), candidate("synthetic-merge")],
            "checksPassed": False,
            "errors": [],
        }
        completed, value, _ = self.run_projection(exact, None)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

    def test_source_identity_mismatch_refuses_projection(self) -> None:
        exact = {
            "schema": "hepta.objective.exact-execution.v1",
            "sourceClean": True,
            "mergeBase": BASE,
            "selectedTargetHostAccepted": False,
            "independentAcceptance": False,
            "activated": False,
            "released": False,
            "sourceCommit": "9" * 40,
            "sourceTree": TREE,
            "candidates": [],
            "checksPassed": False,
            "errors": [],
        }
        completed, value, _ = self.run_projection(exact, None)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

    def test_exact_projection_rejects_mixed_source_and_incomplete_command_evidence(
        self,
    ) -> None:
        baseline = {
            "schema": "hepta.objective.exact-execution.v1",
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "sourceClean": True,
            "mergeBase": BASE,
            "selectedTargetHostAccepted": False,
            "independentAcceptance": False,
            "activated": False,
            "released": False,
            "checksPassed": True,
            "errors": [],
            "candidates": [candidate("source-head"), candidate("synthetic-merge")],
        }
        mutations = [
            lambda r: r["candidates"][0].update(commit="9" * 40),
            lambda r: r["candidates"][0].update(tree="9" * 40),
            lambda r: r["candidates"][1].update(commit="9" * 40),
            lambda r: r.update(mergeBase="9" * 40),
            lambda r: r.update(sourceClean=False),
            lambda r: r.update(checksPassed=1),
            lambda r: r.update(errors=None),
            lambda r: r.update(activated=True),
            lambda r: r["candidates"][0]["checks"].pop(),
            lambda r: r["candidates"][0]["checks"].append(
                r["candidates"][0]["checks"][0]
            ),
            lambda r: r["candidates"][0]["checks"][0].update(argv=["true"]),
            lambda r: r["candidates"][0]["checks"][0].update(exitCode=False),
            lambda r: r["candidates"][0]["checks"][0].update(logSha256="f" * 64),
            lambda r: r["candidates"][0]["checks"][0].update(log="../arbitrary.log"),
        ]
        for index, mutation in enumerate(mutations):
            exact = copy.deepcopy(baseline)
            mutation(exact)
            completed, value, _ = self.run_projection(exact, None)
            with self.subTest(index=index):
                self.assertNotEqual(completed.returncode, 0)
                self.assertIsNone(value)

    def test_exact_candidate_requires_actual_unchanged_log_files(self) -> None:
        receipt = {
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "sourceClean": True,
            "mergeBase": BASE,
            "candidates": [candidate("source-head")],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            phase = root / "source-head"
            phase.mkdir()
            for name in MODULE.qualification_commands():
                (phase / f"{name}.log").write_bytes(exact_log_bytes(name))
            self.assertEqual(
                MODULE.candidate_state(receipt, "source-head", root), "passed"
            )
            log = phase / "format.log"
            log.write_bytes(b"changed")
            self.assertEqual(
                MODULE.candidate_state(receipt, "source-head", root), "failed"
            )
            log.unlink()
            self.assertEqual(
                MODULE.candidate_state(receipt, "source-head", root), "failed"
            )
            target = root / "elsewhere.log"
            target.write_bytes(LOG_BYTES)
            log.symlink_to(target)
            self.assertEqual(
                MODULE.candidate_state(receipt, "source-head", root), "failed"
            )

    def test_signed_product_projection_rechecks_rehashed_test_counts(self) -> None:
        receipt = {
            "sourceCommit": SOURCE,
            "sourceTree": TREE,
            "sourceClean": True,
            "mergeBase": BASE,
            "candidates": [candidate("source-head")],
        }
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            phase = root / "source-head"
            phase.mkdir()
            for name in MODULE.qualification_commands():
                (phase / f"{name}.log").write_bytes(exact_log_bytes(name))
            self.assertEqual(
                MODULE.candidate_state(receipt, "source-head", root), "passed"
            )
            check = next(
                item
                for item in receipt["candidates"][0]["checks"]
                if item["name"] == "agentd-signed-product"
            )
            for output in (
                b"",
                b"test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 191 filtered out; finished in 0.01s\n",
                b"test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 187 filtered out; finished in 0.01s\n",
                b"test result: ok. 5 passed; 0 failed; 1 ignored; 0 measured; 185 filtered out; finished in 0.01s\n",
                exact_log_bytes("agentd-signed-product") * 2,
            ):
                with self.subTest(output=output):
                    (phase / check["log"]).write_bytes(output)
                    check["logSha256"] = hashlib.sha256(output).hexdigest()
                    self.assertEqual(
                        MODULE.candidate_state(receipt, "source-head", root), "failed"
                    )

    def test_static_manifest_cannot_embed_dynamic_pass_fields(self) -> None:
        state = current_state()
        state["implementationState"]["currentHeadQualification"] = "passed"
        completed, value, _ = self.run_projection(None, target_receipt(), state)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

    def test_static_manifest_rejects_top_level_and_contract_pass_injection(
        self,
    ) -> None:
        spec = importlib.util.spec_from_file_location(
            "objective_static_state",
            SCRIPT.with_name("hepta-objective-current-state.py"),
        )
        static_state = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(static_state)
        for location in (None, "evidenceProjection"):
            state = current_state()
            (state if location is None else state[location])["checksPassed"] = True
            with self.subTest(location=location):
                with self.assertRaises(ValueError):
                    static_state.validate(state)
                completed, value, _ = self.run_projection(None, target_receipt(), state)
                self.assertNotEqual(completed.returncode, 0)
                self.assertIsNone(value)

    def test_target_receipt_requires_all_workloads_and_isolated_resources(self) -> None:
        target = target_receipt()
        target["measurements"].pop()
        completed, value, _ = self.run_projection(None, target)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

        target = target_receipt()
        del target["measurements"][0]["fixtureProcessResources"]
        completed, value, _ = self.run_projection(None, target)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

    def test_native_evidence_rejects_wrong_source_missing_digest_and_build_in_sample(
        self,
    ) -> None:
        for field, invalid in (
            ("sourceCommit", "9" * 40),
            ("sourceTree", "9" * 40),
            ("exitCode", True),
            ("exitCode", 1),
            ("artifacts", []),
            ("executionOutputSha256", "missing"),
            ("artifactsUnchangedAfterExecution", False),
            ("buildCostsExcludedFromFixtureResources", False),
            ("nativeFfiQualificationProved", True),
            ("executionCommand", ["cargo", "test"]),
            ("buildCommand", ["cargo", "test"]),
        ):
            target = target_receipt()
            target["measurements"][0]["nativeFixture"][field] = invalid
            completed, value, _ = self.run_projection(None, target)
            with self.subTest(field=field, invalid=invalid):
                self.assertNotEqual(completed.returncode, 0)
                self.assertIsNone(value)
        for legacy in (True, False):
            target = target_receipt()
            if legacy:
                target["schema"] = "hepta.objective-target-host-evidence.v1"
            else:
                del target["measurements"][0]["nativeFixture"]
            completed, value, _ = self.run_projection(None, target)
            self.assertNotEqual(completed.returncode, 0)
            self.assertIsNone(value)

    def test_target_projection_rejects_receipt_metadata_drift_and_workload_substitution(
        self,
    ) -> None:
        mutations = (
            lambda r: r["measurements"][0].pop("samples"),
            lambda r: r["measurements"][0].pop("phaseLatencyNanoseconds"),
            lambda r: r["measurements"][0].update(samples=True),
            lambda r: r["measurements"][1].update(oracleCallsPerSample=256),
            lambda r: r["measurements"][2].update(physicalProviderSends=0),
            lambda r: r["measurements"][2].update(terminalObservations=0),
            lambda r: r["measurements"][2].update(durableCheckpointSequence=0),
            lambda r: r["measurements"][0].update(harnessWallNanoseconds=21),
            lambda r: r["measurements"][0]["fixtureProcessResources"].update(
                peakResidentSetBytes=0
            ),
            lambda r: r["measurements"][1].update(
                nativeFixture=r["measurements"][0]["nativeFixture"]
            ),
            lambda r: r.update(hostProfileId=""),
        )
        for index, mutation in enumerate(mutations):
            target = target_receipt()
            mutation(target)
            completed, value, _ = self.run_projection(None, target)
            with self.subTest(index=index):
                self.assertNotEqual(completed.returncode, 0)
                self.assertIsNone(value)

    def test_target_projection_requires_actual_unchanged_transcripts(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "target.json"
            target = target_receipt()
            path.write_text(json.dumps(target), encoding="utf-8")
            write_target_logs(root)
            self.assertTrue(
                MODULE.target_projection(path, SOURCE, TREE)["measurementObserved"]
            )
            log = (
                root
                / target["measurements"][0]["nativeFixture"]["retainedLogs"][
                    "processOutput"
                ]
            )
            original = log.read_bytes()
            log.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                MODULE.target_projection(path, SOURCE, TREE)
            log.unlink()
            with self.assertRaises(ValueError):
                MODULE.target_projection(path, SOURCE, TREE)
            elsewhere = root / "elsewhere.log"
            elsewhere.write_bytes(original)
            log.symlink_to(elsewhere)
            with self.assertRaises(ValueError):
                MODULE.target_projection(path, SOURCE, TREE)

    def test_target_projection_reparses_actual_output_even_with_matching_hashes(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "target.json"
            target = target_receipt()
            write_target_logs(root)
            item = target["measurements"][2]
            item["physicalProviderSends"] = 0
            observed = {
                key: value
                for key, value in item.items()
                if key
                not in {
                    "nativeFixture",
                    "fixtureProcessResources",
                    "harnessWallNanoseconds",
                }
            }
            output = "OBJECTIVE_PRODUCT_MEASUREMENT=" + json.dumps(observed) + "\n"
            output += nextest_success_output(item["nativeFixture"]["testName"])
            process_output = (
                output + "OBJECTIVE_PROCESS_RESOURCE=" + json.dumps(resources()) + "\n"
            )
            for key, text in (
                ("executionOutput", output),
                ("processOutput", process_output),
            ):
                log = root / item["nativeFixture"]["retainedLogs"][key]
                log.write_bytes(text.encode())
                item["nativeFixture"][key + "Sha256"] = hashlib.sha256(
                    text.encode()
                ).hexdigest()
            path.write_text(json.dumps(target), encoding="utf-8")
            with self.assertRaises(ValueError):
                MODULE.target_projection(path, SOURCE, TREE)

    def test_current_state_truth_cannot_promote_release(self) -> None:
        state = copy.deepcopy(current_state())
        state["truth"]["released"] = True
        completed, value, _ = self.run_projection(None, target_receipt(), state)
        self.assertNotEqual(completed.returncode, 0)
        self.assertIsNone(value)

    def test_rehashed_reuse_metadata_cannot_substitute_package_binary_or_kind(
        self,
    ) -> None:
        for field, replacement in (
            ("package-id", "wrong-package"),
            ("binary-path", "/different/test"),
            ("kind", "lib"),
        ):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                receipt = target_receipt()
                write_target_logs(root)
                native = receipt["measurements"][2]["nativeFixture"]
                key = "binariesMetadata"
                content = json.loads((root / native["retainedLogs"][key]).read_text())
                binary = next(iter(content["rust-binaries"].values()))
                binary[field] = replacement
                text = json.dumps(content, sort_keys=True) + "\n"
                for log_key in ("binariesMetadata", "binariesMetadataOutput"):
                    (root / native["retainedLogs"][log_key]).write_text(text)
                native["binariesMetadata"]["sha256"] = hashlib.sha256(
                    text.encode()
                ).hexdigest()
                native["binariesMetadata"]["sizeBytes"] = len(text.encode())
                native["binariesMetadataOutputSha256"] = hashlib.sha256(
                    text.encode()
                ).hexdigest()
                path = root / "target.json"
                path.write_text(json.dumps(receipt))
                with self.assertRaises(ValueError):
                    MODULE.target_projection(path, SOURCE, TREE)


if __name__ == "__main__":
    unittest.main()
