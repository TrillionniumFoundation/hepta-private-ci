"""Read one immutable build-only artifact; never execute its archived contents."""

import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPO = "TrillionniumFoundation/hepta-private-ci"
RUN = 46601937482
ARTIFACT = 15464829416
ARCHIVE_BYTES = 1155433
ARCHIVE_SHA256 = "6b6dc8d7410fcac1201fda291a048a7d9b7a334a453a452ef6767ea8a23cb52a"
SUBJECT = "904e9608d4c950d512d8b38f11b49cc1380a9150"
DRIVER = "f0686548475a3c74252551522c5fe5aaab1f840c"
SOURCE_FILES = [
    "justfile", "scripts/run-nextest.py", "scripts/just-shell.py",
    "codex-rs/.cargo/config.toml", "codex-rs/.config/nextest.toml",
    "codex-rs/Cargo.toml", "codex-rs/Cargo.lock",
    "codex-rs/hepta-infer-worker-host/Cargo.toml",
    "codex-rs/hepta-infer-worker-host/src/bin/test_final_use_issuer.rs",
]
LABELS = ["after-prebuild", "after-test-target-build", "after-scoped-fix", "after-format"]


def require(value, message):
    if not value:
        raise ValueError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, stream, code, message, headers, location):
        return None


def api(path):
    url = "https://api.github.com/repos/" + REPO + path
    request = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["ARTIFACT_READ_TOKEN"],
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    return urllib.request.build_opener(NoRedirect()).open(request, timeout=30)


def api_json(path):
    with api(path) as response:
        raw = response.read(2 * 1024 * 1024 + 1)
    require(len(raw) <= 2 * 1024 * 1024, "API response exceeds read bound")
    return json.loads(raw)


def download():
    try:
        response = api("/actions/artifacts/" + str(ARTIFACT) + "/zip")
    except urllib.error.HTTPError as error:
        require(error.code in {301, 302, 303, 307, 308}, "GitHub archive request failed")
        location = error.headers.get("Location", "")
        target = urllib.parse.urlsplit(location)
        require(target.scheme == "https" and target.hostname and not target.username
                and not target.password, "archive redirect is not a plain HTTPS URL")
        # This independent request deliberately carries no GitHub Authorization.
        try:
            response = urllib.request.urlopen(location, timeout=30)
        except Exception:
            raise RuntimeError("redirected archive download failed") from None
    with response:
        raw = response.read(ARCHIVE_BYTES + 1)
    require(len(raw) == ARCHIVE_BYTES and digest(raw) == ARCHIVE_SHA256,
            "original archive byte identity differs")
    return raw


