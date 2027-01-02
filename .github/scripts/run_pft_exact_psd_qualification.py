"""Opt-in qualification of frozen PFT PSD ingress; no model activation."""

import argparse
from hashlib import sha1, sha256
import io
import json
from pathlib import Path, PurePosixPath
import platform
import shutil
import subprocess
import sys
import tarfile
import time

INPUT_MANIFEST_SHA256 = (
    "2804fae32da5db685e13fd815d251558051445adf5ed5c40a8fd1181cb03010b"
)
SELECTED_ARCHIVES = ("core_small.tar.gz", "width64_0.tar.gz")
POSITIVE_INPUTS = {f"pythia_width_{width}.json" for width in (1, 4, 16, 32, 64)}
NEGATIVE_INPUTS = {
    "reject_tampered_diagonal.json",
    "reject_stale_source_head.json",
    "reject_duplicate_sample.json",
    "reject_different_row_oracle.json",
    "reject_legacy_profile_new_witness.json",
    "reject_noncanonical_integer.json",
}
CHARPOLY_INPUT_MANIFEST_SHA256 = (
    "3219153d3d943cf874c36109950007470c72bd3c59cc6f1abfc119d608e51bf9"
)
CHARPOLY_NEGATIVE_INPUTS = {
    "reject_negative_gram.json",
    "reject_stale_source_head.json",
    "reject_duplicate_sample.json",
    "reject_different_row_oracle.json",
    "reject_unknown_profile.json",
    "reject_forbidden_exact_witness.json",
    "reject_forbidden_null_transform.json",
    "reject_noncanonical_decimal.json",
}


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def regular_bytes(path, limit):
    info = path.lstat()
    if path.is_symlink() or not path.is_file() or info.st_nlink != 1:
        raise ValueError(f"expected a regular single-link file: {path}")
    if info.st_size > limit:
        raise ValueError(f"file exceeds byte limit: {path}")
    raw = path.read_bytes()
    if len(raw) != info.st_size:
        raise ValueError(f"file changed while reading: {path}")
    return raw


def leaf_name(value):
    if not isinstance(value, str) or not value or "\\" in value:
        raise ValueError("invalid fixture filename")
    if PurePosixPath(value).parts != (value,) or value in (".", ".."):
        raise ValueError("fixture filename must be a single relative component")
    return value


