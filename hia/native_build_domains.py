"""Keep full GNU consumers and the closed native producer as separate build domains."""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import build_profiles as profiles

SCHEMA = "codex.hia.native-build-domains.v1"
SELECTED_SCHEMA = "codex.hia.selected-native-domain.v1"
SELECTED_REPORT = "selected-domain.json"
DOMAINS_REPORT = "build-domains.json"
BACKENDS = (
    "native-archive",
    "native-elf-naming",
    "native-elf-shared",
    "native-source-layout",
    "native-link-receipt",
)
GATES = (
    ("build-receipt", "test_build_receipt.py", "checks", "rustc"),
    ("current-admission", "test_current_build_admission.py", "checks", ""),
    ("native-archive-budget", "test_native_archive_budget.py", "checks", "hepta"),
    ("native-elf-naming-budget", "test_native_elf_naming_budget.py", "checks", "hepta"),
    (
        "native-elf-remainders-budget",
        "test_native_elf_remainders_budget.py",
        "checks",
        "hepta",
    ),
    (
        "native-elf-shared-budget",
        "test_native_elf_shared_budget.py",
        "native_calls",
        "",
    ),
    (
        "native-source-layout-abi",
        "test_native_source_layout_abi.py",
        "native_calls",
        "hepta",
    ),
    (
        "native-link-receipt-abi",
        "test_native_link_receipt_abi.py",
        "native_calls",
        "hepta",
    ),
    ("fd-build-receipt", "test_fd_transfer_build.py", "checks", "rustc"),
    ("fd-sync-build-receipt", "test_fd_sync_build.py", "checks", "rustc"),
)
STAGES = (
    "native-build",
    "native-source-preparation",
    *(row[0] for row in GATES),
    "profile-readback",
)
FLAGS = (
    "whole_product_qualified",
    "whole_native_delivery_qualified",
    "full_toolchain_native_producer_qualified",
    "consumer_results_transferred",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def raw(path):
    return profiles.regular(Path(path))


def sha(path):
    return hashlib.sha256(raw(path)).hexdigest()


def read_json(path):
    return profiles.decode(raw(path))


def write_json(path, value):
    path = Path(path)
    require(not path.exists(), "evidence output already exists: " + str(path))
    path.write_bytes(profiles.canonical(value))


def inventory(root):
    root = Path(root)
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "linked domain artifact")
        if path.is_dir():
            continue
        require(path.is_file(), "nonregular domain artifact")
        if path == root / SELECTED_REPORT:
            continue
        data = raw(path)
        result[path.relative_to(root).as_posix()] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
    return result


def clean_environment():
    # The full lane chooses the original GNU route. A selected profile is never
    # inherited by a different domain's Cargo helper.
    environment = {
        **os.environ,
        "PYTHONDONTWRITEBYTECODE": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_OPTIONAL_LOCKS": "0",
    }
    for key in ("CODEX_HIA_TOOLCHAIN_JSON", "CODEX_HIA_NATIVE_LIB_DIR"):
        environment.pop(key, None)
    return environment


def safe_outputs(outputs, inputs):
    resolved = []
    for output in outputs:
        output = Path(output).absolute()
        require(
            not output.exists() and not output.is_symlink(),
            "domain output must be fresh",
        )
        require(
            all(not parent.is_symlink() for parent in output.parents),
            "linked domain output parent",
        )
        output = output.resolve()
        for source in [*inputs, *resolved]:
            source = Path(source).resolve()
            require(
                not output.is_relative_to(source) and not source.is_relative_to(output),
                "build domain overlaps a source, target, or another domain",
            )
        resolved.append(output)
    return resolved


def selected_path(output):
    output = Path(output)
    return output.with_name(output.name + "-selected-native")


def selection_paths(repo, profile, args):
    result = {}
    for flag in BACKENDS:
        original = repo / "hia" / (flag.replace("-", "_") + ".selection.json")
        supplied = getattr(args, flag.replace("-", "_"))
        require(
            supplied is not None and supplied.resolve(strict=True) == original,
            "selected backend must name its original canonical input: " + flag,
        )
        selected = profile / "hia" / original.name
        require(raw(selected) == raw(original), "profile backend input changed")
        result[flag] = selected
    return result


