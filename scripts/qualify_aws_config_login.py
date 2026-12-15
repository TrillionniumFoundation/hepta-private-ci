#!/usr/bin/env python3
"""Run the complete maintained aws-config login suite on an exact private copy."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import tomllib
import traceback
import xml.etree.ElementTree as ET

VENDOR = Path("codex-rs/third_party/aws-config-1.12.0")
RESOURCES = Path("qualification/aws-config-login")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def describe(root):
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"Source contains a symlink: {path}")
        if path.is_dir():
            continue
        info = path.stat()
        require(stat.S_ISREG(info.st_mode), f"Not a regular file: {path}")
        result[path.relative_to(root).as_posix()] = {
            "bytes": info.st_size,
            "sha256": checksum(path),
            "executable": bool(info.st_mode & 0o111),
        }
    return result


def source_patches(repo, output, expected_omitted):
    manifest = tomllib.loads((repo / "codex-rs/Cargo.toml").read_text())
    lines, omitted = [], []
    for name, spec in sorted(manifest["patch"]["crates-io"].items()):
        if "path" not in spec:
            require("git" in spec, f"Unrecognized patch source: {name}")
            omitted.append(name)
            continue
        require(set(spec) == {"path"}, f"Unreviewed patch options: {name}")
        path = (repo / "codex-rs" / spec["path"]).resolve(strict=True)
        require(path.is_relative_to(repo), f"Patch escapes the checkout: {name}")
        lines.extend(
            [
                f"[patch.crates-io.{json.dumps(name)}]",
                f"path = {json.dumps(str(path))}",
                "",
            ]
        )
    require(sorted(omitted) == expected_omitted, "Unrelated Git patch set changed")
    path = output / "source-patches.toml"
    path.write_text("\n".join(lines))
    return path


def verify_graph(metadata, workspace_lock, frozen, isolated, production=False):
    packages = {row["id"]: row for row in metadata["packages"]}
    nodes = {row["id"]: row for row in metadata["resolve"]["nodes"]}
    root = metadata["resolve"]["root"]
    require(root in nodes, "Metadata lacks its root package")
    if production:
        require(
            packages[root]["name"] == "hepta-aws-login-production-qualification"
            and Path(packages[root]["manifest_path"]).resolve()
            == isolated.parent / "production/Cargo.toml",
            "Metadata describes a different production consumer",
        )
        aws = [key for key in nodes if packages[key]["name"] == "aws-config"]
        require(len(aws) == 1, "Production consumer must select one aws-config")
        selected_aws = aws[0]
    else:
        selected_aws = root
    package = packages[selected_aws]
    require(
        package["name"] == "aws-config"
        and package["version"] == "1.12.0"
        and Path(package["manifest_path"]).resolve() == isolated / "Cargo.toml",
        "Metadata describes a different package or source",
    )
    require(
        {"credentials-login", "default"} <= set(nodes[selected_aws]["features"]),
        "Required default/login features are missing",
    )
    found, pending = set(), [root]
    while pending:
        key = pending.pop()
        if key in found:
            continue
        found.add(key)
        for dependency in nodes[key]["deps"]:
            if not production or any(
                kind["kind"] != "dev" for kind in dependency["dep_kinds"]
            ):
                pending.append(dependency["pkg"])
    require(selected_aws in found, "The consumer does not reach aws-config")

    def coordinate(row):
        return row["name"], row["version"], row.get("source")

    workspace = {
        coordinate(row) for row in tomllib.loads(workspace_lock.read_text())["package"]
    }
    approved_dev = {
        coordinate(row) for row in frozen["additional_standalone_coordinates"]
    }
    omitted = set(frozen["omitted_git_patches"])
    require(
        not ({packages[key]["name"] for key in found} & omitted),
        "An omitted Git patch is required by the selected graph",
    )
    additional = [
        coordinate(packages[key])
        for key in found
        if packages[key].get("source") and coordinate(packages[key]) not in workspace
    ]
    if production:
        require(
            not additional, f"Production dependency coordinates drifted: {additional}"
        )
    else:
        # Test metadata unifies development features into normal dependency nodes.
        # The separate ordinary consumer above establishes the production graph.
        require(
            set(additional) <= approved_dev,
            f"Unreviewed development coordinates: {additional}",
        )
    legacy = {
        (row["name"], row["version"]) for row in frozen["unselected_legacy_coordinates"]
    }
    selected_legacy = [
        coordinate(packages[key])
        for key in found
        if (packages[key]["name"], packages[key]["version"]) in legacy
    ]
    require(not selected_legacy, f"Legacy optional graph selected: {selected_legacy}")
    return {
        "scope": "production-consumer" if production else "complete-test",
        "selected_nodes": len(found),
        "additional_coordinates": sorted(additional),
        "omitted_git_patches_proven_absent": sorted(omitted),
        "selected_legacy_coordinates": selected_legacy,
    }


def suite_inventory(listing, frozen):
    selected, ignored, binaries, total = [], [], {}, 0
    for suite in listing["rust-suites"].values():
        require(
            suite["package-name"] == "aws-config" and suite["status"] == "listed",
            "A suite belongs to a different package or was not listed",
        )
        identifier = suite["binary-id"]
        require(identifier not in binaries, "Duplicate test binary")
        binaries[identifier] = suite["binary-path"]
        for name, case in suite["testcases"].items():
            total += 1
            identity = [identifier, name]
            if case["ignored"]:
                ignored.append(identity)
            else:
                require(
                    case["filter-match"]["status"] == "matches",
                    f"A nonignored test was filtered out: {identity}",
                )
                selected.append(identity)
    require(
        total == listing["test-count"] == frozen["inventory"]["total"] == 270,
        "The complete test inventory changed",
    )
    require(
        sorted(selected) == frozen["inventory"]["selected"]
        and len({tuple(row) for row in selected}) == 269,
        "The complete 269-test executed identity set changed",
    )
    require(
        sorted(ignored)
        == frozen["inventory"]["ignored"]
        == [["aws-config", "ecs::test::real_dns_lookup"]],
        "The original ignored test changed",
    )
    return selected, binaries


def verify_junit(path, expected):
    report = ET.parse(path).getroot()
    cases = list(report.iter("testcase"))
    identities = [(case.get("classname"), case.get("name")) for case in cases]
    require(
        len(identities) == len(set(identities)) == 269
        and set(identities) == {tuple(row) for row in expected},
        "JUnit has missing, extra or duplicate test identities",
    )
    require(
        report.get("tests") == "269"
        and all(
            int(report.get(key, "0")) == 0 for key in ("failures", "errors", "skipped")
        )
        and not any(
            node.tag in {"failure", "error", "skipped"} for node in report.iter()
        ),
        "A complete upstream test failed or was skipped",
    )
    return {
        "executed": len(cases),
        "passed": len(cases),
        "original_ignored": 1,
        "passed_after_retry": [
            list(identity)
            for identity, case in zip(identities, cases, strict=True)
            if any(node.tag in {"flakyFailure", "flakyError"} for node in case)
        ],
        "junit_sha256": checksum(path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, required=True, help="New directory outside the checkout"
    )
    parser.add_argument("--target-dir", type=Path, help="Optional external Cargo cache")
    options = parser.parse_args()
    require(sys.platform == "linux", "This frozen qualification inventory is for Linux")
    repo = Path(__file__).resolve().parents[1]
    output = options.output.resolve()
    require(not output.is_relative_to(repo), "Output must be outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    target = (options.target_dir or output / "target").resolve()
    require(
        not target.is_relative_to(repo), "Cargo target must be outside the checkout"
    )
    resource = repo / RESOURCES
    frozen = json.loads((resource / "manifest.json").read_text())
    record = {
        "schema": "hepta.aws-login-qualification.v1",
        "status": "preparing",
        "commands": [],
    }

    def save():
        (output / "result.json").write_text(
            json.dumps(record, indent=2, sort_keys=True) + "\n"
        )

    environment = os.environ.copy()
    environment.update(CARGO_TARGET_DIR=str(target), NO_COLOR="")

    def run(label, args, required=True):
        record["phase"] = label
        save()
        print(label, flush=True)
        start = time.monotonic()
        with (
            (output / f"{label}.stdout").open("wb") as stdout,
            (output / f"{label}.stderr").open("wb") as stderr,
        ):
            status = subprocess.call(
                args, cwd=repo, env=environment, stdout=stdout, stderr=stderr
            )
        record["commands"].append(
            {
                "label": label,
                "argv": args,
                "exit_code": status,
                "seconds": time.monotonic() - start,
                "stdout_sha256": checksum(output / f"{label}.stdout"),
                "stderr_sha256": checksum(output / f"{label}.stderr"),
            }
        )
        save()
        if required:
            require(status == 0, f"{label} failed ({status}); see retained logs")
        return status

    try:
        vendor = repo / VENDOR
        require(
            describe(vendor) == frozen["vendor_files"],
            "Vendored source or fixture drift",
        )
        isolated = output / "source"
        shutil.copytree(vendor, isolated)
        require(describe(isolated) == frozen["vendor_files"], "Source copy differs")
        require(
            set(frozen["resources"])
            == {"Cargo.lock", "nextest.toml", "production-Cargo.lock"},
            "Qualification resource set changed",
        )
        for name, expected in frozen["resources"].items():
            source = resource / name
            require(checksum(source) == expected["sha256"], f"Resource drift: {name}")
            if name == "production-Cargo.lock":
                continue
            destination = isolated / (
                "Cargo.lock" if name == "Cargo.lock" else ".config/nextest.toml"
            )
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
        source_before = describe(isolated)
        patch = source_patches(repo, output, frozen["omitted_git_patches"])
        storage = output / "storage.toml"
        store = output / "nextest-store"
        storage.write_text(f"[store]\ndir = {json.dumps(str(store))}\n")
        production = output / "production"
        (production / "src").mkdir(parents=True)
        (production / "src/lib.rs").write_text(
            "// Production dependency graph qualification only.\n"
        )
        (production / "Cargo.toml").write_text(
            '[package]\nname = "hepta-aws-login-production-qualification"\n'
            'version = "0.0.0"\nedition = "2021"\npublish = false\n\n'
            "[workspace]\n\n[dependencies]\n"
            "aws-config = { path = "
            + json.dumps(str(isolated))
            + ', features = ["credentials-login"] }\n'
        )
        shutil.copyfile(resource / "production-Cargo.lock", production / "Cargo.lock")
        fixed = [
            patch,
            storage,
            resource / "manifest.json",
            repo / "codex-rs/Cargo.lock",
            Path(__file__),
            production / "Cargo.toml",
            production / "Cargo.lock",
            production / "src/lib.rs",
            *(resource / name for name in frozen["resources"]),
        ]
        fixed_hashes = {str(path): checksum(path) for path in fixed}
        cargo_args = [
            "--manifest-path",
            str(isolated / "Cargo.toml"),
            "--locked",
            "--features",
            "credentials-login",
            "--config",
            str(patch),
        ]
        run(
            "production-metadata",
            [
                "cargo",
                "metadata",
                "--format-version",
                "1",
                "--locked",
                "--manifest-path",
                str(production / "Cargo.toml"),
                "--config",
                str(patch),
            ],
        )
        record["production_graph"] = verify_graph(
            json.loads((output / "production-metadata.stdout").read_text()),
            repo / "codex-rs/Cargo.lock",
            frozen,
            isolated,
            production=True,
        )
        run("metadata", ["cargo", "metadata", "--format-version", "1", *cargo_args])
        metadata = json.loads((output / "metadata.stdout").read_text())
        record["graph"] = verify_graph(
            metadata, repo / "codex-rs/Cargo.lock", frozen, isolated
        )
        test_args = [
            *cargo_args,
            "-p",
            "aws-config",
            "--config-file",
            str(isolated / ".config/nextest.toml"),
            "--tool-config-file",
            "hepta:" + str(storage),
        ]
        run(
            "inventory",
            ["cargo", "nextest", "list", *test_args, "--message-format", "json"],
        )
        listing = json.loads((output / "inventory.stdout").read_text())
        selected, binaries = suite_inventory(listing, frozen)
        record["inventory"] = {
            "selected": selected,
            "ignored": frozen["inventory"]["ignored"],
        }
        record["binaries"] = {}
        for identifier, name in binaries.items():
            path = Path(name)
            require(
                path.is_file() and not path.is_symlink(), "Compiled test binary missing"
            )
            digest = checksum(path)
            shutil.copyfile(path, output / f"binary-{digest}")
            record["binaries"][identifier] = {"path": name, "sha256": digest}
        require(not list(store.rglob("junit.xml")), "A previous JUnit result exists")
        status = run(
            "test",
            ["just", "test", *test_args, "--profile", "default", "--test-threads", "4"],
            required=False,
        )
        reports = sorted(store.rglob("junit.xml"))
        require(
            reports == [store / "default/junit.xml"],
            "Exactly one fresh JUnit report is required",
        )
        shutil.copyfile(reports[0], output / "junit.xml")
        record["source_unchanged"] = (
            describe(isolated) == source_before
            and describe(vendor) == frozen["vendor_files"]
        )
        record["configuration_unchanged"] = all(
            checksum(Path(p)) == h for p, h in fixed_hashes.items()
        )
        record["binaries_unchanged"] = all(
            checksum(Path(row["path"])) == row["sha256"]
            for row in record["binaries"].values()
        )
        require(status == 0, "The original just test invocation failed")
        record["observed"] = verify_junit(output / "junit.xml", selected)
        require(
            record["source_unchanged"]
            and record["configuration_unchanged"]
            and record["binaries_unchanged"],
            "Source, configuration or executable changed during qualification",
        )
        record["status"] = "passed"
        save()
        print(json.dumps({"status": "passed", **record["observed"]}), flush=True)
        return 0
    except Exception:
        record.update(status="failed", error=traceback.format_exc())
        save()
        print(record["error"], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