def inspect(raw, output):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) == 49 and len(set(names)) == 49, "original archive member count")
        require(sum(item.file_size for item in archive.infolist()) < 32 * 1024 * 1024,
                "expanded archive exceeds read bound")
        for name in names:
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and "\\" not in name
                    and path.as_posix() == name, "noncanonical archive path")
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files["MANIFEST.json"])
    require(set(files) == set(manifest) | {"MANIFEST.json"}, "manifest coverage")
    for name, pin in manifest.items():
        require(len(files[name]) == pin["bytes"] and digest(files[name]) == pin["sha256"],
                "manifest byte mismatch: " + name)
    (output / "ORIGINAL_MANIFEST.json").write_bytes(files["MANIFEST.json"])
    source = json.loads(files["SOURCE.json"])
    require(source["subject"] == SUBJECT and source["driver"] == DRIVER, "original commits")
    require(source["subject_tree"] == "5acb1fe7b398af4a7510e9b5f9a88ed7faa855ff"
            and source["driver_tree"] == "10605ddba0c3d04d2faa72cef2c5855f332194c7",
            "original trees")
    require(source["native_tests_executed"] is False and source["models_executed"] is False,
            "build-only source scope")
    source_members = {"SOURCE_FILES/" + name for name in SOURCE_FILES}
    require({name for name in files if name.startswith("SOURCE_FILES/")} == source_members,
            "retained source coverage")
    verified_source = {}
    for name in SOURCE_FILES:
        item = api_json("/contents/" + urllib.parse.quote(name, safe="/") + "?ref=" + SUBJECT)
        require(item["type"] == "file" and item["encoding"] == "base64", "Git file identity")
        actual = base64.b64decode(item["content"], validate=False)
        require(actual == files["SOURCE_FILES/" + name], "actual Git source mismatch: " + name)
        git_blob = hashlib.sha1(b"blob " + str(len(actual)).encode() + b"\0" + actual).hexdigest()
        require(git_blob == item["sha"], "Git blob hash mismatch")
        verified_source[name] = dict(bytes=len(actual), sha256=digest(actual), git_blob=git_blob)
    stages = {label: json.loads(files[label + ".json"]) for label in LABELS}
    for label, stage in stages.items():
        require(set(stage) == {"codex", "test_final_use_issuer"}, "fixture scope")
        for name, row in stage.items():
            require(row["executable"] is True, "nonexecutable fixture receipt")
            if name == "test_final_use_issuer":
                actual = files[label + "." + name + ".bin"]
                require(row["archived"] is True and len(actual) == row["bytes"]
                        and digest(actual) == row["sha256"], "actual issuer bytes differ")
            else:
                require(row["archived"] is False, "unexpected CLI custody claim")
        (output / (label + ".json")).write_bytes(files[label + ".json"])
    transitions = [dict(before=a, after=b, changed=[
        name for name in stages[a] if stages[a][name]["sha256"] != stages[b][name]["sha256"]])
        for a, b in zip(LABELS, LABELS[1:])]
    diagnosis = json.loads(files["DIAGNOSIS.json"])
    require(diagnosis["transitions"] == transitions and diagnosis["native_tests_executed"] is False
            and diagnosis["model_executions"] == 0 and diagnosis["qualification_pass"] is False,
            "diagnosis scope or transitions")
    (output / "DIAGNOSIS.json").write_bytes(files["DIAGNOSIS.json"])
    execution = json.loads(files["EXECUTION.json"])
    require(execution["stages"] == stages and execution["failure"] is None
            and execution["native_tests_executed"] is False and execution["model_executions"] == 0,
            "original execution scope")
    names = ["rust-version", "nextest-version", "preflight-format", "prebuild-fixtures",
             "cargo-metadata", "nextest-binaries-only", "scoped-fix", "final-format"]
    require([row["name"] for row in execution["commands"]] == names
            and all(row["exit_code"] == 0 for row in execution["commands"]), "original commands")
    require(not files["SOURCE_DIFF.patch"] and not files["SOURCE_STATUS.txt"], "source mutation")
    temporary = json.loads(files["TEMP_ROOT.json"])
    require(temporary["cleaned"] is True and temporary["root_exists"] is False
            and temporary["cleanup_error"] is None, "owned cleanup")
    return dict(status="artifact_only_readback_passed", run_id=RUN, artifact_id=ARTIFACT,
                archive_bytes=len(raw), archive_sha256=digest(raw),
                archive_members=len(files), manifest_entries=len(manifest),
                full_manifest=manifest, original_source=source, verified_git_source=verified_source,
                stages=stages, diagnosis=diagnosis, original_commands=execution["commands"],
                original_wrapper_wall_seconds=execution["wall_seconds"], temporary=temporary,
                archive_contents_executed=False, native_tests_executed=False, model_executions=0,
                qualification_pass=False,
                historical_scope="This reads run 46601937482, not missing phases of run 46597540897.",
                separate_unknown_operation="The ROG read key native-replay-build-artifact-read-46601937482-fadf-v1 remains UNKNOWN; this read does not settle it.")


def main():
    output = Path(os.environ["READBACK_OUTPUT"]).resolve()
    output.mkdir(parents=True, exist_ok=False)
    repository = Path(__file__).resolve().parents[2]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    require(head == os.environ["EXPECTED_READER_SOURCE"], "reader commit differs")
    shutil.copyfile(__file__, output / "READER.py")
    save(output / "READER_SOURCE.json", dict(commit=head, reader_sha256=digest(Path(__file__).read_bytes()),
        original_artifact=ARTIFACT, original_run=RUN, original_sha256=ARCHIVE_SHA256,
        archive_contents_executed=False, native_tests_executed=False, models_executed=False))
    try:
        metadata = api_json("/actions/artifacts/" + str(ARTIFACT))
        require(metadata["id"] == ARTIFACT and metadata["size_in_bytes"] == ARCHIVE_BYTES
                and metadata["digest"] == "sha256:" + ARCHIVE_SHA256 and not metadata["expired"]
                and metadata["workflow_run"]["id"] == RUN
                and metadata["workflow_run"]["head_sha"] == DRIVER, "original artifact metadata")
        save(output / "ORIGINAL_ARTIFACT_METADATA.json", metadata)
        raw = download()
        with (output / "ORIGINAL.zip").open("xb") as stream:
            stream.write(raw)
        result = inspect(raw, output)
        save(output / "READBACK.json", result)
        print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    except BaseException as error:
        save(output / "READ_FAILURE.json", dict(type=type(error).__name__, message=str(error),
             archive_contents_executed=False, native_tests_executed=False, model_executions=0))
        raise
    finally:
        save(output / "MANIFEST.json", {path.relative_to(output).as_posix(): dict(
            bytes=path.stat().st_size, sha256=digest(path.read_bytes()))
            for path in sorted(output.rglob("*")) if path.is_file()})


if __name__ == "__main__":
    main()