def prepare(bundles, output, *, charpoly=False):
    manifest_sha = CHARPOLY_INPUT_MANIFEST_SHA256 if charpoly else INPUT_MANIFEST_SHA256
    bundle_schema = (
        "hepta.pft.charpoly-input-bundles.v1"
        if charpoly
        else "hepta.pft.native-input-bundles.v1"
    )
    archives_to_read = ("charpoly_inputs.tar.gz",) if charpoly else SELECTED_ARCHIVES
    negative_inputs = CHARPOLY_NEGATIVE_INPUTS if charpoly else NEGATIVE_INPUTS
    bundle_raw = regular_bytes(bundles / "BUNDLE_MANIFEST.json", 65536)
    bundle = json.loads(bundle_raw)
    if bundle.get("schema") != bundle_schema:
        raise ValueError("unsupported archive manifest")
    if bundle.get("input_manifest_sha256") != manifest_sha:
        raise ValueError("archive manifest names a different input set")
    committed_manifest = regular_bytes(bundles / "INPUT_MANIFEST.json", 65536)
    if sha256(committed_manifest).hexdigest() != manifest_sha:
        raise ValueError("committed input manifest changed")
    (output / "BUNDLE_MANIFEST.json").write_bytes(bundle_raw)
    destination = output / "native_inputs"
    destination.mkdir()
    seen, members, archives = set(), [], []
    total = 0
    for filename in archives_to_read:
        records = [item for item in bundle["archives"] if item["file"] == filename]
        if len(records) != 1:
            raise ValueError("archive identity is missing or repeated")
        item = records[0]
        raw = regular_bytes(bundles / filename, 2 * 1024 * 1024)
        git_blob = sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if (
            len(raw) != item["bytes"]
            or sha256(raw).hexdigest() != item["sha256"]
            or git_blob != item["git_blob_sha"]
        ):
            raise ValueError(f"archive bytes changed: {filename}")
        names = [leaf_name(name) for name in item["contains"]]
        if len(names) != len(set(names)) or len(names) > 64:
            raise ValueError("invalid archive member inventory")
        expected, observed = {"native_inputs/" + name for name in names}, set()
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            for member in archive:
                if (
                    member.name not in expected
                    or member.name in observed
                    or member.name in seen
                    or not member.isfile()
                    or member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE)
                    or member.sparse is not None
                    or any(key.startswith("GNU.sparse") for key in member.pax_headers)
                ):
                    raise ValueError(
                        f"unsafe or unexpected archive member: {member.name}"
                    )
                parts = PurePosixPath(member.name).parts
                if len(parts) != 2 or parts[0] != "native_inputs":
                    raise ValueError("archive member escapes native_inputs")
                if member.size < 0 or member.size > 8 * 1024 * 1024:
                    raise ValueError("archive member exceeds byte budget")
                total += member.size
                if total > 32 * 1024 * 1024:
                    raise ValueError("archive expansion exceeds total byte budget")
                stream = archive.extractfile(member)
                if stream is None:
                    raise ValueError("regular archive member has no data")
                data = stream.read(member.size + 1)
                if len(data) != member.size:
                    raise ValueError("archive member length mismatch")
                target = destination / leaf_name(parts[1])
                with target.open("xb") as file:
                    file.write(data)
                members.append(
                    {
                        "file": member.name,
                        "bytes": len(data),
                        "sha256": sha256(data).hexdigest(),
                    }
                )
                seen.add(member.name)
                observed.add(member.name)
        if observed != expected:
            raise ValueError("archive members do not match the declared inventory")
        archives.append(
            {"file": filename, "sha256": item["sha256"], "git_blob_sha": git_blob}
        )
    manifest_raw = (destination / "INPUT_MANIFEST.json").read_bytes()
    if manifest_raw != committed_manifest:
        raise ValueError("extracted input manifest differs from committed bytes")
    manifest = json.loads(manifest_raw)
    positives = {
        item["file"] for item in manifest["inputs"] if item["expected_exit"] == 0
    }
    negatives = {
        item["file"] for item in manifest["inputs"] if item["expected_exit"] == 1
    }
    if (
        len(manifest["inputs"]) != len(POSITIVE_INPUTS) + len(negative_inputs)
        or positives != POSITIVE_INPUTS
        or negatives != negative_inputs
    ):
        raise ValueError(
            "qualification fixture inventory differs from the selected frozen profile"
        )
    for item in manifest["inputs"]:
        raw = regular_bytes(destination / leaf_name(item["file"]), 8 * 1024 * 1024)
        if sha256(raw).hexdigest() != item["sha256"]:
            raise ValueError("frozen request digest changed")
        if item["expected_exit"] == 0:
            candidate = destination / leaf_name(item["expected_candidate"])
            if digest(candidate) != item["expected_candidate_sha256"]:
                raise ValueError("frozen candidate digest changed")
    save(
        output / "PREPARE_RECEIPT.json",
        {
            "schema": (
                "hepta.pft.charpoly-psd-ci-prepare.v1"
                if charpoly
                else "hepta.pft.exact-psd-ci-prepare.v1"
            ),
            "input_manifest_sha256": manifest_sha,
            "bundle_manifest_sha256": sha256(bundle_raw).hexdigest(),
            "archives": archives,
            "members": members,
            "expanded_bytes": total,
            "positive_inputs": len(POSITIVE_INPUTS),
            "negative_inputs": len(negative_inputs),
            "new_model_forward": False,
            "physical_decentralization_measured": False,
        },
    )
    return destination


