"""The original three negative borrow cases with the fixed host dependency path."""
from pathlib import Path
from byte_inputs import require, check_time
from worker_checks import BORROW, BORROW_OBSERVED, command, diagnostics, artifact_pin


def negative_borrow_checks(toolchain, source, tree, target, output, env, artifacts, deadline, meter):
    host_dependencies = target / "ci-test/deps"
    require(artifacts["dependency_directory"] ==
            str(target / "x86_64-unknown-linux-gnu/ci-test/deps"), "fixed_target_dependency_directory")
    check_time(deadline)
    require(host_dependencies.resolve(strict=True) == host_dependencies and host_dependencies.is_dir(),
            "canonical_existing_host_dependency_directory")
    for ident, name, expected, code in BORROW[1:]:
        case = {"id": ident, "passed": False, "source": str(source / name),
                "diagnostics": None, "rmeta": None, "owner_receipt": None}
        BORROW_OBSERVED.append(case)
        case_root = output / ident
        case_root.mkdir(mode=0o700)
        metadata = case_root / "case.rmeta"
        argv = [str(toolchain / "bin/rustc"), "--edition=2024", "--crate-type=lib",
                "--emit=metadata", "--error-format=json", "--target", "x86_64-unknown-linux-gnu",
                "--crate-name", "worker_borrow_" + ident.lower(), str(source / name),
                "-o", str(metadata), "-L", "dependency=" + artifacts["dependency_directory"],
                "-L", "dependency=" + str(host_dependencies)]
        for crate in sorted(artifacts["libraries"]):
            argv.extend(["--extern", crate + "=" + artifacts["libraries"][crate]["path"]])
        streams, receipt = command(argv, tree / "codex-rs", env, output / "commands",
            ident, deadline, 30, 1024 ** 2, meter, expected)
        require(streams["stdout"] == b"", "rustc_diagnostic_stdout_empty")
        checked = diagnostics(streams["stderr"], source / name, code)
        pin = artifact_pin(metadata, output, deadline) if expected == 0 else None
        if expected != 0:
            require(not metadata.exists() and not metadata.is_symlink(), "no_negative_rmeta")
        case.update(passed=True, diagnostics=checked, rmeta=pin, owner_receipt=receipt)
    return list(BORROW_OBSERVED)
