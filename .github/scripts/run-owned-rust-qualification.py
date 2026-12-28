"""Run the reviewed owned-branch native lanes using current-source executables."""

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time

from owned_rust_required import (
    check_requirements,
    load_contract,
    parse_pass_records,
    step_requirements,
)


ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "codex-rs"
CAPACITY_TEST = (
    "notes_document_floor_history_cap_refuses_without_ignoring_later_commits"
)
SOURCE_PINS = {
    "codex-rs/.config/nextest.toml": "00259a38018a11c60312cda4bcf156d1d6a13403f286967cabf09e0d81c6a232",
    "codex-rs/hepta-memory/src/production_notes_read_fence_tests.rs": "91f7240adf9244eca0ea6d24b1ff6a8fa10d786ac9ee6743ffd1d5e7a3843bf8",
    "scripts/hepta_ci_runtime_binaries.py": "d4023eec5eb25d24ed1844ef82984aa7f73e5139b3083d97905deac140d83917",
}
GUARDED_FILES = (
    *SOURCE_PINS,
    "codex-rs/Cargo.lock",
    "MODULE.bazel.lock",
    "scripts/uv.lock",
)
HELPER_PACKAGES = (
    "codex-core",
    "codex-hepta-agentd",
    "codex-hepta-infer-worker-host",
    "codex-hepta-neuron",
    "codex-arg0",
)
EXPECTED_HELPERS = {
    "test_arg0_preflight",
    "codex",
    "codex-code-mode-host",
    "hepta-infer-worker",
    "hepta-joint-propose",
    "hepta-paired-consent",
    "test_stdio_server",
    "test_streamable_http_server",
}
COMMON = ["--test-threads", "1", "--retries", "0", "--no-tests", "fail"]
LANES = {
    "capacity": [
        {
            "name": "memory-original-capacity",
            "packages": ["codex-hepta-memory"],
            "arguments": [
                "--lib",
                "--run-ignored",
                "only",
                "-E",
                f"test({CAPACITY_TEST})",
            ],
            "minimum_tests": 1,
            "exact_tests": 1,
        }
    ],
    "memory": [
        {
            "name": "memory-framing-equivalence",
            "packages": ["codex-hepta-memory"],
            "arguments": [
                "--lib",
                "-E",
                "test(batched_digest_parts_preserves_original_framing_across_buffer_boundary)",
            ],
            "minimum_tests": 1,
            "exact_tests": 1,
        },
        {
            "name": "memory-original-all-targets",
            "packages": ["codex-hepta-memory"],
            "arguments": ["--all-targets"],
            "minimum_tests": 724,
        },
    ],
    "owners": [
        {
            "name": "agentd-default-all-targets",
            "packages": ["codex-hepta-agentd"],
            "arguments": ["--all-targets"],
        },
        {
            "name": "agentd-explicit-cognitive-qualification",
            "packages": ["codex-hepta-agentd"],
            "arguments": [
                "--features",
                "qualification-cognitive-write",
                "--all-targets",
            ],
        },
        {
            "name": "supervisor-default-all-targets",
            "packages": ["codex-hepta-supervisor"],
            "arguments": ["--all-targets"],
        },
        {
            "name": "supervisor-explicit-authority-and-port",
            "packages": ["codex-hepta-supervisor"],
            "arguments": [
                "--features",
                "qualification,production-authority,cell-split-supervisor-port",
                "--all-targets",
            ],
        },
    ],
}
LANES["capacity"][0]["required_tests"] = [CAPACITY_TEST]
LANES["memory"][0]["required_tests"] = [
    "batched_digest_parts_preserves_original_framing_across_buffer_boundary"
]
LANES["owners"].insert(
    2,
    {
        "name": "agentd-explicit-legacy-learning-qualification",
        "packages": ["codex-hepta-agentd"],
        "arguments": [
            "--features",
            "qualification-legacy-learning-write",
            "--all-targets",
        ],
        "provenance": "restored current Agentd feature; separate from cognitive qualification",
    },
)
LANES.update(
    {
        "learning": [
            {
                "name": "six-owner-eval-plugin-packages-default",
                "packages": [
                    "codex-hepta-learning-ledger",
                    "codex-hepta-learning-artifacts",
                    "codex-hepta-automation",
                    "codex-hepta-intelligence-eval",
                    "codex-core-plugins",
                    "codex-utils-yaml",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 2265,
                    "passed": 2265,
                    "required_passed": 0,
                    "log_sha256": "aff9edf8bfadfce49b194252d60f80097ec7137091f51cfab8be11f821ce093d",
                },
                "minimum_tests": 2265,
            },
            {
                "name": "automation-original-structural-feature",
                "packages": ["codex-hepta-automation"],
                "arguments": [
                    "--features",
                    "taskflow-structural-qualification",
                    "--all-targets",
                ],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 321,
                    "passed": 321,
                    "required_passed": 0,
                    "log_sha256": "c437dcc41ecd7041bcf38c90b627f1a42623c0080ddd58af896955305a07dbf8",
                },
                "minimum_tests": 321,
            },
            {
                "name": "ledger-original-legacy-write-feature",
                "packages": ["codex-hepta-learning-ledger"],
                "arguments": [
                    "--features",
                    "qualification-legacy-write",
                    "--all-targets",
                ],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 319,
                    "passed": 319,
                    "required_passed": 1,
                    "log_sha256": "1d0589f4afebdf784b963fa42dac7f748003422d4bc6e0f859ebb9d4c7cffcb5",
                },
                "minimum_tests": 319,
            },
            {
                "name": "eval-original-owned-file-observation",
                "packages": ["codex-hepta-intelligence-eval"],
                "arguments": [
                    "--features",
                    "qualification-owned-file-read,qualification-file-observation",
                    "--all-targets",
                ],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 592,
                    "passed": 592,
                    "required_passed": 2,
                    "log_sha256": "c4a046c2c160b38aa58708fe524734ad1e5e1afe95a85ec184ca7c0ba4ee5766",
                },
                "minimum_tests": 592,
            },
        ],
        "components": [
            {
                "name": "execution-core-original-current-all-targets",
                "packages": ["codex-execution-core"],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 31,
                    "passed": 31,
                    "required_passed": 0,
                    "log_sha256": "dd2f45796f00c5d2f990b058a45d065560dbc215fe740aa5d877afc86dc8bdf8",
                },
                "minimum_tests": 31,
            },
            {
                "name": "compact-context-objective-prompt-ndu",
                "packages": [
                    "codex-hepta-compact-engine",
                    "codex-hepta-context-compiler",
                    "codex-hepta-objective",
                    "codex-hepta-prompt-optimizer",
                    "codex-hepta-prompt-registry",
                    "codex-hepta-ndu",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 101,
                    "log_sha256": "bde688b0ef14d3bed9441c6f4a303ed8fb64c769c61354a6a99017f8a27e9d88",
                },
            },
            {
                "name": "memory-extension-fleet-bao-bellman-cell",
                "packages": [
                    "codex-hepta-memory-extension",
                    "codex-hepta-fleet",
                    "codex-hepta-bao-adapter",
                    "codex-hepta-bellman-operator",
                    "codex-hepta-cell-roles",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 440,
                    "passed": 440,
                    "required_passed": 0,
                    "log_sha256": "31f7d9f226198cfaf48a35e44397ea45c636da0c0098ed85bdcc85c1f8b29c63",
                },
                "minimum_tests": 440,
            },
            {
                "name": "evidence-control-plane-acceptance",
                "packages": [
                    "codex-hepta-evidence",
                    "codex-hepta-control-plane",
                    "codex-hepta-operator-acceptance",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 774,
                    "passed": 774,
                    "required_passed": 0,
                    "log_sha256": "eb18b627f0e387803e54c0d9bcabcbe467cb41011f0948207280fdeae4cc9942",
                },
                "minimum_tests": 774,
            },
            {
                "name": "prompt-extension-shadow-qualification",
                "packages": [
                    "codex-hepta-prompt-extension",
                    "codex-hepta-shadow-qualification",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 56,
                    "passed": 56,
                    "required_passed": 0,
                    "log_sha256": "c08c34a7e792dd23bb0dc3dcea41943182e3325adafb54411e16ecc95da8e673",
                },
                "minimum_tests": 56,
            },
            {
                "name": "agent-loop-default",
                "packages": ["codex-hepta-agent-loop"],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 35,
                    "passed": 35,
                    "required_passed": 0,
                    "log_sha256": "0b5c580d1a37c303b741314b6ab104f25648ad977ad9f24380a837f18be3de35",
                },
                "minimum_tests": 35,
            },
            {
                "name": "agent-loop-original-current-features",
                "packages": ["codex-hepta-agent-loop"],
                "arguments": [
                    "--features",
                    "context-v2,taskflow-owner,automation-effects,managed-responses",
                    "--all-targets",
                ],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 129,
                    "passed": 129,
                    "required_passed": 0,
                    "log_sha256": "ded79794f75bbaa4465c604f8751ab160d511ca8fbe0cff340d3681cfba88724",
                },
                "minimum_tests": 129,
            },
        ],
        "neuron": [
            {
                "name": "arg0-original-current-all-targets",
                "packages": ["codex-arg0"],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 12,
                    "passed": 12,
                    "required_passed": 0,
                    "log_sha256": "4d7b0baa166ff4a8f21fe732c67bbfe05cff32f436ba2e6bbf58bea5d0e71d52",
                },
                "minimum_tests": 12,
            },
            {
                "name": "neuron-original-current-all-targets",
                "packages": ["codex-hepta-neuron"],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 929,
                    "passed": 929,
                    "required_passed": 0,
                    "log_sha256": "75f75d7ef74fe27a31fd1fdb8ec670f15f51ffddde9d7958302666376b653d9c",
                },
                "minimum_tests": 929,
            },
            {
                "name": "neuron-original-owned-file-read",
                "packages": ["codex-hepta-neuron"],
                "arguments": [
                    "--features",
                    "qualification-owned-file-read",
                    "--all-targets",
                ],
                "required_tests": [],
                "original_receipt": {
                    "exit": 0,
                    "ran": 930,
                    "passed": 930,
                    "required_passed": 0,
                    "log_sha256": "e42a8ee6525464b08c2aee0bc1ebb4acc733f945420ef8cc55f2f9dec50e81a2",
                },
                "minimum_tests": 930,
            },
        ],
        "contracts": [
            {
                "name": "changed-contracts-operations-intelligence-all-targets",
                "packages": [
                    "codex-hepta-contracts",
                    "codex-hepta-operations",
                    "codex-hepta-intelligence",
                ],
                "arguments": ["--all-targets"],
                "required_tests": [],
                "provenance": "additional current package targets; not one of the 22 original a0 "
                "commands",
            },
            {
                "name": "contracts-current-authbus-local-qualification",
                "packages": ["codex-hepta-contracts"],
                "arguments": [
                    "--features",
                    "authbus-local-qualification",
                    "--all-targets",
                ],
                "required_tests": [],
                "provenance": "additional existing Cargo feature; not one of the 22 original a0 "
                "commands",
            },
        ],
    }
)

