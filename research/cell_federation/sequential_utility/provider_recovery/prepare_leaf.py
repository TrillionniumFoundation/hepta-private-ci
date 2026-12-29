#!/usr/bin/env python3
"""Create a source-bound Cargo leaf without compiling or running any controls."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import tomllib


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def literal(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return json.dumps(value)
    if isinstance(value, list):
        return "[" + ", ".join(literal(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{ " + ", ".join(json.dumps(key) + " = " + literal(item)
                                 for key, item in value.items()) + " }"
    raise TypeError(type(value).__name__)


def tables(document, prefix=()):
    lines = []
    if prefix:
        lines.append("[" + ".".join(json.dumps(part) for part in prefix) + "]")
    for key, value in document.items():
        if not isinstance(value, dict) and not (isinstance(value, list) and value and isinstance(value[0], dict)):
            lines.append(json.dumps(key) + " = " + literal(value))
    lines.append("")
    for key, value in document.items():
        if isinstance(value, dict):
            lines.extend(tables(value, prefix + (key,)))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            for item in value:
                lines.append("[[" + ".".join(json.dumps(part) for part in prefix + (key,)) + "]]")
                for name, field in item.items():
                    lines.append(json.dumps(name) + " = " + literal(field))
                lines.append("")
    return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base", required=True)
    args = parser.parse_args()
    repo = args.repo.resolve(strict=True)
    output = args.output
    output.mkdir()
    records = []
    commands = []

    def git(*argv):
        command = ["git", *argv]
        proc = subprocess.run(command, cwd=repo, capture_output=True)
        commands.append({"argv": command, "exit_code": proc.returncode,
                         "stdout_bytes": len(proc.stdout), "stdout_sha256": sha(proc.stdout),
                         "stderr": proc.stderr.decode()})
        if proc.returncode:
            raise RuntimeError(f"Git read failed: {argv}")
        return proc.stdout

    def read(path):
        return git("show", args.base + ":" + path)

    try:
        actual = git("rev-parse", "HEAD").decode().strip()
        if actual != args.base:
            raise ValueError("source base changed before preparation")
        workspace_raw = read("codex-rs/Cargo.toml")
        workspace = tomllib.loads(workspace_raw.decode())
        inherited = workspace["workspace"]["dependencies"]
        pending = ["codex-rs/hepta-intelligence-eval"]
        packages = {}
        used_workspace = set()
        while pending:
            folder = pending.pop()
            if folder in packages:
                continue
            raw = read(folder + "/Cargo.toml")
            manifest = tomllib.loads(raw.decode())
            packages[folder] = (manifest, raw)
            groups = [manifest]
            groups.extend(manifest.get("target", {}).values())
            for group in groups:
                for section in ("dependencies", "dev-dependencies", "build-dependencies"):
                    for name, dep in group.get(section, {}).items():
                        if not isinstance(dep, dict):
                            continue
                        if dep.get("workspace"):
                            used_workspace.add(name)
                            resolved = inherited[name]
                            origin = "codex-rs"
                        else:
                            resolved = dep
                            origin = folder
                        if isinstance(resolved, dict) and "path" in resolved:
                            target = posixpath.normpath(posixpath.join(origin, resolved["path"]))
                            if not target.startswith("codex-rs/"):
                                raise ValueError("dependency escapes declared Rust source root")
                            pending.append(target)
        lock_raw = read("codex-rs/Cargo.lock")
        lock = tomllib.loads(lock_raw.decode())
        by_name = {}
        for package in lock["package"]:
            by_name.setdefault(package["name"], []).append(package)
        queue = [(manifest["package"]["name"], None) for manifest, _ in packages.values()]
        reached = set()
        while queue:
            name, version = queue.pop()
            choices = [row for row in by_name.get(name, []) if version is None or row["version"] == version]
            if len(choices) != 1:
                raise ValueError(f"ambiguous/missing original lock identity: {name} {version}")
            row = choices[0]
            key = (row["name"], row["version"], row.get("source"))
            if key in reached:
                continue
            reached.add(key)
            for dependency in row.get("dependencies", []):
                parts = dependency.split()
                queue.append((parts[0], parts[1] if len(parts) > 1 else None))
        reachable_names = {name for name, _, _ in reached}
        patches = {}
        patch_folders = set()
        for registry, entries in workspace.get("patch", {}).items():
            selected = {name: value for name, value in entries.items() if name in reachable_names}
            if selected:
                patches[registry] = selected
                for value in selected.values():
                    if "path" in value:
                        patch_folders.add(posixpath.normpath("codex-rs/" + value["path"]))
        selected = sorted(set(packages) | patch_folders)
        tree = git("ls-tree", "-r", "-z", args.base, "--", *selected)
        blobs = []
        for entry in tree.split(b"\0"):
            if not entry:
                continue
            header, path = entry.split(b"\t", 1)
            mode, kind, oid = header.decode().split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError("non-regular dependency source needs separate review")
            blobs.append((path.decode(), oid, mode))
        allowed_overlay = set(git("diff", "--name-only", args.base).decode().splitlines())
        allowed_overlay.update(git("ls-files", "--others", "--exclude-standard").decode().splitlines())
        if any(not path.startswith(("codex-rs/hepta-intelligence-eval/", "research/cell_federation/sequential_utility/provider_recovery/"))
               for path in allowed_overlay):
            raise ValueError("unexpected working overlay outside owned scope")
        for path, oid, mode in blobs:
            raw = git("cat-file", "blob", oid)
            actual_path = repo / path
            if actual_path.exists():
                if actual_path.is_symlink():
                    raise ValueError("source file is not a regular owned path")
                actual_raw = actual_path.read_bytes()
                if actual_raw != raw and path not in allowed_overlay:
                    raise ValueError("unexpected dependency source divergence")
            else:
                actual_path.parent.mkdir(parents=True, exist_ok=True)
                actual_path.write_bytes(raw)
                os.chmod(actual_path, int(mode, 8) & 0o777)
                actual_raw = raw
            records.append({"path": path, "base_blob": oid, "base_sha256": sha(raw),
                            "actual_sha256": sha(actual_raw), "bytes": len(actual_raw),
                            "working_overlay": actual_raw != raw})
        leaf = output / "codex-rs"
        leaf.mkdir()
        for folder in selected:
            relative = Path(folder).relative_to("codex-rs")
            destination = leaf / relative
            destination.mkdir(parents=True)
            for source_path in (repo / folder).iterdir():
                target = destination / source_path.name
                if source_path.is_dir():
                    # Cargo manifest is real in the leaf; source directories
                    # refer to the isolated owned checkout, so scoped fix edits
                    # the same actual Rust bytes later formatted by just fmt.
                    target.symlink_to(source_path.resolve(), target_is_directory=True)
                else:
                    target.write_bytes(source_path.read_bytes())
        package_names = {manifest["package"]["name"] for manifest, _ in packages.values()}
        members = [str(Path(folder).relative_to("codex-rs")) for folder in sorted(packages)]
        generated = {"workspace": {"members": members, "resolver": workspace["workspace"]["resolver"],
                     "package": workspace["workspace"]["package"],
                     "dependencies": {key: inherited[key] for key in sorted(used_workspace)},
                     "lints": workspace["workspace"]["lints"]},
                     "profile": workspace.get("profile", {})}
        if patches:
            generated["patch"] = patches
        leaf_manifest = "\n".join(tables(generated)) + "\n"
        (leaf / "Cargo.toml").write_text(leaf_manifest)
        (leaf / "Cargo.lock").write_bytes(lock_raw)
        config_raw = read("codex-rs/.config/nextest.toml")
        config = tomllib.loads(config_raw.decode())
        removed = []
        for profile_name, profile in config.get("profile", {}).items():
            kept = []
            for override in profile.get("overrides", []):
                names = re.findall(r"package\(([^)]+)\)", override["filter"])
                if names and not set(names) <= package_names:
                    removed.append({"profile": profile_name, "override": override})
                else:
                    kept.append(override)
            if "overrides" in profile:
                profile["overrides"] = kept
        (leaf / ".config").mkdir()
        (leaf / ".config/nextest.toml").write_text("\n".join(tables(config)) + "\n")
        tool_paths = ["justfile", "scripts/just-shell.py", "scripts/run-nextest.py", "scripts/format.py",
                      "codex-rs/rust-toolchain.toml", "codex-rs/clippy.toml", "codex-rs/rustfmt.toml"]
        tool_rows = []
        for path in tool_paths:
            raw = read(path)
            target = repo / path
            if target.exists() and target.read_bytes() != raw:
                raise ValueError("tool source differs from declared base")
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
            if path.startswith("codex-rs/"):
                (leaf / Path(path).name).write_bytes(raw)
            tool_rows.append({"path": path, "sha256": sha(raw), "bytes": len(raw)})
        overlay_rows = []
        for path in sorted(allowed_overlay):
            raw = (repo / path).read_bytes()
            overlay_rows.append({"path": path, "sha256": sha(raw), "bytes": len(raw)})
        result = {"schema": "hepta-provider-recovery-cargo-leaf-v1", "base": args.base,
                  "source_tree": git("rev-parse", args.base + "^{tree}").decode().strip(),
                  "repo": str(repo), "leaf": str(leaf), "members": members,
                  "scope": "Complete selected crate plus original local manifest dependency closure; not full workspace.",
                  "source_directories_are_symlinked_to_owned_checkout": True,
                  "dependency_sources": records, "working_overlay": overlay_rows,
                  "tool_sources": tool_rows, "original_lock_sha256": sha(lock_raw),
                  "leaf_manifest_sha256": sha(leaf_manifest.encode()),
                  "removed_nextest_overrides_for_absent_packages_only": removed,
                  "selected_original_patches": patches, "build_or_controls_executed": False}
        (output / "BUILD_MANIFEST.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps({"members": members, "base_files": len(records), "overlay_files": len(overlay_rows),
                          "build_or_controls_executed": False}))
    finally:
        (output / "READ_COMMANDS.json").write_text(json.dumps(commands, indent=2) + "\n")


if __name__ == "__main__":
    main()
