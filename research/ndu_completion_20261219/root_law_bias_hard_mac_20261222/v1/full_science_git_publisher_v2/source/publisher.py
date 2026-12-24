"""One normal fast-forward push with a negotiated exact-old check; no retry."""
import hashlib
import json
from pathlib import Path
import shlex
from git_runtime import encoded, pin_read, read_regular, require, write_new
from inventory import Inventory, HEX40, actual_numstat, init_repo, raw_added, remote_head


def main(rt, bundle):
    inventory = Inventory(rt)
    admission = inventory.admit_all("SOURCE_ADMISSION")
    reference = rt.config["private_author_reference"]
    data, author_identity = pin_read(reference["path"], reference, rt.io)
    author = json.loads(data)["prior_plan"]["author"]
    require(set(author) == {"name", "email"}, "existing_author_fields")
    for value in author.values():
        require(type(value) is str and 0 < len(value) < 256
                and all(c not in value for c in ("\n", "\r", "\0")), "existing_author_identity")
    rt.env.update(GIT_AUTHOR_NAME=author["name"], GIT_AUTHOR_EMAIL=author["email"],
                  GIT_COMMITTER_NAME=author["name"], GIT_COMMITTER_EMAIL=author["email"])
    version = init_repo(rt)
    before = remote_head(rt)
    require(before == rt.expected, "expected_remote_HEAD_lease")
    rt.git("fetch", "--no-tags", "--no-recurse-submodules", "--no-auto-maintenance",
           "--no-progress", "--depth=1", "--filter=blob:none", "origin", rt.config["ref"],
           timeout=1800)
    require(rt.git("rev-parse", "FETCH_HEAD").decode("ascii").strip() == before,
            "fetched_expected_normal_ref")
    require(not rt.git("ls-tree", "-r", "--name-only", before, "--", rt.config["prefix"]),
            "new_publication_prefix_absent")
    rt.git("read-tree", before, timeout=300)
    paths = b"".join((str(inventory.root / name) + "\n").encode("ascii")
                     for name in inventory.order)
    output = rt.git("hash-object", "-w", "--no-filters", "--stdin-paths",
                    data=paths, timeout=1200)
    actual = output.decode("ascii").splitlines()
    expected_blobs = [inventory.pins[name]["git_blob"] for name in inventory.order]
    require(actual == expected_blobs, "stored_Git_objects_equal_full_input_bytes")
    parent, commits, all_new = before, [], {}
    for index, group in enumerate(inventory.groups):
        expected = {rt.config["prefix"] + name: inventory.pins[name]["git_blob"]
                    for name in group}
        index_data = b"".join(("100644 " + oid + "\t" + name + "\n").encode("ascii")
                              for name, oid in expected.items())
        rt.git("update-index", "--index-info", data=index_data, timeout=180)
        tree = rt.git("write-tree", "--missing-ok", timeout=180).decode("ascii").strip()
        require(HEX40.fullmatch(tree), "new_tree_object")
        message = ("Preserve complete hard-MAC S3 negative results (%02d/16)\n\n"
                   "Publish the frozen public projection without changing its bytes.\n"
                   "All six evaluated candidates remain rejected by the original gates.\n"
                   % (index + 1)).encode("ascii")
        commit = rt.git("commit-tree", tree, "-p", parent, data=message,
                        timeout=180).decode("ascii").strip()
        require(HEX40.fullmatch(commit), "new_commit_object")
        raw_added(rt, parent, commit, expected)
        numstat = actual_numstat(rt, parent, commit, expected)
        record = {"index": index, "parent": parent, "commit": commit, "tree": tree,
                  "file_count": len(group), "bytes": sum(inventory.pins[n]["bytes"] for n in group),
                  **numstat}
        rt.dump("COMMIT_%02d.json" % index, record)
        commits.append(record)
        all_new.update(expected)
        parent = commit
    require(len(commits) == 16 and len(all_new) == 3489, "complete_commit_series")
    raw_added(rt, before, parent, all_new)
    final_source = inventory.admit_all("SOURCE_BEFORE_PUSH")
    _, final_author_identity = pin_read(reference["path"], reference, rt.io)
    require(final_author_identity == author_identity, "private_author_input_unchanged")
    rt.recheck_source()
    require(remote_head(rt) == before, "pre_push_remote_HEAD_lease")
    hook_data, _ = read_regular(bundle / "source" / "push_lease_hook.py", 65536)
    hook_copy = rt.root / "lease_hook.py"
    write_new(hook_copy, hook_data)
    launcher = ("#!/bin/sh\nexec /usr/bin/python3.14 -I -S -B "
                + shlex.quote(str(hook_copy)) + ' "$@"\n').encode("ascii")
    launcher_path = rt.hooks / "pre-push"
    write_new(launcher_path, launcher, 0o700)
    require(sorted(p.name for p in rt.hooks.iterdir()) == ["pre-push"], "only_owned_lease_hook")
    reservation = {"schema": "hepta.S3.push-reservation.v1", "expected_old": before,
                   "new_tip": parent, "ref": rt.config["ref"], "remote": rt.config["remote"],
                   "force": False, "automatic_retry": False, "commits": [c["commit"] for c in commits],
                   "public_files": 3489, "public_bytes": 676920856,
                   "hook_sha256": hashlib.sha256(hook_data).hexdigest(),
                   "launcher_sha256": hashlib.sha256(launcher).hexdigest()}
    rt.dump("PUSH_RESERVATION.json", reservation)
    rt.push_started = True
    rt.git("push", "--porcelain", "--no-progress", "origin", parent + ":" + rt.config["ref"],
           timeout=3000, extra_env={"HEPTA_S3_EXPECTED_OLD": before,
             "HEPTA_S3_EXPECTED_NEW": parent, "HEPTA_S3_EXPECTED_REF": rt.config["ref"],
             "HEPTA_S3_HOOK_RECEIPT": str(rt.root / "PUSH_NEGOTIATED_OLD.json")})
    hook_receipt, _ = read_regular(rt.root / "PUSH_NEGOTIATED_OLD.json", 4096)
    rt.io["metadata_read"] += len(hook_receipt)
    receipt = json.loads(hook_receipt)
    require(receipt["old"] == before and receipt["new"] == parent
            and receipt["ref"] == rt.config["ref"]
            and receipt["exact_server_advertised_old"] is True, "actual_negotiated_lease")
    require(read_regular(hook_copy, 65536)[0] == hook_data and
            read_regular(launcher_path, 4096)[0] == launcher, "hook_bytes_unchanged")
    after = remote_head(rt)
    require(after == parent, "post_push_actual_normal_ref")
    rt.push_confirmed = True
    after_source = inventory.admit_all("SOURCE_AFTER_PUSH")
    rt.recheck_source()
    rt.check(sweep=True)
    return {"remote": rt.config["remote"], "ref": rt.config["ref"],
            "prefix": rt.config["prefix"], "normal_ref_before": before, "published_tip": parent,
            "normal_ref_after": after, "git_version": version, "force": False,
            "public_files": 3489, "public_bytes": 676920856, "commits": commits,
            "source_admission": admission, "source_before_push": final_source,
            "source_after_push": after_source, "negotiated_lease": receipt,
            "independent_remote_readback_required": True}