def build_command(profile, artifacts, hepta, preparation, selections, python=None):
    command = [
        python or sys.executable,
        "-B",
        str(profile / "hia/build.py"),
        "--hepta-root",
        str(hepta),
        "--output",
        str(artifacts),
        "--native-source-producer",
        str(preparation / "selection.json"),
    ]
    for flag in BACKENDS:
        command.extend(["--" + flag, str(selections[flag])])
    return command


def gate_command(profile, root, hepta, rustc, row, python=None):
    name, script, _, tool = row
    command = [
        python or sys.executable,
        "-B",
        str(profile / "hia/tests" / script),
        "--artifacts",
        str(root / "native"),
    ]
    if tool == "hepta":
        command.extend(["--hepta-root", str(hepta)])
    elif tool == "rustc":
        command.extend(["--rustc", str(rustc)])
    command.extend(["--report", str(root / "reports" / (name + ".json"))])
    return command


def full_command(repo, args):
    command = [
        sys.executable,
        "-B",
        str(repo / "hia/validate.py"),
        "--repo",
        str(repo),
        "--hepta-root",
        str(args.hepta_root),
        "--consumer-mode",
        args.consumer_mode,
        "--output",
        str(args.output),
    ]
    for option in (
        "rustc",
        "default-target-dir",
        "native-target-dir",
        "operations-original-workspace",
        "ndu-original-workspace",
        "original-sha2-custody-archive",
    ):
        value = getattr(args, option.replace("-", "_"), None)
        if value is not None:
            command.extend(["--" + option, str(value)])
    return command


def selected_command(repo, args, output):
    command = [
        sys.executable,
        "-B",
        str(args.selected_profile / "hia/native_build_domains.py"),
        "_selected",
        "--repo",
        str(repo),
        "--hepta-root",
        str(args.hepta_root),
        "--selected-profile",
        str(args.selected_profile),
        "--selected-profile-sha256",
        args.selected_profile_sha256,
        "--consumer-mode",
        args.consumer_mode,
        "--output",
        str(output),
    ]
    for option in (
        "native-source-producer",
        "native-source-preparation",
        *BACKENDS,
        "rustc",
    ):
        value = getattr(args, option.replace("-", "_"), None)
        if value is not None:
            command.extend(["--" + option, str(value)])
    return command


def original_modules(profile):
    # Each selected run/replay is a new Python process rooted at the verified
    # profile. Never reuse imports loaded against the full lock in that process.
    hia = Path(profile).resolve(strict=True) / "hia"
    require(
        Path(__file__).resolve().parent == hia,
        "selected reader needs its exact profile",
    )
    sys.path.insert(0, str(hia / "tests"))
    sys.path.insert(0, str(hia))
    return importlib.import_module("validate"), importlib.import_module(
        "validation_matrix"
    )


