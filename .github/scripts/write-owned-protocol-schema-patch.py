"""Run the actual stable/experimental fixture writer and export its source diff."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "codex-rs/app-server-protocol/schema"
GENERATOR = "codex-rs/app-server-protocol/scripts/write_schema_fixtures.py"
WRITER_TEST = "schema_fixtures_tests::write_schema_fixtures_from_env"
GENERATED_ZST = (
    "app-server-exports-stable.json.zst",
    "app-server-exports-experimental.json.zst",
)
INPUT_PATHS = (
    "justfile",
    "codex-rs/Cargo.toml",
    "codex-rs/Cargo.lock",
    "codex-rs/rust-toolchain.toml",
    "codex-rs/app-server-protocol",
    "codex-rs/codex-experimental-api-macros",
    "codex-rs/app-server-protocol-noop-macros",
)


def file_pins(paths):
    pins = {}
    for path in paths:
        data = (ROOT / path).read_bytes()
        pins[path] = {
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": hashlib.sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest(),
        }
    return pins


def generated_patch(output, head):
    """Capture new/deleted fixtures without staging the checkout's real index."""
    tracked = subprocess.check_output(
        ["git", "diff", "--name-only", "--no-renames", "-z", "HEAD", "--"], cwd=ROOT
    )
    untracked = subprocess.check_output(
        ["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT
    )
    names = {os.fsdecode(path) for path in (tracked + untracked).split(b"\0") if path}
    if any(not name.startswith(SCHEMA + "/") for name in names):
        raise ValueError("schema generation changed a non-fixture input")
    if (
        subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        != head
    ):
        raise ValueError("schema generation changed the source commit")
    actual_index = subprocess.check_output(
        ["git", "write-tree"], cwd=ROOT, text=True
    ).strip()
    original_tree = subprocess.check_output(
        ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True
    ).strip()
    if actual_index != original_tree:
        raise ValueError("schema generation staged changes in the checkout index")
    files = sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / SCHEMA).rglob("*")
        if path.is_file()
    )
    index = output / "schema-private.index"
    environment = {**os.environ, "GIT_INDEX_FILE": str(index)}
    try:
        subprocess.run(
            ["git", "read-tree", head], cwd=ROOT, env=environment, check=True
        )
        subprocess.run(
            ["git", "add", "-A", "--", SCHEMA], cwd=ROOT, env=environment, check=True
        )
        staged = subprocess.check_output(
            ["git", "ls-files", "-z", "--", SCHEMA], cwd=ROOT, env=environment
        )
        if set(files) != {os.fsdecode(path) for path in staged.split(b"\0") if path}:
            raise ValueError("generated fixture files are absent from the patch index")
        patch = subprocess.check_output(
            [
                "git",
                "diff",
                "--cached",
                "--binary",
                "--full-index",
                "--no-ext-diff",
                "--no-textconv",
                head,
                "--",
                SCHEMA,
            ],
            cwd=ROOT,
            env=environment,
        )
        tree = subprocess.check_output(
            ["git", "write-tree"], cwd=ROOT, env=environment, text=True
        ).strip()
    finally:
        if index.exists():
            index.unlink()
    (output / "schema-fixtures.patch").write_bytes(patch)
    after = file_pins(files)
    (output / "generated-files.json").write_text(
        json.dumps(after, indent=2) + "\n", encoding="utf-8"
    )
    for name in GENERATED_ZST:
        path = ROOT / SCHEMA / "precomputed" / name
        if path.is_file():
            target = output / "generated-precomputed" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
    return {
        "patch_sha256": hashlib.sha256(patch).hexdigest(),
        "patch_bytes": len(patch),
        "generated_tree": tree,
        "changed_paths": sorted(names),
        "generated_file_count": len(after),
    }