LANES["runtime"] = [
    {
        "name": "core-original-current-all-targets",
        "packages": ["codex-core"],
        "arguments": ["--all-targets"],
        "minimum_tests": 4105,
        "original_receipt": {
            "exit": 100,
            "summary_ran": 4105,
            "summary_passed": 4101,
            "summary_failed": 4,
            "individual_failure_identities_available": False,
            "log_sha256": "dec0556f69649d7e0be2ab59ceaf79b414e14194b61b08af28f7acf61707f140",
        },
    },
    {
        "name": "worker-original-current-all-targets",
        "packages": ["codex-hepta-infer-worker-host"],
        "arguments": ["--all-targets"],
        "original_receipt": {
            "exit": 101,
            "log_sha256": "efa18a4575859e7de797ee979fb938fc3511c8ae7bc7d870e76e98d259191dd3",
        },
    },
    {
        "name": "exec-original-current-all-targets",
        "packages": ["codex-exec"],
        "arguments": ["--all-targets"],
        "minimum_tests": 140,
        "original_receipt": {
            "exit": 0,
            "ran": 140,
            "passed": 140,
            "log_sha256": "5060e62b92442900a85f2cc5b83d0df2c99ce8c443976f438eff44c05b49cbda",
        },
    },
    {
        "name": "matrixd-original-current-all-targets",
        "packages": ["codex-hepta-matrixd"],
        "arguments": ["--all-targets"],
        "minimum_tests": 103,
        "original_receipt": {
            "exit": 0,
            "ran": 103,
            "passed": 103,
            "log_sha256": "258e626ef09cbe7b7e12e4f2111c0ce5c7ea043ec1606a85c40f45f2ba27ad97",
        },
    },
]