def original_replay(profile, root, hepta, summary, validator, matrix):
    native = root / "native"
    build = read_json(native / "build.json")
    preparation = importlib.import_module("native_source_preparation")
    captured = read_json(root / "reports/native-source-preparation.json")
    observed = preparation.replay(
        root / "reports/native-source-preparation", hepta, captured
    )
    require(
        observed["producing_build_sha256"] == sha(native / "build.json"),
        "selected build differs from the actual captured producer",
    )
    require(
        observed["selection_sha256"] == summary["native_source_selection"]["sha256"],
        "selected producer differs from its fresh preparation",
    )
    original = read_json(root / "reports/native-source-preparation/preparation.json")
    require(
        summary["native_source_selection"]["path"]
        == str(Path(original["root"]) / "selection.json"),
        "selected producer did not name the captured cold preparation",
    )
    for module in (
        "native_producer_admission",
        "native_archive_admission",
        "native_elf_naming_admission",
        "native_elf_shared_admission",
        "native_link_receipt_admission",
    ):
        admitted = preparation.official(profile / "hia/tests", module)
        admitted.admit(native, build, profile / "hia")
    for flag in BACKENDS:
        field = flag.replace("-", "_") + "_selection"
        canonical = profile / "hia" / (flag.replace("-", "_") + ".selection.json")
        selection = summary.get(field, {})
        require(
            set(selection) == {"path", "sha256"}
            and type(selection["path"]) is str
            and Path(selection["path"]).is_absolute()
            and selection["sha256"] == sha(canonical),
            "selected backend choice differs: " + flag,
        )
    shared = read_json(root / "reports/native-elf-shared-budget.json")
    require(
        shared.get("build_report_sha256") == sha(native / "build.json")
        and shared.get("selection_sha256")
        == summary["native_elf_shared_selection"]["sha256"],
        "shared budget report belongs to another build or selection",
    )
    matrix.admit_source_layout(profile, root, summary, True)
    matrix.admit_link_receipt(profile, root, summary, True)
    matrix.admit_fd_link_receipt(profile, root, summary, False)
    stages = {stage["name"]: stage for stage in summary["stages"]}
    require(
        stages["profile-readback"]["result"]
        == {
            "source_profile_sha256": summary["source_profile_sha256"],
            "build_sha256": sha(native / "build.json"),
            "profile": profiles.NATIVE_PROFILE,
        },
        "selected final profile readback differs",
    )
    for name, _, count, _ in GATES:
        path = root / "reports" / (name + ".json")
        recorded = stages[name]["result"]
        require(
            sha(path) == recorded["sha256"], "selected gate report changed: " + name
        )
        actual = validator.positive_report(path, count)
        require(
            actual[count] == recorded[count], "selected gate count changed: " + name
        )
    require(
        sha(root / "reports/native-source-preparation.json")
        == stages["native-source-preparation"]["result"]["sha256"],
        "source preparation report changed",
    )
    return observed["identity"]


