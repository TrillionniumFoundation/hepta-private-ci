"""Install pinned official tools locally and continue the recorded format gate."""

import hashlib
import io
import json
import os
import pathlib
import ssl
import subprocess
import sys
import tarfile
import time
import traceback
import urllib.request


BASE = pathlib.Path("/home/qian-qi/HeptaRuntimeTasks/ndu-portfolio-audit-20261208-456586")
WORK = BASE / "native-paired-minimal-fixture-v1"
REPO = WORK / "repo"
OUTPUT = WORK / "preparation-v2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def download(url, maximum, destination):
    request = urllib.request.Request(url, headers={"User-Agent": "HeptaNativeFixtureAudit/1"})
    with urllib.request.urlopen(request, timeout=60, context=ssl.create_default_context()) as response:
        assert response.geturl().startswith("https://")
        data = response.read(maximum + 1)
    assert len(data) <= maximum
    destination.write_bytes(data)
    return data


def official_asset(repository, tag, asset_name):
    api = f"https://api.github.com/repos/{repository}/releases/tags/{tag}"
    label = repository.replace("/", "-") + "-" + tag
    metadata = download(api, 2 * 1024 * 1024, OUTPUT / (label + ".release.json"))
    release = json.loads(metadata)
    assert release["tag_name"] == tag
    assets = [asset for asset in release["assets"] if asset["name"] == asset_name]
    assert len(assets) == 1
    asset = assets[0]
    expected_url = f"https://github.com/{repository}/releases/download/{tag}/{asset_name}"
    assert asset["browser_download_url"] == expected_url
    data = download(expected_url, 100 * 1024 * 1024, OUTPUT / asset_name)
    assert len(data) == asset["size"]
    published_digest = asset.get("digest")
    if published_digest is None:
        checksum_asset = [x for x in release["assets"] if x["name"] == asset_name + ".sha256"]
        assert len(checksum_asset) == 1, "No independent official asset checksum"
        checksums = download(expected_url + ".sha256", 16384, OUTPUT / (asset_name + ".sha256"))
        published_digest = "sha256:" + checksums.decode().split()[0]
    assert published_digest == "sha256:" + sha(data)
    return data, {"repository": repository, "tag": tag, "url": expected_url,
                  "metadata_sha256": sha(metadata), "sha256": sha(data), "bytes": len(data),
                  "official_digest": published_digest, "TLS_verified": True}


def snapshot():
    names = subprocess.run(["git", "ls-files", "-c", "-o", "--exclude-standard", "-z"],
                           cwd=REPO, capture_output=True, check=True).stdout.decode().split("\0")
    out = {}
    for name in sorted(set(names) - {""}):
        path = REPO / name
        data = os.fsencode(os.readlink(path)) if path.is_symlink() else path.read_bytes()
        out[name] = {"sha256": sha(data), "bytes": len(data)}
    return out


def command(label, argv, cwd, env, timeout=600):
    start = time.monotonic()
    out, err = OUTPUT / (label + ".stdout.log"), OUTPUT / (label + ".stderr.log")
    with out.open("wb") as stdout, err.open("wb") as stderr:
        p = subprocess.run(argv, cwd=cwd, env=env, stdout=stdout, stderr=stderr, timeout=timeout)
    row = {"argv": argv, "cwd": str(cwd), "exit_code": p.returncode,
           "wall_seconds": time.monotonic() - start,
           "stdout": {"sha256": sha(out.read_bytes()), "bytes": out.stat().st_size},
           "stderr": {"sha256": sha(err.read_bytes()), "bytes": err.stat().st_size}}
    (OUTPUT / (label + ".json")).write_text(json.dumps(row, indent=2) + "\n")
    return row


