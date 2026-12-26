"""Require real, separately bound CLI binaries for the existing Noise skew tests.

The complete Exec owner runs against the minimum supported release. The manual
script's current/current smoke and pinned latest-release pair are separate
stages, with the same two original Rust tests and original nextest profile.
"""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tarfile
import time
import tomllib
from urllib.parse import unquote
from urllib.request import urlopen
import xml.etree.ElementTree as ET

import exec_server_resume_guard as resume_guard


PACKAGE = "codex-exec-server"
BINARY = PACKAGE + "::relay"
TESTS = (
    "version_skew::current_app_server_runs_commands_on_released_exec_server_over_noise",
    "version_skew::released_app_server_runs_commands_on_current_exec_server_over_noise",
)
CURRENT_ENV = "CODEX_TEST_CURRENT_CODEX"
RELEASED_ENV = "CODEX_TEST_RELEASED_CODEX"
LOCK = "hia/exec_server_releases.json"
FIXTURE = "codex-rs/exec-server/tests/relay/version_skew.rs"
FIXTURE_SHA256 = "2935b62481d6958de7613dede407d79611ba27f3175d518aa50b9e763ee74683"
PROTOCOL = "codex-rs/exec-server-protocol/src/lib.rs"
PACKAGES = {"codex-cli": "cli", PACKAGE: "exec-server",
            "codex-utils-hia-native": "utils/hia-native"}
EXEC_NATIVE = {"hia-native", "hia-native-fd", "hia-native-noise-framing"}
PAIR_FILTER = "binary(=relay) & (" + " | ".join("test(=" + name + ")" for name in TESTS) + ")"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def record(path):
    path = Path(path)
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode), "expected a regular fixture input: " + str(path))
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    after = path.lstat()
    fields = ("st_dev", "st_ino", "st_size", "st_mode", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, name) == getattr(after, name) for name in fields),
            "fixture changed while hashing: " + str(path))
    return {"path": str(path), "bytes": after.st_size, "sha256": digest,
            "mode": stat.S_IMODE(after.st_mode)}