def selected_run(args):
    repo = args.repo.resolve(strict=True)
    profile = args.selected_profile.resolve(strict=True)
    root = args.output.absolute()
    hepta = args.hepta_root.resolve(strict=True)
    preparation = args.native_source_preparation.resolve(strict=True)
    require(
        args.native_source_producer.resolve(strict=True)
        == preparation / "selection.json",
        "source selection must be the actual prepared role",
    )
    record = profiles.verify(
        repo, profile, profiles.NATIVE_PROFILE, args.selected_profile_sha256
    )
    selections = selection_paths(repo, profile, args)
    safe_outputs([root], [repo, profile, hepta, preparation])
    root.mkdir(mode=0o700)
    validator, matrix = original_modules(profile)

    class SelectedRun(validator.Run):
        def save(self):
            temporary = self.output / (SELECTED_REPORT + ".new")
            temporary.write_bytes(profiles.canonical(self.summary))
            temporary.replace(self.output / SELECTED_REPORT)

    run = SelectedRun(root)
    run.summary.update(
        {
            "schema": SELECTED_SCHEMA,
            "consumer_mode": args.consumer_mode,
            "profile": profiles.NATIVE_PROFILE,
            "source_profile_sha256": args.selected_profile_sha256,
            "modules": record["modules"],
            "platform_components": record["platform_components"],
            "consumer_tests_executed_in_this_domain": False,
            "source_root": str(repo),
            "profile_root": str(profile),
            "output_root": str(root),
            "hepta_root": str(hepta),
            "preparation_root": str(preparation),
            "python": str(Path(sys.executable).absolute()),
            "source": record["source"],
            "domain_driver_sha256": sha(Path(__file__)),
            **{key: False for key in FLAGS},
        }
    )
    run.summary.pop("cargo_targets")
    run.summary.pop("raw_abi_modules")
    (root / "source-profile.json").write_bytes(raw(profile / profiles.MANIFEST))
    environment = clean_environment()
    environment.update(
        {
            "HIA_SOURCE": str(hepta),
            "HEPTA_SOURCE": str(hepta),
            "CODEX_HIA_TOOLCHAIN_JSON": str(profile / "hia/toolchain.json"),
            "CODEX_HIA_NATIVE_LIB_DIR": str(root / "native"),
        }
    )
    rustc = (
        args.rustc.resolve(strict=True)
        if args.rustc
        else Path(
            subprocess.check_output(
                ["rustup", "which", "rustc"],
                cwd=repo / "codex-rs",
                env=environment,
                text=True,
            ).strip()
        ).resolve(strict=True)
    )
    run.summary["rustc"] = {
        "path": str(rustc),
        "sha256": sha(rustc),
        "version": subprocess.check_output(
            [str(rustc), "-Vv"], env=environment, text=True
        ),
    }
    run.summary["native_source_selection"] = {
        "path": str(preparation / "selection.json"),
        "sha256": sha(preparation / "selection.json"),
    }
    for flag, path in selections.items():
        run.summary[flag.replace("-", "_") + "_selection"] = {
            "path": str(path),
            "sha256": sha(path),
        }
    run.save()
    build = run.stage(
        "native-build",
        build_command(profile, root / "native", hepta, preparation, selections),
        cwd=profile,
        env=environment,
    )

    def capture(_):
        module = importlib.import_module("native_source_preparation")
        report, _ = module.capture(
            preparation,
            preparation / "selection.json",
            hepta,
            root / "native",
            root / "reports/native-source-preparation",
        )
        path = root / "reports/native-source-preparation.json"
        write_json(path, report)
        return validator.positive_report(path, "checks")

    captured = run.stage("native-source-preparation", depends=(build,), check=capture)
    for row in GATES:
        name, _, count, _ = row
        gate_environment = dict(environment)
        if name == "build-receipt":
            gate_environment.pop("CODEX_HIA_TOOLCHAIN_JSON", None)
        run.stage(
            name,
            gate_command(profile, root, hepta, rustc, row),
            cwd=profile,
            env=gate_environment,
            depends=(captured,),
            check=lambda _, name=name, count=count: validator.positive_report(
                root / "reports" / (name + ".json"), count
            ),
        )
    run.stage(
        "profile-readback",
        depends=(captured,),
        check=lambda _: {
            "source_profile_sha256": args.selected_profile_sha256,
            "build_sha256": sha(root / "native/build.json"),
            "profile": profiles.verify(
                repo,
                profile,
                profiles.NATIVE_PROFILE,
                args.selected_profile_sha256,
                root / "native",
            )["profile"],
        },
    )
    status = run.finish()
    if status == 0:
        try:
            run.summary["native_source_identity"] = original_replay(
                profile, root, hepta, run.summary, validator, matrix
            )
            run.summary["artifacts"] = inventory(root)
        except Exception as error:
            run.summary.update(
                status="failed", error=type(error).__name__ + ": " + str(error)
            )
            raise
        finally:
            run.save()
    return status


def admit_commands(record):
    paths = {}
    for key in (
        "profile_root",
        "output_root",
        "hepta_root",
        "preparation_root",
        "python",
    ):
        value = record.get(key)
        require(
            type(value) is str and Path(value).is_absolute(),
            "missing command input: " + key,
        )
        paths[key] = Path(value)
    compiler = record.get("rustc", {})
    require(
        type(compiler.get("path")) is str
        and Path(compiler["path"]).is_absolute()
        and type(compiler.get("sha256")) is str
        and len(compiler["sha256"]) == 64
        and all(char in "0123456789abcdef" for char in compiler["sha256"])
        and type(compiler.get("version")) is str
        and compiler["version"],
        "selected Rust compiler identity differs",
    )
    selections = {
        flag: paths["profile_root"]
        / "hia"
        / (flag.replace("-", "_") + ".selection.json")
        for flag in BACKENDS
    }
    expected = {
        "native-build": build_command(
            paths["profile_root"],
            paths["output_root"] / "native",
            paths["hepta_root"],
            paths["preparation_root"],
            selections,
            str(paths["python"]),
        )
    }
    expected.update(
        {
            row[0]: gate_command(
                paths["profile_root"],
                paths["output_root"],
                paths["hepta_root"],
                compiler["path"],
                row,
                str(paths["python"]),
            )
            for row in GATES
        }
    )
    for stage in record["stages"]:
        if stage["name"] in expected:
            require(
                stage.get("command") == expected[stage["name"]]
                and stage.get("returncode") == 0,
                "selected gate command or exit differs: " + stage["name"],
            )
        else:
            require("command" not in stage, "unexpected selected command")
    return expected