def command_for(step):
    return [
        "just",
        "test",
        "--locked",
        *[arg for package in step["packages"] for arg in ("-p", package)],
        *step["arguments"],
        *COMMON,
    ]


def source_state():
    """Bind every phase to the event commit and unchanged tracked source."""
    head = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    if head != os.environ["GITHUB_SHA"]:
        raise ValueError("native checkout differs from the event commit")
    if subprocess.check_output(
        ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=ROOT
    ):
        raise ValueError("native execution requires an unchanged source checkout")
    return {
        "sha": head,
        "tree": subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True
        ).strip(),
        "guarded_files": {
            path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest()
            for path in GUARDED_FILES
        },
    }


def stage_helpers(artifacts, directory, verify):
    """Keep the reviewed executables separate from Cargo's mutable bin aliases."""
    verify(artifacts, (), {})
    staged = []
    for item in artifacts:
        original = Path(item["path"])
        if not directory.is_relative_to(Path(item["target_directory"])):
            raise ValueError("helper staging must stay in the Cargo target directory")
        destination = directory / original.name
        with original.open("rb") as source, destination.open("xb") as output:
            shutil.copyfileobj(source, output)
        destination.chmod(0o500)
        staged.append({**item, "built_path": str(original), "path": str(destination)})
    # Reuse the producer's checks. Do not replace the original compiler digest
    # with a fresh digest of whatever happened to be copied.
    verify(staged, (), {})
    return staged