def command(output, name, argv, cwd):
    started = time.perf_counter()
    with (output / (name + ".stdout")).open("xb") as stdout:
        with (output / (name + ".stderr")).open("xb") as stderr:
            result = subprocess.run(
                argv, cwd=cwd, stdout=stdout, stderr=stderr, check=False
            )
    record = {
        "argv": argv,
        "cwd": str(cwd),
        "exit_code": result.returncode,
        "elapsed_seconds": time.perf_counter() - started,
        "stdout_sha256": digest(output / (name + ".stdout")),
        "stderr_sha256": digest(output / (name + ".stderr")),
    }
    save(output / (name + ".command.json"), record)
    print(json.dumps({"phase": name, **record}), flush=True)
    return result.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source-sha", required=True)
    parser.add_argument(
        "--charpoly",
        action="store_true",
        help="Run the original 11 fixtures, then 13 proofless fixtures, before one fix/fmt",
    )
    args = parser.parse_args()
    repo = args.repository.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    receipt = {
        "schema": "hepta.pft.exact-psd-ci.v1",
        "source_sha": args.source_sha,
        "new_model_forward": False,
        "physical_decentralization_measured": False,
        "complete_tests_repeated": False,
        "charpoly_requested": args.charpoly,
        "passed": False,
    }
    try:
        head = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=repo, text=True
        ).strip()
        if head != args.source_sha:
            raise ValueError("checkout does not match the workflow source SHA")
        subprocess.run(["git", "diff", "--exit-code"], cwd=repo, check=True)
        receipt.update(
            source_tree=subprocess.check_output(
                ["git", "rev-parse", "HEAD^{tree}"], cwd=repo, text=True
            ).strip(),
            python=sys.version,
            platform=platform.platform(),
            helper_sha256=digest(Path(__file__)),
        )
        continuation = (
            repo / "research/pft_boundary_solver_20261214/continuation_20261217"
        )
        inputs = prepare(continuation / "native_qualification/fixtures", output)
        charpoly_output = output / "charpoly"
        if args.charpoly:
            charpoly_output.mkdir()
            charpoly_inputs = prepare(
                continuation / "native_qualification/charpoly_fixtures",
                charpoly_output,
                charpoly=True,
            )
        cwd = repo / "codex-rs"
        for name, argv in (
            ("rustc-version", ["rustc", "--version", "--verbose"]),
            ("cargo-version", ["cargo", "--version"]),
        ):
            if command(output, name, argv, cwd):
                raise RuntimeError(f"{name} failed")
        if command(
            output,
            "example-unit-tests",
            [
                "just",
                "test",
                "--locked",
                "-p",
                "codex-hepta-neuron",
                "--example",
                "head_sdd_compile",
            ],
            cwd,
        ):
            raise RuntimeError("example unit tests failed")
        receipt["example_unit_tests_passed"] = True
        if command(
            output,
            "build-example",
            [
                "cargo",
                "build",
                "--locked",
                "-p",
                "codex-hepta-neuron",
                "--example",
                "head_sdd_compile",
            ],
            cwd,
        ):
            raise RuntimeError("native example build failed")
        binary = cwd / "target/debug/examples/head_sdd_compile"
        receipt["binary_sha256"] = digest(binary)
        runner = continuation / "automatic_congruence/run_native_fixtures.py"
        receipt["runner_sha256"] = digest(runner)
        if command(
            output,
            "native-fixtures",
            [
                sys.executable,
                str(runner),
                "--binary",
                str(binary),
                "--inputs",
                str(inputs),
                "--output",
                str(output / "receipts"),
                "--source-commit",
                head,
                "--timeout",
                "120",
            ],
            repo,
        ):
            raise RuntimeError("native fixture qualification failed")
        receipt["fixtures_passed"] = True
        if args.charpoly:
            charpoly_runner = continuation / "proofless_psd/run_charpoly_fixtures.py"
            receipt["charpoly_runner_sha256"] = digest(charpoly_runner)
            if command(
                output,
                "charpoly-fixtures",
                [
                    sys.executable,
                    str(charpoly_runner),
                    "--binary",
                    str(binary),
                    "--inputs",
                    str(charpoly_inputs),
                    "--output",
                    str(charpoly_output / "receipts"),
                    "--source-commit",
                    head,
                    "--timeout",
                    "120",
                    "--reference-checker",
                    str(runner),
                ],
                repo,
            ):
                raise RuntimeError("proofless native fixture qualification failed")
            receipt["charpoly_fixtures_passed"] = True
        receipt["binary_sha256_after_fixtures"] = digest(binary)
        if receipt["binary_sha256_after_fixtures"] != receipt["binary_sha256"]:
            raise RuntimeError("native binary changed between fixture profiles")
        fix_status = command(
            output,
            "just-fix",
            ["just", "fix", "-p", "codex-hepta-neuron", "--locked"],
            cwd,
        )
        fmt_status = command(output, "just-fmt", ["just", "fmt"], cwd)
        patch = subprocess.check_output(["git", "diff", "--binary"], cwd=repo)
        (output / "post-test-source.patch").write_bytes(patch)
        status = subprocess.check_output(["git", "status", "--porcelain=v1"], cwd=repo)
        (output / "post-test-source-status.txt").write_bytes(status)
        paths = subprocess.check_output(
            ["git", "diff", "--name-only", "-z"], cwd=repo
        ).split(b"\0")
        changed = []
        for raw_path in paths:
            if not raw_path:
                continue
            relative = Path(raw_path.decode())
            source = repo / relative
            if relative.is_absolute() or ".." in relative.parts or source.is_symlink():
                raise ValueError("unexpected post-test source path")
            if source.is_file():
                target = output / "post-test-source" / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            changed.append(str(relative))
        receipt.update(
            just_fix_exit_code=fix_status,
            just_fmt_exit_code=fmt_status,
            source_changes=changed,
            source_patch_sha256=sha256(patch).hexdigest(),
            source_mutations_review_required=bool(patch),
        )
        if fix_status or fmt_status:
            raise RuntimeError(
                "post-test fix or fmt failed; original diagnostics retained"
            )
        if patch:
            raise RuntimeError(
                "post-test source changes require review; patch and full files retained"
            )
        receipt["passed"] = True
    except (
        OSError,
        ValueError,
        KeyError,
        RuntimeError,
        tarfile.TarError,
        subprocess.CalledProcessError,
    ) as error:
        receipt["error"] = str(error)
        print(f"PFT PSD qualification failed: {error}", file=sys.stderr)
    finally:
        save(output / "CI_RECEIPT.json", receipt)
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