def admit_selected_record(record, expected, mode):
    require(
        record.get("schema") == SELECTED_SCHEMA and record.get("status") == "passed",
        "selected domain did not pass",
    )
    require(
        record.get("consumer_mode") == mode and mode in ("default", "native"),
        "selected domain mode differs",
    )
    require(
        record.get("profile") == profiles.NATIVE_PROFILE
        and record.get("source_profile_sha256")
        == profiles.sha(profiles.canonical(expected)),
        "selected domain profile identity differs",
    )
    require(
        record.get("source") == expected["source"]
        and record.get("modules") == expected["modules"]
        and record.get("platform_components") == expected["platform_components"],
        "selected domain source or closed inventory differs",
    )
    require(
        record.get("consumer_tests_executed_in_this_domain") is False
        and all(record.get(key) is False for key in FLAGS),
        "selected domain overclaims qualification",
    )
    stages = record.get("stages", [])
    require(
        [row.get("name") for row in stages] == list(STAGES)
        and all(row.get("status") == "passed" for row in stages),
        "selected domain lost, repeated, or failed an original gate",
    )
    admit_commands(record)
    require(
        type(record.get("artifacts")) is dict and record["artifacts"],
        "selected domain artifact identity is missing",
    )
    return record


def selected_replay(args):
    repo, profile = (
        args.repo.resolve(strict=True),
        args.selected_profile.resolve(strict=True),
    )
    root, hepta = args.output.resolve(strict=True), args.hepta_root.resolve(strict=True)
    expected = profiles.verify(
        repo,
        profile,
        profiles.NATIVE_PROFILE,
        args.selected_profile_sha256,
        root / "native",
    )
    require(
        raw(root / "source-profile.json") == profiles.canonical(expected),
        "captured profile differs from current complete sources",
    )
    record = admit_selected_record(
        read_json(root / SELECTED_REPORT), expected, args.consumer_mode
    )
    require(
        record["domain_driver_sha256"] == sha(Path(__file__)),
        "selected domain driver changed",
    )
    require(record["artifacts"] == inventory(root), "selected domain artifacts changed")
    validator, matrix = original_modules(profile)
    observed = original_replay(profile, root, hepta, record, validator, matrix)
    require(
        observed == record["native_source_identity"],
        "selected producer identity changed",
    )
    profiles.verify(
        repo,
        profile,
        profiles.NATIVE_PROFILE,
        args.selected_profile_sha256,
        root / "native",
    )
    require(
        record["artifacts"] == inventory(root),
        "selected replay changed original evidence",
    )
    result = {
        "profile": profiles.NATIVE_PROFILE,
        "native_source_identity": observed,
        "consumer_mode": args.consumer_mode,
        "source": expected["source"],
        "selected_report_sha256": sha(root / SELECTED_REPORT),
        "rustc": {key: record["rustc"][key] for key in ("sha256", "version")},
        **{key: False for key in FLAGS},
    }
    write_json(args.replay_report, result)
    return 0


