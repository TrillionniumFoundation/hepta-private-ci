#!/usr/bin/env python3
"""Execute the closed native PoN tuples through the existing CI record owner.

Every invocation builds its own Chain target. Equal retained executable hashes
or equal source subtrees do not substitute for these builds or test receipts.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess

if __package__:
    from . import hepta_ci_exec
    from . import hepta_ci_history
else:
    import hepta_ci_exec
    import hepta_ci_history


CHAIN_BASE = "9fedf7ecbbe07177069c030592b4e03dcffebb81"
DELIVERY = "376676974c537064b65b5507cbee2e2c7de00c91"
CONTEXT = "4fd3705d86bd8a7b44cd87917e07df5b7b854130"
ENVIRONMENT = "df717d7fb21a368cb5b4a240ef6221eaba977bc9"
PINS = {
    DELIVERY: (
        "f86f9c00ab6763f8849d3d7fc28266ddab4efd72",
        ["3aedb174915070e31ecf0d4176be27cb86454e64"],
    ),
    CONTEXT: (
        "5264c7b795fb7439d3c9ff0a06224d62f7c5da16",
        ["50db8e4645ea32788f1e488c065231ff5736f238"],
    ),
    "642b8d88e0b6b84e7f6a52352d5040f9dbc6f4bd": (
        "5264c7b795fb7439d3c9ff0a06224d62f7c5da16",
        [CHAIN_BASE, CONTEXT],
    ),
    ENVIRONMENT: ("e9ec9e988ed9474fb5c2bcd955d876c6fa77c08b", [CONTEXT]),
    "45fbc027cd3d6e89a2792dca73e36a70eae42cfd": (
        "e9ec9e988ed9474fb5c2bcd955d876c6fa77c08b",
        [CHAIN_BASE, ENVIRONMENT],
    ),
}
COHORTS = {
    "delivery": (DELIVERY, DELIVERY),
    "context": (CONTEXT, "642b8d88e0b6b84e7f6a52352d5040f9dbc6f4bd"),
    "environment": (ENVIRONMENT, "45fbc027cd3d6e89a2792dca73e36a70eae42cfd"),
}
PIPE_TESTS = (
    "sealed_adapter_success_observes_full_payload_and_eof",
    "sealed_adapter_blocked_stdin_and_descendant_obey_deadline",
    "sealed_adapter_output_limits_nonzero_and_partial_are_unknown",
    "sealed_adapter_dispatch_retains_preentry_versus_unknown",
    "sealed_adapter_child_environment_is_closed",
    "sealed_exchange_strips_real_preload_before_execution",
)
GROWTH_COMMON = (
    "readback_is_bounded_and_rejects_symlink_fifo_alias_and_permissions",
    "late_path_policy_and_object_changes_cannot_pass_readback",
)
GROWTH_ADDITIONAL = (
    "late_ancestor_symlink_cannot_preserve_path_acceptance",
    "special_permission_bits_refuse_at_open_and_final_readback",
)


def pair(cohort, lane):
    if cohort not in COHORTS or lane not in {"source-head", "base-merge"}:
        raise ValueError("unknown closed PoN cohort or lane")
    source, merged = COHORTS[cohort]
    return {
        "cohort": cohort,
        "lane": lane,
        "chain_source": source,
        "chain_tested": source if lane == "source-head" else merged,
        "chain_base": CHAIN_BASE
        if cohort != "delivery" and lane == "base-merge"
        else source,
        "direct": "real_chain_sealed_submit_reconcile_confirm_reorg"
        if cohort == "delivery"
        else "real_chain_sealed_context_environment_pair",
        "owner": "real_chain_current_owner_recovers_terminal_read_and_tracks_confirm_reorg"
        if cohort == "delivery"
        else "real_chain_current_owner_context_environment_pair",
    }


def git(root, *args):
    if any(
        name in os.environ
        for name in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_COMMON_DIR",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_SHALLOW_FILE",
            "GIT_NAMESPACE",
        )
    ):
        raise ValueError("Git source overrides are not permitted")
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", str(root), *args],
        text=True,
        env=dict(os.environ, GIT_NO_LAZY_FETCH="1"),
    ).strip()


def commit_identity(root, expected):
    if re.fullmatch(r"[0-9a-f]{40}", expected or "") is None:
        raise ValueError("exact commit identity is required")
    if git(root, "cat-file", "-t", expected) != "commit":
        raise ValueError("source identity must name a commit object")
    header = git(root, "cat-file", "-p", expected).split("\n\n", 1)[0].splitlines()
    return {
        "commit": expected,
        "tree": next(line[5:] for line in header if line.startswith("tree ")),
        "parents": [line[7:] for line in header if line.startswith("parent ")],
    }


def identity(root, expected):
    value = commit_identity(root, expected)
    if git(root, "rev-parse", "HEAD") != expected:
        raise ValueError("checkout differs from the expected commit")
    if git(root, "status", "--porcelain", "--untracked-files=normal"):
        raise ValueError("source checkout is dirty")
    return value


def freeze_source(root, environment):
    source = environment.get("SOURCE_SHA", "")
    before = identity(root, source)
    base = environment.get("BASE_SHA", "")
    if environment.get("EVENT_NAME") == "pull_request":
        branch = environment.get("BASE_REF", "")
        if not branch:
            raise ValueError("the current pull-request base ref is required")
        ref = "refs/heads/" + branch
        git(root, "check-ref-format", ref)
        advertised = hepta_ci_history.git(
            root,
            "ls-remote",
            "--exit-code",
            "origin",
            ref,
            environment=hepta_ci_history.fetch_environment(root),
        )
        match = re.fullmatch(r"([0-9a-f]{40})\t" + re.escape(ref), advertised)
        if match is None:
            raise ValueError("the current base ref did not resolve to one exact commit")
        base = match[1]
    if re.fullmatch(r"[0-9a-f]{40}", base) is None or base == source:
        raise ValueError("a distinct exact base commit is required")
    hepta_ci_history.prepare(root, [base])
    if identity(root, source) != before:
        raise ValueError("source changed while freezing the exact base")
    return {"source": source, "base": base}


def sources(hepta, chain, selected, environment):
    source, base, tested = (
        environment.get(name, "") for name in ("SOURCE_SHA", "BASE_SHA", "TESTED_SHA")
    )
    hepta_id = identity(hepta, tested)
    if re.fullmatch(r"[0-9a-f]{40}", source) is None:
        raise ValueError("invalid Hepta source identity")
    if selected["lane"] == "source-head":
        if tested != source:
            raise ValueError("source lane must test the exact head")
    else:
        if re.fullmatch(r"[0-9a-f]{40}", base) is None or hepta_id["parents"] != [
            base,
            source,
        ]:
            raise ValueError("Hepta merge parents differ from the ordered tuple")
        if hepta_id["tree"] != git(hepta, "merge-tree", "--write-tree", base, source):
            raise ValueError("Hepta merge tree differs from the exact parent merge")
    chain_id = identity(chain, selected["chain_tested"])
    expected_tree, expected_parents = PINS[selected["chain_tested"]]
    if (chain_id["tree"], chain_id["parents"]) != (expected_tree, expected_parents):
        raise ValueError("Chain tree or ordered parents differ from the closed pin")
    # Verify the original source parent even when qualifying its retained merge.
    source_tree, source_parents = PINS[selected["chain_source"]]
    original = commit_identity(chain, selected["chain_source"])
    if (original["tree"], original["parents"]) != (source_tree, source_parents):
        raise ValueError("Chain source parent chain differs from the closed pin")
    if selected["cohort"] != "delivery" and selected["lane"] == "base-merge":
        if chain_id["tree"] != git(
            chain, "merge-tree", "--write-tree", CHAIN_BASE, selected["chain_source"]
        ):
            raise ValueError("Chain merge tree differs from the exact parent merge")
    return {"hepta": hepta_id, "chain": chain_id}


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def native_binary(path, machine):
    if (
        not stat.S_ISREG(path.lstat().st_mode)
        or path.resolve(strict=True) != path
        or not os.access(path, os.X_OK)
    ):
        raise ValueError("fresh Chain executable must be a regular executable")
    with path.open("rb") as stream:
        header = stream.read(20)
    expected = {"x86_64": 62, "aarch64": 183}.get(machine)
    if (
        expected is None
        or header[:6] != b"\x7fELF\x02\x01"
        or len(header) != 20
        or int.from_bytes(header[18:20], "little") != expected
    ):
        raise ValueError(
            "Chain executable does not match the native Linux architecture"
        )
    return {
        "path": str(path),
        "sha256": digest(path),
        "bytes": path.stat().st_size,
        "machine": machine,
    }


def passing_log(record, directory, minimum):
    if (
        record.get("status") != "passed"
        or record.get("exit_code") != 0
        or record.get("observed_passed_tests", 0) < minimum
        or record.get("observed_failed_tests") != 0
    ):
        raise ValueError("required native tests were not observed passing")
    log = directory / record["log_file"]
    if log.parent != directory or digest(log) != record["log_sha256"]:
        raise ValueError("native log identity differs from its command record")
    return re.sub(r"\x1b\[[0-9;]*m", "", log.read_text())


def growth_names(selected):
    names = GROWTH_COMMON + (
        () if selected["cohort"] == "delivery" else GROWTH_ADDITIONAL
    )
    return [
        "store::authenticated_migration::growth_reservation_io::tests::" + name
        for name in names
    ]


def growth_records(record, directory, selected):
    expected = growth_names(selected)
    text = passing_log(record, directory, len(expected))
    observed = re.findall(
        r"(?m)^test (store::authenticated_migration::growth_reservation_io::tests::\w+) \.\.\. ok$",
        text,
    )
    if len(observed) != len(expected) or set(observed) != set(expected):
        raise ValueError("growth readback did not execute the closed per-pin test set")
    return observed


def pair_records(record, directory, prefix, selected, binary):
    lines = passing_log(record, directory, 1).splitlines()
    rows = [
        json.loads(line[len(prefix) + 1 :])
        for line in lines
        if line.startswith(prefix + " ")
    ]
    if (
        len(rows) != 2
        or not all(isinstance(row, dict) for row in rows)
        or {row.get("backend") for row in rows} != {"legacy-v2", "authenticated-v1"}
    ):
        raise ValueError("both distinct native backend receipts are required")
    required = (
        ("lost_ack_reconciled", "terminal_ack_preserved_after_reorg")
        if prefix == "PON_EXACT_PAIR"
        else (
            "signed_current_owner_dispatch",
            "private_store_reopened",
            "actual_control_rpc",
            "terminal_receipt_unchanged",
            "execution_lease_not_restored",
        )
    )
    for row in rows:
        if (
            row.get("chain_source") != selected["chain_tested"]
            or row.get("binary_sha256") != binary["sha256"]
        ):
            raise ValueError("native receipt differs from the actual built tuple")
        if any(row.get(name) is not True for name in required):
            raise ValueError("native pair receipt is incomplete")
        if any(
            row.get(name) is not False
            for name in (
                "actual_model_installation_verified",
                "independent_operators",
                "production_activation",
            )
        ):
            raise ValueError("native pair receipt exceeds its qualification scope")
        if (
            prefix == "PON_NATIVE_OWNER_PAIR"
            and row.get("app_server_startup_qualified") is not False
        ):
            raise ValueError("native owner fixture does not qualify App Server startup")
        for stage in ("included", "confirmed", "orphaned"):
            observation = row.get(stage)
            if (
                not isinstance(observation, dict)
                or observation.get("local_target_only") is not True
            ):
                raise ValueError("native pair observation is absent or unscoped")
            if any(
                observation.get(name) is not False
                for name in (
                    "global_absence_authority",
                    "confirmation_authority",
                    "finality_authority",
                    "execution_authority",
                )
            ):
                raise ValueError(
                    "native observation cannot grant execution or finality"
                )
    return rows


def execute(hepta, chain, output, targets, selected):
    for path in (output, targets):
        if not path.is_absolute() or any(
            path.is_relative_to(root) for root in (hepta, chain)
        ):
            raise ValueError(
                "receipts and targets must be outside both source checkouts"
            )
    if (
        chain.is_relative_to(hepta)
        or hepta.is_relative_to(chain)
        or targets.is_relative_to(output)
    ):
        raise ValueError(
            "source checkouts, receipts and build targets must be separate"
        )
    output.mkdir(exist_ok=False)
    record = {
        "schema_version": 1,
        "status": "running",
        "tuple": selected,
        "source_sha": os.environ.get("SOURCE_SHA"),
        "base_sha": os.environ.get("BASE_SHA"),
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
        "commands": [],
        "production_activation": False,
        "release_qualified": False,
        "app_server_startup_qualified": False,
    }
    result = output / "qualification.json"
    result.write_text(json.dumps(record, indent=2) + "\n")
    original_cwd = Path.cwd()
    try:
        record["before"] = sources(hepta, chain, selected, os.environ)
        record["machine"] = platform.machine()
        if platform.system() != "Linux" or record["machine"] not in {
            "x86_64",
            "aarch64",
        }:
            raise ValueError("paired qualification requires native Linux x64 or ARM64")
        targets.mkdir(exist_ok=False)
        chain_target, hepta_target = targets / "chain", targets / "hepta"
        chain_target.mkdir()
        hepta_target.mkdir()
        record["fresh_chain_target"] = str(chain_target)
        record["rustc"] = subprocess.check_output(
            ["rustc", "-vV"], cwd=hepta / "codex-rs", text=True
        )
        record["chain_rustc"] = subprocess.check_output(
            ["rustc", "+1.95.0", "-vV"], cwd=chain, text=True
        )
        os.environ.update(
            CARGO_TARGET_DIR=str(hepta_target),
            HEPTA_PON_CHAIN_DIR=str(chain),
            HEPTA_PON_CHAIN_SOURCE=selected["chain_tested"],
        )

        def run(label, command, minimum=0, rust=False):
            if sources(hepta, chain, selected, os.environ) != record["before"]:
                raise ValueError("source changed before the recorded command")
            os.chdir(hepta / "codex-rs" if rust else hepta)
            path = output / (label + ".json")
            code = hepta_ci_exec.run(path, command, minimum_tests=minimum)
            receipt = json.loads(path.read_text())
            record["commands"].append(
                {"name": path.name, "sha256": digest(path), "exit_code": code}
            )
            if sources(hepta, chain, selected, os.environ) != record["before"]:
                raise ValueError("source changed during the recorded command")
            if code or receipt.get("status") != "passed":
                raise ValueError("required command failed: " + label)
            return receipt

        run(
            "chain-preflight",
            [
                "bash",
                "-c",
                'cd "$HEPTA_PON_CHAIN_DIR" && exec bash scripts/project-preflight.sh --audit',
            ],
        )
        cargo = ["cargo", "+1.95.0"]
        chain_args = [
            "--locked",
            "--release",
            "--manifest-path",
            str(chain / "trillionnium/Cargo.toml"),
            "--target-dir",
            str(chain_target),
            "-p",
            "trnm-pon-node",
        ]
        growth = run(
            "chain-readback",
            cargo
            + ["test"]
            + chain_args
            + ["--lib", "growth_reservation_io::tests", "--", "--nocapture"],
            len(growth_names(selected)),
        )
        record["growth_tests"] = growth_records(growth, output, selected)
        binary_path = chain_target / "release/trnm-pon-node"
        if binary_path.exists():
            raise ValueError("Chain executable existed before its required build")
        run("chain-build", cargo + ["build"] + chain_args + ["--bin", "trnm-pon-node"])
        record["binary"] = native_binary(binary_path, record["machine"])
        os.environ.update(
            HEPTA_PON_CHAIN_BINARY=str(binary_path),
            HEPTA_PON_CHAIN_SHA256=record["binary"]["sha256"],
        )
        base_command = ["just", "test", "--locked", "-p", "codex-hepta-agentd", "--lib"]
        run("pon-owner", base_command + ["-E", "test(pon_)", "--no-capture"], 1, True)
        failures = []
        for selector in PIPE_TESTS:
            try:
                run(
                    selector,
                    base_command + ["-E", f"test({selector})", "--no-capture"],
                    1,
                    True,
                )
            except ValueError as error:
                failures.append(str(error))
        if failures:
            raise ValueError("; ".join(failures))
        for kind, prefix in (
            ("direct", "PON_EXACT_PAIR"),
            ("owner", "PON_NATIVE_OWNER_PAIR"),
        ):
            receipt = run(
                "pair-" + kind,
                base_command
                + [
                    "-E",
                    f"test({selected[kind]})",
                    "--run-ignored",
                    "only",
                    "--no-capture",
                ],
                1,
                True,
            )
            record[kind + "_receipts"] = pair_records(
                receipt, output, prefix, selected, record["binary"]
            )
        if native_binary(binary_path, record["machine"]) != record["binary"]:
            raise ValueError("Chain executable changed during native qualification")
        record["status"] = "passed"
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        record.update(status="failed", error=str(error))
    finally:
        os.chdir(original_cwd)
        try:
            record["after"] = sources(hepta, chain, selected, os.environ)
            if record.get("before") != record["after"]:
                record.update(
                    status="failed", error="final source differs from the initial tuple"
                )
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            record.update(status="failed", final_source_error=str(error))
        pending = output / "qualification.pending"
        pending.write_text(json.dumps(record, indent=2) + "\n")
        pending.replace(result)
    print(json.dumps(record, sort_keys=True))
    return 0 if record["status"] == "passed" else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["freeze", "plan", "run"])
    parser.add_argument("--cohort", choices=sorted(COHORTS))
    parser.add_argument("--github-output", type=Path)
    parser.add_argument("--chain", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--targets", type=Path)
    args = parser.parse_args()
    if args.action == "freeze":
        if args.github_output is None:
            parser.error("freeze requires --github-output")
        frozen = freeze_source(Path.cwd().resolve(), os.environ)
        with args.github_output.open("a") as stream:
            for name, value in frozen.items():
                stream.write(name + "=" + value + "\n")
        print(json.dumps(frozen, sort_keys=True))
        return 0
    selected = pair(args.cohort, os.environ.get("HEPTA_CI_LANE", ""))
    if args.action == "plan":
        if args.github_output is None:
            parser.error("plan requires --github-output")
        with args.github_output.open("a") as stream:
            stream.write("chain_sha=" + selected["chain_tested"] + "\n")
            stream.write("chain_source=" + selected["chain_source"] + "\n")
            stream.write("chain_base=" + selected["chain_base"] + "\n")
        print(json.dumps(selected, sort_keys=True))
        return 0
    if None in (args.chain, args.output, args.targets):
        parser.error("run requires --chain, --output and --targets")
    return execute(
        Path.cwd().resolve(),
        args.chain.resolve(strict=True),
        args.output.resolve(),
        args.targets.resolve(),
        selected,
    )


if __name__ == "__main__":
    raise SystemExit(main())