def run_lane(lane, output):
    """Keep the actual command result and per-phase source checks in one receipt."""
    if lane not in LANES:
        raise ValueError("unknown native qualification lane")
    output.mkdir(parents=True, exist_ok=True)
    receipt = {
        "lane": lane,
        "status": "running",
        "steps": [],
        "helper_artifacts": [],
        "coverage": {
            "scope": "listed actual commands and explicitly supplied test names",
            "historical_required_input_count": 1758,
            "complete_historical_required_name_inventory_available": False,
            "complete_historical_required_names_verified": False,
            "count_lower_bounds_do_not_replace_required_names": True,
        },
    }
    helpers = None
    try:
        contract = load_contract(ROOT)
        declared = [
            {"lane": key, "name": step["name"], "command": command_for(step)}
            for key, steps in LANES.items()
            for step in steps
        ]
        if declared != contract["ci_steps"]:
            raise ValueError("native lanes differ from the reviewed command registry")
        receipt["coverage"].update(
            {
                "input_identity": contract["input_identity"],
                "complete_historical_required_name_inventory_available": True,
            }
        )
        lane_results = []
        initial = source_state()
        receipt["source"] = initial
        for path, expected in SOURCE_PINS.items():
            if initial["guarded_files"][path] != expected:
                raise ValueError(f"reviewed native input changed: {path}")
        if os.environ.get("RUSTUP_TOOLCHAIN") != "1.99.0":
            raise ValueError(
                "native qualification requires the reviewed Rust 1.99.0 toolchain"
            )
        actual_rust = subprocess.check_output(
            ["rustc", "--version", "--verbose"], cwd=WORKSPACE, text=True
        )
        if not actual_rust.startswith("rustc 1.99.0 "):
            raise ValueError("installed compiler is not the reviewed Rust 1.99.0")
        receipt["host"] = {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "logical_cpus": os.cpu_count(),
            "runner_os": os.environ.get("RUNNER_OS"),
            "runner_arch": os.environ.get("RUNNER_ARCH"),
            "rustc_verbose": actual_rust,
        }
        receipt["environment"] = {
            key: os.environ.get(key)
            for key in (
                "RUSTUP_TOOLCHAIN",
                "CARGO_BUILD_JOBS",
                "CARGO_PROFILE_DEV_DEBUG",
                "CARGO_PROFILE_TEST_DEBUG",
                "CARGO_INCREMENTAL",
                "CARGO_TARGET_DIR",
                "HEPTA_NEXTTEST_FULL_METADATA",
                "TMPDIR",
            )
        }
        # The actual just recipe supplies NEXTEST_PROFILE=local and its 8 MiB stack.
        # Do not set an alternate Cargo profile or a nextest timeout override.
        environment = dict(os.environ)
        environment["SOURCE_SHA"] = initial["sha"]
        environment["TESTED_SHA"] = initial["sha"]
        artifacts = []
        helper_packages = (
            HELPER_PACKAGES
            if lane in ("owners", "runtime")
            else (("codex-hepta-neuron", "codex-arg0") if lane == "neuron" else ())
        )
        if helper_packages:
            sys.dont_write_bytecode = True
            sys.path.insert(0, str(ROOT / "scripts"))
            from hepta_ci_runtime_binaries import (
                binary_plan,
                build_binaries,
                test_environment,
            )

            plan = binary_plan(helper_packages)
            expected_helpers = (
                EXPECTED_HELPERS
                if lane in ("owners", "runtime")
                else {"hepta-joint-propose", "test_arg0_preflight"}
            )
            if {
                name for entry in plan for name in entry["binaries"]
            } != expected_helpers:
                raise ValueError(
                    "current-source helper graph differs from the reviewed lane"
                )
            receipt["helper_plan"] = plan
            artifacts = build_binaries(WORKSPACE, plan)
            if (
                len(artifacts) != len(expected_helpers)
                or {item["target"] for item in artifacts} != expected_helpers
            ):
                raise ValueError(
                    "helper producer did not return every current-source lane executable"
                )
            helpers = tempfile.TemporaryDirectory(
                prefix="native-helpers-", dir=artifacts[0]["target_directory"]
            )
            artifacts = stage_helpers(artifacts, Path(helpers.name), test_environment)
            receipt["helper_artifacts"] = artifacts
            if source_state() != initial:
                raise ValueError("source changed during real helper construction")
        for step in LANES[lane]:
            command = command_for(step)
            if artifacts:
                # The existing producer rechecks all artifact paths and SHA values here.
                environment = test_environment(artifacts, helper_packages, environment)
            path = output / f"{step['name']}.log"
            print(json.dumps({"name": step["name"], "command": command}), flush=True)
            started = time.monotonic()
            with path.open("wb") as log:
                process = subprocess.Popen(
                    command,
                    cwd=WORKSPACE,
                    env=environment,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                )
                for line in iter(process.stdout.readline, b""):
                    log.write(line)
                    sys.stdout.buffer.write(line)
                    sys.stdout.buffer.flush()
                code = process.wait()
            if artifacts:
                test_environment(artifacts, helper_packages, environment)
            data = path.read_bytes()
            plain = re.sub(
                r"\x1b\[[0-?]*[ -/]*[@-~]", "", data.decode("utf-8", errors="replace")
            )
            summaries = re.findall(
                r"Summary\s+\[[^\]]+\]\s+(\d+) tests? run:\s+(\d+) passed[^\n]*", plain
            )
            counts = tuple(map(int, summaries[-1])) if summaries else None
            pass_records = parse_pass_records(plain)
            required = step_requirements(contract, command, pass_records)
            missing_required = required["missing"]
            passed = (
                code == 0
                and counts is not None
                and counts[0] == counts[1]
                and counts[0] > 0
                and len(pass_records) == counts[1]
            )
            if "minimum_tests" in step:
                passed = (
                    passed and counts is not None and counts[0] >= step["minimum_tests"]
                )
            if "exact_tests" in step:
                passed = (
                    passed and counts is not None and counts[0] == step["exact_tests"]
                )
            passed = passed and not missing_required
            named_output = output / f"{step['name']}.passed-tests.json"
            named_output.write_text(
                json.dumps(pass_records, indent=2) + "\n", encoding="utf-8"
            )
            result = {
                "name": step["name"],
                "command": command,
                "exit": code,
                "seconds": time.monotonic() - started,
                "log_sha256": hashlib.sha256(data).hexdigest(),
                "counts": counts,
                "passed": passed,
                "original_step": required["original_step"],
                "required_tests": required["required"],
                "missing_required_tests": missing_required,
                "required_name_coverage": "exact binary and full test identity; lane requirements checked after all commands",
                "original_receipt": step.get("original_receipt"),
                "provenance": step.get("provenance", "reviewed current owner lane"),
                "passed_tests_sha256": hashlib.sha256(
                    named_output.read_bytes()
                ).hexdigest(),
            }
            receipt["steps"].append(result)
            lane_results.append({**result, "pass_records": pass_records})
            if source_state() != initial:
                raise ValueError(
                    "source or a guarded input changed during native execution"
                )
            (output / "result.json").write_text(
                json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
            )
        coverage = check_requirements(contract, lane_results, lane)
        coverage_path = output / "required-coverage.json"
        coverage_path.write_text(
            json.dumps(coverage, indent=2) + "\n", encoding="utf-8"
        )
        receipt["coverage"].update(
            {key: value for key, value in coverage.items() if key != "requirements"}
        )
        receipt["coverage"]["report_sha256"] = hashlib.sha256(
            coverage_path.read_bytes()
        ).hexdigest()
        receipt["status"] = (
            "passed"
            if coverage["verified"] and all(step["passed"] for step in receipt["steps"])
            else "failed"
        )
    except BaseException as error:
        receipt["status"] = "failed"
        receipt["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        if helpers is not None:
            helpers.cleanup()
        (output / "result.json").write_text(
            json.dumps(receipt, indent=2) + "\n", encoding="utf-8"
        )
    return 0 if receipt["status"] == "passed" else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(
            "usage: run-owned-rust-qualification.py capacity|memory|owners|learning|components|neuron|contracts|runtime"
        )
    destination = Path(os.environ["RUNNER_TEMP"]) / "integration-native" / sys.argv[1]
    raise SystemExit(run_lane(sys.argv[1], destination))