def full_identity(repo, output, mode):
    expected, _ = profiles.expected(repo, profiles.GNU_PROFILE)
    profiles.verify_build(repo, expected, output / "native")
    summary = read_json(output / "summary.json")
    require(
        summary.get("schema") == "codex.hia.validation.v1"
        and summary.get("status") == "passed"
        and summary.get("consumer_mode") == mode
        and summary.get("whole_product_qualified") is False,
        "full consumer domain did not pass",
    )
    require(
        summary.get("source_root")
        and summary["input_identity"]["source"]["revision"]
        == expected["source"]["commit"],
        "full domain source commit differs",
    )
    require(
        all(
            key not in summary
            for key in (
                "native_source_selection",
                *(flag.replace("-", "_") + "_selection" for flag in BACKENDS),
            )
        ),
        "full GNU consumer domain claimed selected native inputs",
    )
    stages = {stage["name"]: stage for stage in summary["stages"]}
    require(
        stages["source"]["result"]["tree"] == expected["source"]["tree"],
        "full domain source tree differs",
    )
    return {
        "profile": profiles.GNU_PROFILE,
        "source": expected["source"],
        "modules": expected["modules"],
        "platform_components": expected["platform_components"],
        "summary_sha256": sha(output / "summary.json"),
        "build_sha256": sha(output / "native/build.json"),
        "compiler": stages["hepta-source"]["result"],
        "rustc": {key: stages["rustc"]["result"][key] for key in ("sha256", "version")},
    }


def bind_domains(repo, full, selected, mode):
    complete = full_identity(repo, full, mode)
    expected, _ = profiles.expected(repo, profiles.NATIVE_PROFILE)
    closed = admit_selected_record(
        read_json(selected / SELECTED_REPORT), expected, mode
    )
    require(
        closed["artifacts"] == inventory(selected),
        "selected artifacts changed after validation",
    )
    require(
        complete["source"] == closed["source"],
        "build domains use different source tuples",
    )
    require(
        complete["compiler"] == closed["native_source_identity"]["pin"],
        "build domains used different Hepta compiler sources",
    )
    require(
        complete["rustc"]
        == {key: closed["rustc"][key] for key in ("sha256", "version")},
        "build domains used different Rust compilers",
    )
    return {
        "schema": SCHEMA,
        "status": "passed",
        "consumer_mode": mode,
        "full_gnu": complete,
        "selected_native": {
            "profile": profiles.NATIVE_PROFILE,
            "report_sha256": sha(selected / SELECTED_REPORT),
            "source_profile_sha256": closed["source_profile_sha256"],
            "build_sha256": sha(selected / "native/build.json"),
            "native_source_identity": closed["native_source_identity"],
        },
        **{key: False for key in FLAGS},
    }


def qualify(args):
    args.repo = args.repo.resolve(strict=True)
    args.hepta_root = args.hepta_root.resolve(strict=True)
    args.selected_profile = args.selected_profile.resolve(strict=True)
    args.output = args.output.absolute()
    selected = selected_path(args.output)
    inputs = [
        args.repo,
        args.hepta_root,
        args.selected_profile,
        args.native_source_preparation,
    ]
    for name in (
        "default_target_dir",
        "native_target_dir",
        "operations_original_workspace",
        "ndu_original_workspace",
    ):
        value = getattr(args, name, None)
        if value is not None:
            inputs.append(value)
    safe_outputs([args.output, selected], inputs)
    profiles.verify(
        args.repo,
        args.selected_profile,
        profiles.NATIVE_PROFILE,
        args.selected_profile_sha256,
    )
    selection_paths(args.repo, args.selected_profile, args)
    selected_result = subprocess.run(
        selected_command(args.repo, args, selected), env=clean_environment()
    ).returncode
    # Execute the complete original GNU inventory even if the distinct selected
    # domain failed. Both results remain mandatory; neither can substitute.
    full_result = subprocess.run(
        full_command(args.repo, args), env=clean_environment()
    ).returncode
    if selected_result != 0 or full_result != 0:
        return 1
    profiles.verify(
        args.repo,
        args.selected_profile,
        profiles.NATIVE_PROFILE,
        args.selected_profile_sha256,
        selected / "native",
    )
    write_json(
        args.output / DOMAINS_REPORT,
        bind_domains(args.repo, args.output, selected, args.consumer_mode),
    )
    return 0


