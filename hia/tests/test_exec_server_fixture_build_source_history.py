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
from file_update_oracle import exec_server_forward_source_history as forward


def main(repo, report):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    head_tree = git("rev-parse", "HEAD:" + current.DEPENDENCY).decode().strip()
    head_listing = git("ls-tree", "-r", "-z", head_tree)
    forward_proof, listing = forward.reverse_forward_tree(
        repo, forward.DEPENDENCY, forward.ORIGINAL_TREE, head_tree, head_listing)
    actual = forward.PREVIOUS_TREE
    # Run every original resource control on the exact recovered predecessor;
    # its physical leaves are unchanged and still read from the actual checkout.
    if actual != current.CURRENT_TREE:
        raise RuntimeError("unexpected preceding exec-server resource tree")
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
    # Additional current-tree controls; none replaces the original 24.
    forward_controls = []
    with tempfile.TemporaryDirectory(prefix="exec-forward-source-controls-") as tmp:
        root = Path(tmp)
        for name in sorted(paths | set(forward.LEAVES)):
            source = repo / forward.DEPENDENCY / name
            target = root / forward.DEPENDENCY / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

        def project_forward(data=head_listing, actual_tree=head_tree,
                            expected=forward.ORIGINAL_TREE):
            return forward.reverse_forward_tree(
                root, forward.DEPENDENCY, expected, actual_tree, data)

        def reject_forward(name, fn):
            try:
                fn()
            except (RuntimeError, FileNotFoundError) as error:
                forward_controls.append({"name": name, "passed": True, "rejected": True,
                                         "message": str(error)})
            else:
                raise AssertionError("unexpected forward source acceptance: " + name)

        proof, restored = project_forward()
        assert restored == listing and proof["changed_source_leaves"] == 5
        assert proof["previous_projection"]["actual_tree"] == actual
        forward_controls.append({"name": "exact-five-leaf-inverse", "passed": True})
        head_rows = head_listing[:-1].split(b"\0")
        assert project_forward(pack(list(reversed(head_rows)))) == (proof, restored)
        forward_controls.append({"name": "order-independent-listing", "passed": True})
        reject_forward("wrong-tree", lambda: project_forward(actual_tree=actual))
        reject_forward("wrong-original", lambda: project_forward(expected="0" * 40))
        reject_forward("missing-leaf", lambda: project_forward(pack(head_rows[:-1])))
        reject_forward("duplicate-leaf", lambda: project_forward(pack(head_rows + [head_rows[0]])))
        reject_forward("missing-terminator", lambda: project_forward(head_listing[:-1]))
        reject_forward("extra-terminator", lambda: project_forward(head_listing + b"\0"))
        reject_forward("invalid-mode", lambda: project_forward(head_listing.replace(
            b"100644 blob ", b"120000 blob ", 1)))
        reject_forward("invalid-kind", lambda: project_forward(head_listing.replace(
            b"100644 blob ", b"100644 commit ", 1)))
        for name, (before, after) in forward.LEAVES.items():
            reject_forward("wrong-git-leaf-" + name, lambda: project_forward(
                head_listing.replace(after.encode() + b"\t" + name.encode(),
                                     before.encode() + b"\t" + name.encode())))
            target = root / forward.DEPENDENCY / name
            data = target.read_bytes()
            target.write_bytes(data + b"\n")
            reject_forward("physical-drift-" + name, project_forward)
            target.write_bytes(data)
            target.chmod(0o755)
            reject_forward("physical-executable-" + name, project_forward)
            target.chmod(0o644)
        target = root / forward.DEPENDENCY / next(iter(forward.LEAVES))
        saved = root / "saved-forward"
        target.rename(saved)
        target.symlink_to(saved)
        reject_forward("physical-symlink", project_forward)
        target.unlink()
        reject_forward("physical-missing", project_forward)
        saved.rename(target)
        before = project_forward()
        replacement = root / "same-forward-bytes"
        replacement.write_bytes(target.read_bytes())
        os.replace(replacement, target)
        after = project_forward()
        assert before[0] != after[0] and before[1] == after[1] == listing
        forward_controls.append({"name": "same-bytes-new-inode", "passed": True})
    assert forward.reverse_forward_tree(
        repo, forward.DEPENDENCY, forward.ORIGINAL_TREE, head_tree, head_listing
    ) == (forward_proof, listing)
    forward_controls.append({"name": "terminal-physical-source-recapture", "passed": True})
    assert len(forward_controls) == 29
    assert sum(row.get("rejected", False) for row in forward_controls) == 25

    result = {"schema": "codex.hia.exec-server-test-resource-source-controls.v1",
              "passed": True, "tests": len(controls), "errors": [], "failures": [],
              "actual_tree": actual, "controls": controls, "physical_source_admission": physical,
              "current_tree": head_tree, "forward_resume_source_admission": forward_proof,
              "forward_resume_controls": forward_controls, "forward_resume_tests": len(forward_controls),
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