def main():
    OUTPUT.mkdir(exist_ok=False)
    result = {"schema": "hepta.native-fixture-tool-and-format.v2", "commands": [], "tools": {},
              "original_preparation_result_sha256": sha((WORK / "PREPARATION_RESULT.json").read_bytes()),
              "new_neural_requests": 0, "native_tests_executed": 0}
    try:
        before = snapshot()
        result["before_source"] = before
        tools = OUTPUT / "bin"
        tools.mkdir()
        data, result["tools"]["dotslash"] = official_asset(
            "meta/dotslash", "v0.5.9", "dotslash-linux-musl.x86_64.tar.gz")
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            members = archive.getmembers()
            assert len(members) == 1 and members[0].isreg() and members[0].name == "dotslash"
            executable = archive.extractfile(members[0]).read()
        (tools / "dotslash").write_bytes(executable)
        (tools / "dotslash").chmod(0o755)
        result["tools"]["dotslash"]["executable_sha256"] = sha(executable)
        assert (REPO / ".bazelversion").read_text().strip() == "9.0.0"
        data, result["tools"]["bazel"] = official_asset(
            "bazelbuild/bazel", "9.0.0", "bazel-9.0.0-linux-x86_64")
        (tools / "bazel").write_bytes(data)
        (tools / "bazel").chmod(0o755)
        env = dict(os.environ)
        env["PATH"] = str(tools) + ":" + str(BASE / "candidate-full/format-tools-v3/bin") + ":/home/qian-qi/.cargo/bin:" + env["PATH"]
        env["UV_PROJECT_ENVIRONMENT"] = str(BASE / "candidate-full/format-env-v4")
        env["TMPDIR"] = str(WORK / "tmp")
        env["CARGO_BUILD_JOBS"] = "2"
        env["DOTSLASH_CACHE_DIR"] = str(OUTPUT / "dotslash-cache")
        for label, argv, cwd in (
            ("DOTSLASH_VERSION", [str(tools / "dotslash"), "--version"], REPO),
            ("BAZEL_VERSION", [str(tools / "bazel"), "--version"], REPO),
            ("FMT", ["/home/qian-qi/.cargo/bin/just", "fmt"], REPO / "codex-rs"),
        ):
            row = command(label, argv, cwd, env)
            result["commands"].append(row)
            assert row["exit_code"] == 0, label
        after_format = snapshot()
        allowed = set(json.loads((WORK / "PREPARATION_RESULT.json").read_bytes())["applied_files"])
        changed = [n for n in sorted(set(before) | set(after_format)) if before.get(n) != after_format.get(n)]
        result["format_changed_paths"] = changed
        assert set(changed) <= allowed
        result["formatted_files"] = {n: after_format[n] for n in sorted(allowed)}
        row = command("BAZEL_LOCK_UPDATE", ["/home/qian-qi/.cargo/bin/just", "bazel-lock-update"], REPO, env)
        result["commands"].append(row)
        after_metadata = snapshot()
        changed = [n for n in sorted(set(after_format) | set(after_metadata)) if after_format.get(n) != after_metadata.get(n)]
        result["metadata_changed_paths"] = changed
        result["metadata_file_pins"] = {n: after_metadata.get(n) for n in changed}
        (OUTPUT / "WORKTREE.patch").write_bytes(subprocess.run(["git", "diff", "--binary"], cwd=REPO, capture_output=True, check=True).stdout)
        assert row["exit_code"] == 0, "BAZEL_LOCK_UPDATE"
        assert set(changed) <= {"MODULE.bazel.lock", "codex-rs/Cargo.lock"}, "unrelated metadata drift"
        result["status"] = "prepared_pending_metadata_review" if changed else "prepared"
    except BaseException as error:
        result.update(status="failed", error=repr(error), traceback=traceback.format_exc())
    before_source = result.pop("before_source", None)
    if before_source is not None:
        (OUTPUT / "BEFORE_SOURCE.json").write_text(json.dumps(before_source, indent=2) + "\n")
        result["before_source_manifest_sha256"] = sha((OUTPUT / "BEFORE_SOURCE.json").read_bytes())
    (OUTPUT / "RESULTS.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"receipt_sha256": sha((OUTPUT / "RESULTS.json").read_bytes()), **result}), flush=True)
    return 0 if result["status"].startswith("prepared") else 1


if __name__ == "__main__":
    sys.exit(main())