def matrix(args):
    repo, reports = args.repo.resolve(strict=True), args.reports.resolve(strict=True)
    hepta = args.hepta_root.resolve(strict=True)
    require(args.job_result == "success", "a domain job failed")
    summaries = sorted(reports.rglob("summary.json"))
    selected = sorted(reports.rglob(SELECTED_REPORT))
    require(
        len(summaries) == len(selected) == 2,
        "exactly two complete domain pairs are required",
    )
    sys.path.insert(0, str(repo / "hia"))
    original = importlib.import_module("validation_matrix")
    full_result = original.admit_pair(
        repo,
        summaries,
        args.expected_revision,
        args.job_result,
        hepta_root=hepta,
        complete_consumers=True,
    )
    by_mode = {}
    for path in selected:
        mode = read_json(path).get("consumer_mode")
        require(
            mode in ("default", "native") and mode not in by_mode,
            "duplicate or unknown selected mode",
        )
        by_mode[mode] = path.parent
    require(set(by_mode) == {"default", "native"}, "selected modes are incomplete")
    identities = []
    with tempfile.TemporaryDirectory(prefix="hia-domain-replay-") as temporary:
        temporary = Path(temporary)
        profile = temporary / "profile"
        record = profiles.prepare(repo, profile, profiles.NATIVE_PROFILE)
        profile_sha = profiles.sha(profiles.canonical(record))
        for path in summaries:
            mode = read_json(path)["consumer_mode"]
            closed = by_mode[mode]
            observed = temporary / (mode + ".json")
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(profile / "hia/native_build_domains.py"),
                    "_replay",
                    "--repo",
                    str(repo),
                    "--hepta-root",
                    str(hepta),
                    "--selected-profile",
                    str(profile),
                    "--selected-profile-sha256",
                    profile_sha,
                    "--consumer-mode",
                    mode,
                    "--output",
                    str(closed),
                    "--replay-report",
                    str(observed),
                ],
                env=clean_environment(),
                check=True,
            )
            actual = bind_domains(repo, path.parent, closed, mode)
            require(
                read_json(path.parent / DOMAINS_REPORT) == actual,
                "domain pair binding differs from actual preserved evidence",
            )
            identities.append(read_json(observed)["native_source_identity"])
        require(
            identities[0] == identities[1],
            "selected modes used different cold compiler sources",
        )
    print(
        json.dumps(
            {
                "schema": SCHEMA,
                "status": "passed",
                "full_gnu_consumers": full_result,
                "selected_native_source_identity": identities[0],
                "full_toolchain_profile": profiles.GNU_PROFILE,
                "selected_producer_profile": profiles.NATIVE_PROFILE,
                **{key: False for key in FLAGS},
            },
            indent=2,
        )
    )
    return 0


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    commands = result.add_subparsers(dest="action", required=True)
    for name in ("qualify", "_selected", "_replay"):
        part = commands.add_parser(name)
        part.add_argument(
            "--repo", type=Path, default=Path(__file__).resolve().parents[1]
        )
        part.add_argument("--hepta-root", type=Path, required=True)
        part.add_argument("--selected-profile", type=Path, required=True)
        part.add_argument("--selected-profile-sha256", required=True)
        part.add_argument(
            "--consumer-mode", choices=("default", "native"), required=True
        )
        part.add_argument("--output", type=Path, required=True)
        if name == "_replay":
            part.add_argument("--replay-report", type=Path, required=True)
            continue
        for option in (
            "native-source-producer",
            "native-source-preparation",
            *BACKENDS,
        ):
            part.add_argument("--" + option, type=Path, required=True)
        for option in (
            "rustc",
            "default-target-dir",
            "native-target-dir",
            "operations-original-workspace",
            "ndu-original-workspace",
            "original-sha2-custody-archive",
        ):
            part.add_argument("--" + option, type=Path)
    part = commands.add_parser("matrix")
    for option in ("repo", "reports", "hepta-root"):
        part.add_argument("--" + option, type=Path, required=True)
    part.add_argument("--expected-revision", required=True)
    part.add_argument("--job-result", required=True)
    return result


def main():
    args = parser().parse_args()
    return {
        "qualify": qualify,
        "_selected": selected_run,
        "_replay": selected_replay,
        "matrix": matrix,
    }[args.action](args)


if __name__ == "__main__":
    raise SystemExit(main())
