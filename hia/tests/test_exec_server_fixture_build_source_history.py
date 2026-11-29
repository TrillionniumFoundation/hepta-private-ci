"""Verify the real exec-server Bazel test-resource source transition."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from file_update_oracle import exec_server_fixture_build_source_history as current
from file_update_oracle import exec_server_fixture_source_history as previous


def main(repo, report):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    actual = git("rev-parse", "HEAD:" + current.DEPENDENCY).decode().strip()
    if actual != current.CURRENT_TREE:
        raise RuntimeError("unexpected current exec-server resource tree")
    listing = git("ls-tree", "-r", "-z", actual)
    physical = current.reverse_resource_tree(
        repo, current.DEPENDENCY, current.ORIGINAL_TREE, actual, listing)
    rows = listing[:-1].split(b"\0")
    paths = {current.LEAF, *previous.LEAVES, *previous.previous.LEAVES}
    controls = []

    def passed(name):
        controls.append({"name": name, "passed": True})

    with tempfile.TemporaryDirectory(prefix="exec-resource-source-controls-") as tmp:
        root = Path(tmp)
        for name in sorted(paths):
            source = repo / current.DEPENDENCY / name
            target = root / current.DEPENDENCY / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

        def project(data=listing, relative=current.DEPENDENCY,
                    expected=current.ORIGINAL_TREE, actual=current.CURRENT_TREE):
            return current.reverse_resource_tree(root, relative, expected, actual, data)

        def reject(name, fn):
            try:
                fn()
            except (RuntimeError, FileNotFoundError) as error:
                controls.append({"name": name, "passed": True, "rejected": True,
                                 "message": str(error)})
            else:
                raise AssertionError("unexpected acceptance: " + name)

        def pack(records):
            return b"\0".join(records) + b"\0"

        first = project()
        assert first["actual_leaf_count"] == 144
        assert first["previous_projection"]["previous_projection"]["previous_projection"][
            "projected_original_tree"] == current.ORIGINAL_TREE
        passed("complete-current-and-original-trees")
        assert project(pack(list(reversed(rows)))) == first
        passed("order-independent-listing")

        invalid = (
            ("wrong-relative", lambda: project(relative="codex-rs/other")),
            ("wrong-original", lambda: project(expected="0" * 40)),
            ("wrong-current", lambda: project(actual=previous.CURRENT_TREE)),
            ("missing-leaf", lambda: project(pack(rows[:-1]))),
            ("extra-leaf", lambda: project(pack(rows + [b"100644 blob " + b"0" * 40 + b"\textra.rs"]))),
            ("duplicate-leaf", lambda: project(pack(rows + [rows[0]]))),
            ("missing-terminator", lambda: project(listing[:-1])),
            ("extra-terminator", lambda: project(listing + b"\0")),
            ("wrong-build-blob", lambda: project(listing.replace(
                current.AFTER.encode() + b"\tBUILD.bazel",
                current.BEFORE.encode() + b"\tBUILD.bazel"))),
            ("invalid-mode", lambda: project(listing.replace(rows[0], rows[0].replace(b"100644", b"120000", 1)))),
            ("invalid-kind", lambda: project(listing.replace(rows[0], rows[0].replace(b"blob", b"commit", 1)))),
        )
        for name, fn in invalid:
            reject(name, fn)
        target = root / current.DEPENDENCY / current.LEAF
        build = target.read_bytes()
        target.write_bytes(build + b"\n")
        reject("physical-build-drift", project)
        target.write_bytes(build)
        target.chmod(0o755)
        reject("physical-build-executable", project)
        target.chmod(0o644)
        saved = root / "saved-build"
        target.rename(saved)
        target.symlink_to(saved)
        reject("physical-build-symlink", project)
        target.unlink()
        saved.rename(target)
        target.unlink()
        reject("physical-build-missing", project)
        target.write_bytes(build)
        for name in sorted(set(previous.LEAVES) | set(previous.previous.LEAVES)):
            path = root / current.DEPENDENCY / name
            before = path.read_bytes()
            path.write_bytes(before + b"\n")
            reject("preceding-leaf-" + name, project)
            path.write_bytes(before)
        before = project()
        replacement = root / "same-bytes"
        replacement.write_bytes(target.read_bytes())
        os.replace(replacement, target)
        after = project()
        assert before != after and before["actual_tree"] == after["actual_tree"]
        passed("same-bytes-new-inode-changes-proof")

    assert current.reverse_resource_tree(
        repo, current.DEPENDENCY, current.ORIGINAL_TREE, actual, listing) == physical
    passed("terminal-physical-source-recapture")
    assert len(controls) == 24 and sum(row.get("rejected", False) for row in controls) == 20
    result = {"schema": "codex.hia.exec-server-test-resource-source-controls.v1",
              "passed": True, "tests": len(controls), "errors": [], "failures": [],
              "actual_tree": actual, "controls": controls, "physical_source_admission": physical,
              "platform_behavior_equivalence_claimed": False}
    with report.open("x") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    main(args.repo.resolve(strict=True), args.report)
