"""Read two fixed Cell artifacts without executing any archived source or ELF."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPO = "TrillionniumFoundation/hepta-private-ci"
CASES = {
    "formatter": dict(
        artifact=15469282320, run=46612706818, size=87427,
        sha256="8569090fdc85c1edf7c7211bd3ef39da63907657dc3998efe0dcbdbd93d61df6",
        source="712180190b75880467732fa00e19f219edfbbdf1",
        tree="d26d75426ac392247d6dfb209ed259ca4df7277c"),
    "native": dict(
        artifact=15467834825, run=46613402181, size=5024178,
        sha256="d68df6a5f762fba1dfb53322539c8e74e8e1d9bf4e2e359e7bf74f1a007fe8f0",
        source="dbf79fa50e2f21f753a9b5b008b7f39a93abde07",
        tree="dca78712b14dec1b4ca48e04e07e307e5e1038ee"),
}
NATIVE_PATHS = (
    "codex-rs/hepta-neuron", "codex-rs/hepta-infer-core", "codex-rs/hepta-types",
    "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/.cargo",
    "codex-rs/.config/nextest.toml", "codex-rs/rust-toolchain.toml",
    "codex-rs/rustfmt.toml", "justfile", "scripts/run-nextest.py",
    "scripts/format.py", "scripts/just-shell.py", "AGENTS.md",
    "qualification/cell-edge-native-20261201-fadf",
    "qualification/cell-edge-selection-20261201-fadf",
    "qualification/cell-edge-flat-20261201-fadf",
    ".github/workflows/hepta-cell-edge-native.yml",
)
FORMAT_PATHS = (
    "codex-rs/hepta-neuron/src/cell_edge_flat_tests.rs",
    "codex-rs/hepta-neuron/src/cell_edge_selection_tests.rs",
    "codex-rs/rustfmt.toml", "codex-rs/rust-toolchain.toml",
    "codex-rs/Cargo.toml", "codex-rs/hepta-neuron/Cargo.toml",
    "justfile", "scripts/format.py", "scripts/just-shell.py",
    "qualification/cell-flat-format-20261201-fadf/prepare.py",
    ".github/workflows/hepta-cell-flat-format.yml",
)

REQUIRED_NATIVE = (
    "cell_edge::tests::real_cold_upstream_relu_feeds_the_original_downstream_head",
    "cell_edge::tests::direct_path_does_not_call_the_upstream_that_would_refuse",
    "cell_edge::tests::absent_mismatched_and_oversized_sources_refuse_before_encoding",
    "cell_edge::tests::wrong_base_width_and_abstaining_upstream_retain_failed_call_costs",
    "cell_edge_objective::tests::exact_objective_uses_declared_sum_units_without_hidden_normalization",
    "cell_edge_objective::tests::zero_extra_work_and_declared_coefficient_boundaries_are_exact",
    "cell_edge_objective::tests::unrepresentable_objective_and_out_of_budget_rows_are_refused",
    "cell_edge::tests::selection::original_ridge_and_integer_heads_choose_both_structures_under_declared_prices",
    "cell_edge::tests::selection::an_unused_real_edge_is_removed_by_the_declared_exact_tie_rule",
    "cell_edge::tests::selection::missing_source_and_failed_fits_keep_all_attempts_and_never_select_partial_success",
    "cell_edge::tests::selection::original_row_budget_and_exact_ridge_coefficient_are_checked_before_factory_work",
    "cell_edge::tests::selection::flat::feature_matched_flat_fits_and_cold_outputs_match_original_structures_and_priors",
    "cell_edge::tests::selection::flat::flat_controls_keep_refused_fits_and_unused_upstream_value_refusal",
)


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, stream, code, message, headers, location):
        return None


def api(path):
    request = urllib.request.Request("https://api.github.com/repos/" + REPO + path, headers={
        "Authorization": "Bearer " + os.environ["ARTIFACT_READ_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    return urllib.request.build_opener(NoRedirect()).open(request, timeout=30)


def api_json(path):
    with api(path) as response:
        raw = response.read(4 * 1024 * 1024 + 1)
    require(len(raw) <= 4 * 1024 * 1024, "API response exceeds bound")
    return json.loads(raw)


def download(pin):
    try:
        response = api("/actions/artifacts/" + str(pin["artifact"]) + "/zip")
    except urllib.error.HTTPError as error:
        require(error.code in {301, 302, 303, 307, 308}, "GitHub archive request failed")
        location = error.headers.get("Location", "")
        target = urllib.parse.urlsplit(location)
        require(target.scheme == "https" and target.hostname and not target.username
                and not target.password, "archive redirect is not plain HTTPS")
        # Independent request: the GitHub bearer token is not forwarded.
        try:
            response = urllib.request.urlopen(location, timeout=30)
        except Exception:
            raise RuntimeError("redirected archive download failed") from None
    with response:
        raw = response.read(pin["size"] + 1)
    require(identity(raw) == dict(bytes=pin["size"], sha256=pin["sha256"]),
            "original ZIP identity differs")
    return raw


def read_files(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate archive members")
        require(sum(i.file_size for i in archive.infolist()) <= 64 * 1024 * 1024,
                "expanded archive exceeds bound")
        for name in names:
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name
                    and path.as_posix() == name, "noncanonical archive member")
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files["MANIFEST.json"])
    require(set(files) == set(manifest) | {"MANIFEST.json"}, "manifest coverage")
    require(all(identity(files[name]) == pin for name, pin in manifest.items()),
            "original manifest byte mismatch")
    return files, manifest


def git_sources(pin):
    commit = api_json("/git/commits/" + pin["source"])
    require(commit["sha"] == pin["source"] and commit["tree"]["sha"] == pin["tree"],
            "original Git commit/tree differs")
    tree = api_json("/git/trees/" + pin["tree"] + "?recursive=1")
    require(tree["sha"] == pin["tree"] and tree["truncated"] is False, "partial Git tree")
    return {row["path"]: row["sha"] for row in tree["tree"] if row["type"] == "blob"}


def inspect(case, pin, raw, out):
    files, manifest = read_files(raw)
    report = json.loads(files["RESULT.json"])
    require(report["head"] == pin["source"] and report["tree"] == pin["tree"], "source receipt")
    git = git_sources(pin)
    commands = report["commands"]
    require(all(c["exit_code"] == 0 for c in commands), "original command failed")
    for command in commands:
        require(identity(files[command["name"] + ".log"]) == {
            key: command[key] for key in ("bytes", "sha256")}, "command log receipt mismatch")
    if case == "formatter":
        require(report["status"] == "formatted" and report["native_tests_executed"] == 0
                and report["model_executions"] == 0 and report["final_data_reads"] == 0,
                "formatter scope")
        require(len(commands) == 17 and commands[10]["argv"] == [
            "just", "fmt", "--base", "e6325ee1040e3ada1a5424e502e4b840edb8b941"],
            "original formatter command")
        snapshots = {label: report[key] for label, key in (
            ("BEFORE", "before"), ("AFTER", "after"), ("FINAL", "final"))}
        expected = set(FORMAT_PATHS)
        formatted = {
            FORMAT_PATHS[0]: "651c2c00cdd483503aeea3833911003d02f6a54b",
            FORMAT_PATHS[1]: "3735443554a3072841261ee17d08e64f48c81cde",
        }
        for path, expected_blob in formatted.items():
            item = api_json("/contents/" + path + "?ref=d8126625c53f801b5673d991701f3278f7ce0f5c")
            require(item["sha"] == expected_blob and item["encoding"] == "base64",
                    "published formatted source")
            require(base64.b64decode(item["content"]) == files["AFTER/" + path],
                    "formatted source publication differs")
        require(snapshots["AFTER"] == snapshots["FINAL"], "post-format source changed")
    else:
        require(report["status"] == "passed", "native wrapper did not pass")
        snapshots = {label: json.loads(files[label + ".json"])
                     for label in ("SOURCE_BEFORE", "SOURCE_AFTER", "FINAL_SOURCE")}
        expected = {path for path in git if any(
            path == prefix or path.startswith(prefix + "/") for prefix in NATIVE_PATHS)}
        require(len({files[label + ".json"] for label in snapshots}) == 1, "source changed")
        require(report["source_snapshot_files"] == {
            label + ".json": identity(files[label + ".json"]) for label in snapshots
        }, "source snapshot receipt differs")
        tests = report["tests"]
        plain = re.sub(r"\x1b\[[0-9;]*m", "", files["all-crate-tests.log"].decode())
        actual = re.findall(
            r"^\s*PASS[^\n]* (codex-hepta-neuron(?:::\S+)?) (\S+)\s*$", plain, re.MULTILINE)
        require(len(actual) == len(set(actual)) == tests["passed"] == 259
                and tests["skipped"] == tests["retries"] == 0
                and actual == [tuple(row) for row in tests["actual"]], "actual native test list")
        require(re.findall(r"Summary[^\n]*?(\d+) tests run: (\d+) passed, 0 skipped", plain)
                == [("259", "259")], "actual complete summary")
        require(sum(binary == "codex-hepta-neuron" for binary, _ in actual) == 252
                and sum(binary == "codex-hepta-neuron::example/digits_kernel_router"
                        for binary, _ in actual) == 7, "binary test denominators")
        require(tests["required"] == list(REQUIRED_NATIVE) and all(
            ("codex-hepta-neuron", name) in actual for name in tests["required"]),
            "required numerical controls")
        names = [c["name"] for c in commands]
        require(names == ["head", "tree", "ancestry", "initial-status", "rustc", "cargo",
                          "just", "nextest", "all-crate-tests", "scoped-fix", "final-fmt",
                          "diff-check", "final-status", "final-source-diff"], "command order")
        require(commands[8]["argv"] == ["just", "test", "-p", "codex-hepta-neuron",
                    "--all-targets", "--locked", "--retries", "0"]
                and commands[9]["argv"] == ["just", "fix", "-p", "codex-hepta-neuron"]
                and commands[10]["argv"] == ["just", "fmt", "--base",
                    "30d4f13e517ffad9e72efd46b8f63c6517e74250"], "original test/fix/fmt")
        require(not files["final-status.log"] and not files["final-source-diff.log"],
                "native final source not clean")
        require(report["executables"] == report["tested_executables"]
                and len(report["executables"]) == 2, "executable continuity")
        for name, expected_identity in report["executables"].items():
            actual_elf = files["EXECUTABLES/" + name]
            require(actual_elf[:4] == b"\x7fELF" and identity(actual_elf) == expected_identity,
                    "archived original ELF differs")
    source_pins = {}
    for label, snapshot in snapshots.items():
        require(set(snapshot) == expected, "selected source coverage")
        require({n[len(label) + 1:] for n in files if n.startswith(label + "/")} == expected,
                "selected source archive coverage")
        for path, expected_identity in snapshot.items():
            actual = files[label + "/" + path]
            require(identity(actual) == expected_identity, "source manifest mismatch")
            wanted = git[path]
            if case == "formatter" and label != "BEFORE":
                wanted = formatted.get(path, wanted)
            require(blob(actual) == wanted, "source does not match immutable Git")
            source_pins.setdefault(path, {})[label] = dict(**identity(actual), git_blob=wanted)
    (out / "ORIGINAL_MANIFEST.json").write_bytes(files["MANIFEST.json"])
    return dict(status="artifact_only_readback_passed", case=case, original=pin,
                archive_members=len(files), manifest_entries=len(manifest),
                full_manifest=manifest, original_report=report, verified_git_sources=source_pins,
                archive_contents_executed=False, native_tests_executed=False,
                model_executions=0, final_reads=0)


def main():
    case = os.environ["ARTIFACT_CASE"]
    pin = CASES[case]
    out = Path(os.environ["READBACK_OUTPUT"]).resolve()
    out.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[2]
    source = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    require(source == os.environ["EXPECTED_READER_SOURCE"], "observer source differs")
    shutil.copyfile(__file__, out / "READER.py")
    save(out / "READER_SOURCE.json", dict(commit=source, reader=identity(Path(__file__).read_bytes()),
        original=pin, archive_contents_executed=False, native_tests_executed=False, model_executions=0))
    try:
        meta = api_json("/actions/artifacts/" + str(pin["artifact"]))
        require(meta["id"] == pin["artifact"] and meta["size_in_bytes"] == pin["size"]
                and meta["digest"] == "sha256:" + pin["sha256"] and not meta["expired"]
                and meta["workflow_run"]["id"] == pin["run"]
                and meta["workflow_run"]["head_sha"] == pin["source"], "artifact metadata differs")
        save(out / "ORIGINAL_ARTIFACT_METADATA.json", meta)
        raw = download(pin)
        (out / "ORIGINAL.zip").write_bytes(raw)
        result = inspect(case, pin, raw, out)
        save(out / "READBACK.json", result)
        print("ARTIFACT_READBACK_JSON " + json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
        print("ARCHIVE_START " + json.dumps(dict(case=case, **identity(raw))), flush=True)
        for offset in range(0, len(raw), 4096):
            part = raw[offset:offset + 4096]
            print("ARCHIVE_CHUNK " + json.dumps(dict(case=case, offset=offset,
                **identity(part), base64=base64.b64encode(part).decode("ascii"))), flush=True)
        print("ARCHIVE_END " + json.dumps(dict(case=case, **identity(raw))), flush=True)
    except BaseException as error:
        save(out / "READ_FAILURE.json", dict(type=type(error).__name__, message=str(error),
             archive_contents_executed=False, native_tests_executed=False, model_executions=0))
        raise
    finally:
        save(out / "MANIFEST.json", {path.relative_to(out).as_posix(): identity(path.read_bytes())
             for path in sorted(out.rglob("*")) if path.is_file()})


if __name__ == "__main__":
    main()