def save(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    return record(path)


def recheck(records):
    for previous in records:
        require(record(previous["path"]) == previous,
                "Exec compatibility input changed: " + previous["path"])
    return {"unchanged": True, "inputs": len(records)}


def load_releases(repo):
    value = json.loads((repo / LOCK).read_text())
    require(value.get("schema") == "codex.hia.exec-server-release-fixtures.v1"
            and value.get("target") == "x86_64-unknown-linux-musl"
            and value.get("minimum_source") == PROTOCOL, "unrecognized release fixture lock")
    rows = value.get("roles", [])
    require([row.get("role") for row in rows] == ["minimum", "latest"],
            "minimum and pinned latest release layers are both required")
    match = re.findall(r'MINIMUM_SUPPORTED_CODEX_VERSION:\s*&str\s*=\s*"([0-9.]+)"',
                       (repo / PROTOCOL).read_text())
    require(match == [rows[0].get("version")], "minimum release differs from the protocol contract")
    for row in rows:
        version = row.get("version", "")
        require(re.fullmatch(r"\d+\.\d+\.\d+", version) and row.get("repository") == "openai/codex"
                and row.get("tag") == "rust-v" + version
                and all(re.fullmatch(r"[0-9a-f]{40}", row.get(key, ""))
                        for key in ("source_commit", "tag_object"))
                and re.fullmatch(r"[0-9a-f]{64}", row.get("archive_sha256", ""))
                and all(type(row.get(key)) is int and row[key] > 0
                        for key in ("release_id", "asset_id", "archive_bytes")),
                "release identity must use exact official metadata")
        binary = "codex-" + value["target"]
        require(row.get("binary_member") == binary and row.get("asset_name") == binary + ".tar.gz"
                and row.get("download_url") == "https://github.com/openai/codex/releases/download/"
                + row["tag"] + "/" + row["asset_name"], "release URL or member differs from the pin")
    return rows


def source_binding(repo, config, native, env):
    names = {LOCK, PROTOCOL, FIXTURE, "hia/exec_server_version_support.py",
             "codex-rs/Cargo.lock", "codex-rs/cli/src/main.rs",
             "codex-rs/exec-server/src/lib.rs", "codex-rs/.config/nextest.toml"}
    names.update("codex-rs/" + directory + "/Cargo.toml" for directory in PACKAGES.values())
    inputs = [record(repo / name) for name in sorted(names)] + [record(config)]
    require(record(repo / FIXTURE)["sha256"] == FIXTURE_SHA256,
            "version-skew Rust fixture needs renewed review")
    original = tomllib.loads((repo / "codex-rs/.config/nextest.toml").read_text())
    configured = tomllib.loads(config.read_text())
    store = configured.pop("store", None)
    require(configured == original and isinstance(store, dict)
            and Path(store.get("dir", "")).is_absolute(),
            "Exec owner must retain the original profile and test deadlines")
    if native:
        library = Path(env.get("CODEX_HIA_NATIVE_LIB_DIR", ""))
        require(library.is_absolute(), "native current CLI requires this run's native library directory")
        for name in ("build.json", "libcodex_hia_fd_transfer.a", "libcodex_hia_exec_noise_framing.a"):
            inputs.append(record(library / name))
    else:
        require("CODEX_HIA_NATIVE_LIB_DIR" not in env, "default CLI cannot inherit native input")
    return {"inputs": inputs, "releases": load_releases(repo), "native": native}


def download_release(row, directory):
    """One bounded official download; retain a partial file on any failure."""
    directory.mkdir(parents=True)
    partial = directory / (row["asset_name"] + ".partial")
    archive = directory / row["asset_name"]
    started = time.monotonic()
    digest = hashlib.sha256()
    size = 0
    with urlopen(row["download_url"], timeout=60) as response, partial.open("xb") as output:
        while True:
            require(time.monotonic() - started < 600, "release download exceeded its 600-second budget")
            block = response.read(1024 * 1024)
            require(time.monotonic() - started < 600, "release download exceeded its 600-second budget")
            if not block:
                break
            size += len(block)
            require(size <= row["archive_bytes"], "release archive exceeds its pinned size")
            output.write(block)
            digest.update(block)
        output.flush()
        os.fsync(output.fileno())
    require(size == row["archive_bytes"] and digest.hexdigest() == row["archive_sha256"],
            "release archive differs from official pinned bytes")
    partial.rename(archive)
    return extract_release(row, archive, directory / "codex")


def extract_release(row, archive, destination):
    archive_before = record(archive)
    require(archive_before["bytes"] == row["archive_bytes"]
            and archive_before["sha256"] == row["archive_sha256"], "unverified release archive")
    found = False
    with tarfile.open(archive, "r|gz") as bundle:
        for member in bundle:
            path = PurePosixPath(member.name)
            require(not path.is_absolute() and ".." not in path.parts,
                    "release archive contains an unsafe path")
            if member.isdir():
                continue
            require(member.isfile() and member.name == row["binary_member"] and not found
                    and 0 < member.size <= 1024 * 1024 * 1024,
                    "release archive must contain the one pinned regular binary")
            found = True
            with bundle.extractfile(member) as source, destination.open("xb") as output:
                shutil.copyfileobj(source, output, length=1024 * 1024)
                os.fchmod(output.fileno(), 0o755)
                output.flush()
                os.fsync(output.fileno())
            require(destination.stat().st_size == member.size, "truncated extracted binary")
    require(found and record(archive) == archive_before, "release archive changed or binary is missing")
    with destination.open("rb") as stream:
        head = stream.read(20)
    require(head[:6] == b"\x7fELF\x02\x01" and head[18:20] == b"\x3e\x00",
            "pinned release is not an x86-64 ELF")
    require(destination.stat().st_nlink == 1, "release executable is not an independent file")
    return {"release": row, "archive": archive_before, "binary": record(destination)}


def cli_command(native):
    command = ["cargo", "build", "--locked", "-p", "codex-cli", "--bin", "codex",
               "--message-format=json"]
    if native:
        command.extend(["--features", "codex-cli/hia-native,codex-exec-server/hia-native"])
    return command


def package_unit(repo, row, package):
    directory = (repo / "codex-rs" / PACKAGES[package]).resolve(strict=True)
    package_id = row.get("package_id", "")
    identity, _, version = package_id.rpartition("#")
    require(identity.startswith("path+file://") and version.split("@", 1)[0] == package
            and Path(unquote(identity[len("path+file://"):])).resolve() == directory
            and row.get("manifest_path") == str(directory / "Cargo.toml"),
            "current CLI dependency is not from this checkout: " + package)
    target, profile, features = row.get("target", {}), row.get("profile", {}), row.get("features")
    require(isinstance(features, list) and all(isinstance(x, str) for x in features)
            and len(features) == len(set(features)) and profile.get("test") is False
            and not any(x.startswith("qualification") for x in features)
            and Path(target.get("src_path", "")).is_absolute()
            and Path(target["src_path"]).resolve().is_relative_to(directory),
            "current CLI dependency source, profile or features differ: " + package)
    return target, set(features)


def capture_current(repo, log, target, native, snapshot, item):
    """Preserve an emitted current CLI before success-only Cargo admission."""
    messages, parse_error = [], None
    for line in log.read_text().splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            require(isinstance(row, dict), "Cargo message is not an object")
            messages.append(row)
        except (ValueError, TypeError) as error:
            parse_error = str(error)
            break
    artifacts = [row for row in messages if row.get("reason") == "compiler-artifact"]
    cli = [row for row in artifacts if row.get("target", {}).get("name") == "codex"
           and row.get("target", {}).get("kind") == ["bin"]]
    preservation = {"cargo_log": record(log), "parse_error": parse_error, "binaries": []}
    item["preservation"] = preservation
    if len(cli) == 1:
        artifact, features = package_unit(repo, cli[0], "codex-cli")
        require(artifact.get("src_path") == str((repo / "codex-rs/cli/src/main.rs").resolve()),
                "current CLI bin source differs")
        executable = Path(cli[0].get("executable") or "")
        require(executable.is_absolute() and executable.resolve().is_relative_to(target.resolve())
                and str(executable) in cli[0].get("filenames", []), "current CLI escaped this target")
        prior = record(executable)
        require(prior["mode"] & 0o111, "current CLI artifact is not executable")
        snapshot.parent.mkdir(parents=True)
        with executable.open("rb") as source, snapshot.open("xb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)
            os.fchmod(output.fileno(), prior["mode"])
            output.flush()
            os.fsync(output.fileno())
        frozen = record(snapshot)
        require(record(executable) == prior and all(frozen[k] == prior[k] for k in ("bytes", "sha256", "mode"))
                and snapshot.stat().st_nlink == 1
                and (snapshot.stat().st_dev, snapshot.stat().st_ino) !=
                (executable.stat().st_dev, executable.stat().st_ino), "current CLI copy is not independent")
        preservation["binaries"].append({"original": prior, "frozen": frozen, "artifact": cli[0]})
    save(snapshot.parent.parent / "current-cargo-preservation.json", preservation)
    require(parse_error is None and messages and messages[-1].get("reason") == "build-finished"
            and [row.get("success") for row in messages if row.get("reason") == "build-finished"] == [True]
            and len(cli) == 1 and len(preservation["binaries"]) == 1,
            "current CLI build did not finish successfully with one bound executable")
    require(("hia-native" in features) is native, "current CLI feature mode differs")
    units = {}
    for package in (PACKAGE, "codex-utils-hia-native"):
        rows = [row for row in artifacts if row.get("manifest_path") ==
                str((repo / "codex-rs" / PACKAGES[package] / "Cargo.toml").resolve())
                and row.get("target", {}).get("kind") == ["lib"]]
        if package == PACKAGE:
            require(len(rows) == 1, "current CLI needs one actual Exec-server library artifact")
        if rows:
            require(len(rows) == 1, "duplicate current CLI dependency artifact")
            _, enabled = package_unit(repo, rows[0], package)
            if package == PACKAGE:
                require((enabled == EXEC_NATIVE) if native else not enabled,
                        "current CLI did not compile the actual Exec-server mode")
            elif native:
                require({"fd-transfer", "exec-noise-framing"} <= enabled,
                        "current CLI is missing native FD or Noise bridge features")
            units[package] = rows[0]
    require(not native or "codex-utils-hia-native" in units, "native bridge artifact is missing")
    return {"mode": "native" if native else "default", "binary": frozen,
            "cargo_log": preservation["cargo_log"], "cli": cli[0], "dependencies": units}


def inventory_command(native, config, filtered=False):
    command = ["cargo", "nextest", "list", "--locked", "-p", PACKAGE, "--config-file", str(config),
               "--profile", "local", "--ignore-default-filter", "--run-ignored", "all",
               "--message-format=json"]
    if native:
        command.extend(["--features", PACKAGE + "/hia-native"])
    if filtered:
        command.extend(["-E", PAIR_FILTER])
    return command


def inventory_selection(data, original=None):
    """Validate compiled identities without opening execution-host filesystem paths."""
    suites = data.get("rust-suites")
    require(isinstance(suites, dict) and suites, "missing actual Exec test inventory")
    selected, excluded, test_skips = [], [], []
    listed_binaries, skipped_binaries, empty_binaries = [], [], []
    if original is not None:
        require(data.get("rust-build-meta") == original["data"].get("rust-build-meta")
                and set(suites) == set(original["data"]["rust-suites"]), "filtered build inventory differs")
    for binary, suite in suites.items():
        require(suite.get("binary-id") == binary and suite.get("package-name") == PACKAGE,
                "unexpected Exec test binary")
        cases = suite.get("testcases")
        require(isinstance(cases, dict), "malformed Exec test inventory")
        if original is not None:
            prior = original["data"]["rust-suites"][binary]
            require({k: v for k, v in suite.items() if k not in ("testcases", "status")} ==
                    {k: v for k, v in prior.items() if k not in ("testcases", "status")},
                    "filtered Exec binary descriptor changed")
            if suite.get("status") == "skipped":
                require(not cases, "skipped binary still lists cases")
                skipped_binaries.append(binary)
                if not prior["testcases"]:
                    empty_binaries.append(binary)
                excluded.extend([[binary, name] for name in prior["testcases"]])
                continue
            require(set(cases) == set(prior["testcases"]), "filtered case inventory changed")
        require(suite.get("status") == "listed", "Exec binary was not listed")
        listed_binaries.append(binary)
        if not cases:
            empty_binaries.append(binary)
        for name, case in cases.items():
            require(case.get("kind") == "test" and type(case.get("ignored")) is bool,
                    "malformed Exec test entry")
            key = [binary, name]
            if original is not None:
                prior_case = original["data"]["rust-suites"][binary]["testcases"][name]
                require({k: v for k, v in case.items() if k != "filter-match"} ==
                        {k: v for k, v in prior_case.items() if k != "filter-match"},
                        "filtered test identity changed")
            match = case.get("filter-match")
            if match == {"status": "matches"}:
                selected.append(key)
            else:
                require(original is not None and match == {"status": "mismatch", "reason": "expression"},
                        "unexpected Exec test exclusion")
                excluded.append(key)
                test_skips.append(key)
    expected = sorted([[BINARY, name] for name in TESTS])
    require(all(key in selected for key in expected), "both actual version-skew tests are required")
    require(all(suites[BINARY]["testcases"][name]["ignored"] is False for name in TESTS),
            "version-skew fixtures must remain ordinary tests")
    require(type(data.get("test-count")) is int and data["test-count"] ==
            sum(len(suite["testcases"]) for suite in suites.values()),
            "Exec listed test count differs from actual case records")
    if original is None:
        require(type(data.get("test-count")) is int and data["test-count"] == len(selected),
                "full Exec compiled count differs")
    else:
        require(sorted(selected) == expected and sorted(selected + excluded) == original["selected"],
                "version-skew filter did not select exactly the two original IDs")
    # Nextest 0.9.154 skip_counts() distinguishes listed test mismatches from
    # RustTestSuiteStatus::Skipped. A listed empty suite is not a skipped suite.
    return {"data": data, "selected": sorted(selected),
            "excluded": sorted(excluded),
            "compiled_binary_ids": sorted(suites), "listed_binary_ids": sorted(listed_binaries),
            "selected_binary_ids": sorted({binary for binary, _ in selected}),
            "skipped_binary_ids": sorted(skipped_binaries), "empty_binary_ids": sorted(empty_binaries),
            "test_skip_ids": sorted(test_skips), "reported_test_skip_count": len(test_skips)}


def inventory(path, original=None):
    data = json.loads(path.read_text())
    selected = inventory_selection(data, original)
    binaries = [record(Path(suite.get("binary-path", "")))
                for suite in data["rust-suites"].values() if suite["status"] == "listed"]
    return {**selected, "record": record(path), "binaries": binaries}


def admit_junit(path, stderr, selection):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    actual = [[case.get("classname"), case.get("name")] for case in cases]
    require(len(actual) == len({tuple(key) for key in actual}) and sorted(actual) == selection["selected"],
            "Exec JUnit differs from its actual compiled selection")
    require(not any(any(case.find(tag) is not None for tag in
                        ("failure", "error", "skipped", "flakyFailure", "flakyError")) for case in cases),
            "Exec JUnit contains failed, skipped or retried cases")
    for suite in root.iter("testsuite"):
        require(int(suite.get("tests", "-1")) == len(list(suite.iter("testcase")))
                and all(int(suite.get(k, "0")) == 0 for k in ("failures", "errors", "skipped")),
                "Exec JUnit aggregate differs")
    plain = re.sub(r"\x1b\[[0-9;:]*m", "", stderr.read_text(errors="replace"))
    skipped = [int(x) for x in re.findall(r"(\d+)\s+(?:tests?\s+)?skipped\b", plain)]
    count = len(selection["test_skip_ids"])
    require(selection["reported_test_skip_count"] == count
            and set(selection["listed_binary_ids"]).isdisjoint(selection["skipped_binary_ids"])
            and sorted(selection["listed_binary_ids"] + selection["skipped_binary_ids"]) ==
            selection["compiled_binary_ids"], "Exec binary selection partition differs")
    require((bool(skipped) if count else True) and all(x == count for x in skipped),
            "Exec runner skip count differs from the compiled selection")
    binary_skips = [int(x) for x in re.findall(r"(\d+)\s+(?:binary|binaries)\s+skipped\b", plain)]
    binary_count = len(selection["skipped_binary_ids"])
    require((bool(binary_skips) if binary_count else True) and all(x == binary_count for x in binary_skips),
            "Exec runner binary skip count differs from the compiled selection")
    return {"tests": len(actual), "test_ids": sorted(actual), "junit": record(path),
            "selected_inventory": selection["record"], "excluded_count": len(selection["excluded"]),
            "reported_test_skip_count": count, "skipped_binary_ids": selection["skipped_binary_ids"],
            "listed_binary_ids": selection["listed_binary_ids"], "empty_binary_ids": selection["empty_binary_ids"]}


def run_owner(run, repo, native, config, environment, dependencies, owner_command, qualification=None):
    mode = "native" if native else "default"
    prefix = mode + "-" + PACKAGE
    env = dict(environment)
    env.pop(CURRENT_ENV, None)
    env.pop(RELEASED_ENV, None)
    root = run.output / "exec-server-fixtures"
    (root / mode).mkdir(parents=True)
    source = run.stage(prefix + "-source-admission", depends=dependencies,
                       check=lambda _: source_binding(repo, config, native, env))
    deps = (*dependencies, source)
    snapshot = root / mode / "current/codex"
    current = run.stage(prefix + "-current-cli", cli_command(native), cwd=repo / "codex-rs", env=env,
                        depends=deps, check=lambda item: capture_current(repo, Path(item["stdout"]),
                            Path(env["CARGO_TARGET_DIR"]), native, snapshot, item))
    full = run.stage(prefix + "-inventory", inventory_command(native, config),
                     cwd=repo / "codex-rs", env=env, depends=(*deps, current),
                     check=lambda item: inventory(Path(item["stdout"])))
    pair = run.stage(prefix + "-skew-inventory", inventory_command(native, config, True),
                     cwd=repo / "codex-rs", env=env, depends=(full,),
                     check=lambda item: inventory(Path(item["stdout"]), full["result"]))
    retained = (qualification.capture_existing_stage(
        run, repo, PACKAGE, native, config, full, (*deps, current), prefix)
        if qualification is not None else None)
    releases = {}
    # These cached stage objects are actual attempts from this Run, never a
    # silent retry or a mutable global download cache shared with another run.
    cached = getattr(run, "exec_release_stages", {})
    run.exec_release_stages = cached
    if source["status"] == "passed":
        for row in source["result"]["releases"]:
            role = row["role"]
            key = (role, row["tag"], row["archive_sha256"])
            if key not in cached:
                name = "exec-release-" + role
                acquired = run.stage(name + "-download", depends=(source,),
                    check=lambda _, selected=row: download_release(selected, root / selected["role"]))
                executable = acquired.get("result", {}).get("binary", {}).get("path", "unavailable")
                def version(item, admitted=acquired, selected=row):
                    require(Path(item["stdout"]).read_text().strip() == "codex-cli " + selected["version"],
                            "release binary --version differs from its exact pin")
                    recheck([admitted["result"]["archive"], admitted["result"]["binary"]])
                    return admitted["result"]
                cached[key] = run.stage(name + "-version", [executable, "--version"],
                    cwd=repo / "codex-rs", env=env, depends=(acquired,), check=version)
            releases[role] = cached[key]
    else:
        releases = {role: run.stage(prefix + "-" + role + "-unavailable", depends=(source,))
                    for role in ("minimum", "latest")}
    store = Path(tomllib.loads(config.read_text())["store"]["dir"])
    junit = store / "local/junit.xml"
    results = {}
    for layer, selected in (("minimum", full), ("current-smoke", pair), ("latest", pair)):
        release = current if layer == "current-smoke" else releases[layer]
        name = prefix if layer == "minimum" else prefix + "-" + layer
        layer_deps = (*deps, current, selected, release)
        if qualification is not None:
            layer_deps += (retained,)
        records = []
        layer_env = dict(env)
        if all(item["status"] == "passed" for item in layer_deps):
            current_binary, other_binary = current["result"]["binary"], release["result"]["binary"]
            layer_env[CURRENT_ENV] = current_binary["path"]
            layer_env[RELEASED_ENV] = other_binary["path"]
            records = [*source["result"]["inputs"], current["result"]["cargo_log"], current_binary,
                       selected["result"]["record"], *full["result"]["binaries"]]
            if layer != "current-smoke":
                records.extend([release["result"]["archive"], other_binary])
            for bound in (current_binary, other_binary):
                run.summary["external_artifact_hashes"][bound["path"]] = bound["sha256"]
        def admit_pair(_, bound=records, label=layer, peer=release):
            require(label == "current-smoke" or current["result"]["binary"]["sha256"] !=
                    peer["result"]["binary"]["sha256"],
                    "a cross-version layer cannot use the current binary as its released peer")
            return recheck(bound)
        admitted = run.stage(name + "-binary-admission", depends=layer_deps, check=admit_pair)
        if junit.exists():
            shutil.copyfile(junit, run.output / "reports" / (name + "-previous.xml"))
            junit.unlink()
        command = owner_command(PACKAGE, native, config)
        if layer != "minimum":
            command.extend(["-E", PAIR_FILTER, "--test-threads", "1"])
        def result(item, chosen=selected, stage_name=name, label=layer):
            saved = run.output / "reports" / (stage_name + ".xml")
            shutil.copyfile(junit, saved)
            value = admit_junit(saved, Path(item["stderr"]), chosen["result"])
            if qualification is not None:
                value["exact_execution"] = qualification.verify_execution(
                    retained, saved, chosen["result"]["selected"])
            return {**value, "layer": label, "released_compatibility": label != "current-smoke"}
        tested = run.stage(name, command, cwd=repo / "codex-rs", env=layer_env,
                           depends=(*layer_deps, admitted), check=result)
        # Posthash is independent of the test's success, including failed JUnit.
        post = run.stage(name + "-binary-posthash", depends=(admitted,),
                         check=lambda _, bound=records: recheck(bound))
        if qualification is not None and not native and layer == "minimum":
            resume_guard.run_stage(run, repo, config, env, full, tested, post, retained)
        results[layer] = {"test_stage": tested["name"], "status": tested["status"],
                          "posthash_status": post["status"],
                          "current": layer_env.get(CURRENT_ENV), "peer": layer_env.get(RELEASED_ENV),
                          "released_compatibility": layer != "current-smoke"}
    report = {"schema": "codex.hia.exec-server-version-coverage.v1", "mode": mode, "layers": results,
              "status": "passed" if all(row["status"] == row["posthash_status"] == "passed"
                                          for row in results.values()) else "failed",
              "minimum_full_owner": True, "all_three_layers_required": True}
    run.summary.setdefault("exec_version_coverage", {})[mode] = report
    save(run.output / "reports" / (prefix + "-version-coverage.json"), report)
    run.save()