def main():
    output = Path(os.environ["RUNNER_TEMP"]) / "integration-schema"
    output.mkdir(parents=True, exist_ok=True)
    record = {
        "status": "running",
        "generators": [],
        "validation_applies_to": "event source plus generated fixture patch",
    }
    head = None
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip()
        if head != os.environ["GITHUB_SHA"]:
            raise ValueError("schema checkout differs from the event commit")
        if subprocess.check_output(
            ["git", "status", "--porcelain=v1", "-z", "--untracked-files=all"], cwd=ROOT
        ):
            raise ValueError("schema writer requires a clean event checkout")
        tree = subprocess.check_output(
            ["git", "rev-parse", "HEAD^{tree}"], cwd=ROOT, text=True
        ).strip()
        record.update({"source_sha": head, "source_tree": tree})
        actual_rust = subprocess.check_output(
            ["rustc", "--version", "--verbose"], cwd=ROOT / "codex-rs", text=True
        )
        if not actual_rust.startswith("rustc 1.99.0 "):
            raise ValueError("schema generation requires the reviewed Rust 1.99.0")
        record["rustc_verbose"] = actual_rust
        tracked = subprocess.check_output(
            ["git", "ls-files", "-z", "--", *INPUT_PATHS], cwd=ROOT
        )
        paths = sorted(os.fsdecode(path) for path in tracked.split(b"\0") if path)
        before = file_pins(paths)
        (output / "input-pins.json").write_text(
            json.dumps(before, indent=2) + "\n", encoding="utf-8"
        )
        immutable_paths = [path for path in paths if not path.startswith(SCHEMA + "/")]
        for name in GENERATED_ZST:
            source = ROOT / SCHEMA / "precomputed" / name
            target = output / "original-precomputed" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        for name, arguments in (("stable", []), ("experimental", ["--experimental"])):
            command = [sys.executable, str(ROOT / GENERATOR), *arguments]
            path = output / f"generate-{name}.log"
            with path.open("wb") as log:
                result = subprocess.run(
                    command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=False
                )
            data = path.read_bytes()
            plain = re.sub(
                r"\x1b\[[0-?]*[ -/]*[@-~]", "", data.decode("utf-8", errors="replace")
            )
            print(plain, end="", flush=True)
            writer_ran = (
                len(
                    re.findall(
                        rf"^test {re.escape(WRITER_TEST)} \.\.\. ok$",
                        plain,
                        flags=re.MULTILINE,
                    )
                )
                == 1
            )
            one_passed = (
                re.search(r"test result: ok\. 1 passed; 0 failed; 0 ignored;", plain)
                is not None
            )
            record["generators"].append(
                {
                    "name": name,
                    "command": command,
                    "exit": result.returncode,
                    "writer_test_passed": writer_ran and one_passed,
                    "log_sha256": hashlib.sha256(data).hexdigest(),
                }
            )
            if result.returncode != 0 or not writer_ran or not one_passed:
                raise ValueError(
                    f"actual {name} Rust fixture writer did not pass exactly once"
                )
            if file_pins(immutable_paths) != {
                path: before[path] for path in immutable_paths
            }:
                raise ValueError("generator changed source or a locked input")
        record["patch"] = generated_patch(output, head)
        # These real tests compare freshly derived schemas with the generated files.
        command = [
            "just",
            "test",
            "--locked",
            "-p",
            "codex-app-server-protocol",
            "--lib",
            "-E",
            "test(schema_fixtures_tests::)",
            "--test-threads",
            "1",
            "--retries",
            "0",
            "--no-tests",
            "fail",
        ]
        path = output / "generated-fixture-validation.log"
        with path.open("wb") as log:
            result = subprocess.run(
                command,
                cwd=ROOT / "codex-rs",
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        data = path.read_bytes()
        plain = re.sub(
            r"\x1b\[[0-?]*[ -/]*[@-~]", "", data.decode("utf-8", errors="replace")
        )
        print(plain, end="", flush=True)
        four_passed = (
            re.search(r"Summary\s+\[[^\]]+\]\s+4 tests run:\s+4 passed", plain)
            is not None
        )
        record["fixture_validation"] = {
            "command": command,
            "exit": result.returncode,
            "four_original_tests_passed": four_passed,
            "log_sha256": hashlib.sha256(data).hexdigest(),
        }
        if result.returncode != 0 or not four_passed:
            raise ValueError(
                "fresh stable/experimental fixture validation did not pass"
            )
        if file_pins(immutable_paths) != {
            path: before[path] for path in immutable_paths
        }:
            raise ValueError("fixture validation changed source or a locked input")
        final_patch = generated_patch(output, head)
        if final_patch != record["patch"]:
            raise ValueError("fixture validation changed the generated files")
        record["status"] = "generated-and-validated"
    except BaseException as error:
        record["status"] = "failed"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        if head is not None and record["status"] != "generated-and-validated":
            try:
                record["patch"] = generated_patch(output, head)
            except BaseException as error:
                record["patch_capture_error"] = {
                    "type": type(error).__name__,
                    "message": str(error),
                }
        (output / "result.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()
