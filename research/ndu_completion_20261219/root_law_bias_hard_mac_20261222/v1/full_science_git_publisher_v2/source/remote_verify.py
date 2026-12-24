"""Fresh normal-remote cache; never install objects from the local public archive."""
import hashlib
import json
import os
from pathlib import Path
from git_runtime import encoded, read_regular, require, stamp, write_new
from inventory import Inventory, HEX40, HEX64, blob_id, init_repo, raw_added, remote_head


def publisher_result(rt, expected_sha256):
    require(HEX64.fullmatch(expected_sha256), "exact_publisher_result_pin")
    path = Path(rt.config["owned_roots"]["publish"]) / "RESULT.json"
    data, identity = read_regular(path, 2 << 20)
    rt.io["metadata_read"] += len(data)
    require(hashlib.sha256(data).hexdigest() == expected_sha256, "publisher_result_SHA")
    result = json.loads(data)
    require(result["schema"] == "hepta.S3.git-stage.result.v1"
            and result["mode"] == "publish" and result["complete"] is True
            and result["failure"] is None and result["push_confirmed"] is True
            and result["remote_effect_unknown"] is False
            and result["source_freeze_sha256"] == rt.source_freeze, "actual_publisher_complete")
    details = result["details"]
    require(details["published_tip"] == details["normal_ref_after"] == rt.expected
            and details["remote"] == rt.config["remote"]
            and details["ref"] == rt.config["ref"]
            and details["prefix"] == rt.config["prefix"]
            and details["public_files"] == 3489 and details["public_bytes"] == 676920856,
            "publisher_exact_identity")
    base = details["normal_ref_before"]
    require(HEX40.fullmatch(base) and base == result["expected_head"], "publisher_base")
    commits = details["commits"]
    require(len(commits) == 16 and commits[-1]["commit"] == rt.expected, "publisher_commit_count")
    previous = base
    for index, row in enumerate(commits):
        require(row["index"] == index and row["parent"] == previous
                and HEX40.fullmatch(row["commit"]) and row["actual_changed_lines"] < 500,
                "published_commit_chain")
        previous = row["commit"]
    return result, {"path": str(path), "bytes": len(data), "sha256": expected_sha256,
                    "identity": identity}


def remote_tree(rt, inventory):
    raw = rt.git("ls-tree", "-r", "-z", rt.expected, "--", rt.config["prefix"])
    require(raw.endswith(b"\0"), "nonempty_normal_remote_tree")
    rows = {}
    for line in raw[:-1].split(b"\0"):
        before, name = line.split(b"\t", 1)
        mode, kind, oid = before.decode("ascii").split()
        path = name.decode("ascii")
        require(mode == "100644" and kind == "blob" and HEX40.fullmatch(oid)
                and path not in rows and path.startswith(rt.config["prefix"]), "remote_tree_row")
        rows[path] = oid
    expected = {rt.config["prefix"] + name: pin["git_blob"]
                for name, pin in inventory.pins.items()}
    require(rows == expected and len(rows) == 3489, "exact_remote_tree_and_blob_ids")
    return rows


def disable_lazy_fetch(rt):
    for key in ("remote.origin.promisor", "remote.origin.partialclonefilter",
                "extensions.partialclone"):
        rt.git("config", "--local", "--unset-all", key, allowed=(0, 5))
    environment = {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_SYSTEM": "/dev/null",
                   "GIT_CONFIG_GLOBAL": "/dev/null"}
    remaining = rt.git("config", "--get-regexp",
                       r"^(extensions\.partialclone|remote\..*\.(promisor|partialclonefilter))$",
                       extra_env=environment, allowed=(0, 1))
    require(not remaining, "no_promisor_during_content_read")
    for name in ("alternates", "http-alternates"):
        require(not (rt.repo / "objects" / "info" / name).exists(), "no_remote_cache_alternates")
    return environment


def inspect_spool(rt, inventory, path, record):
    archive, whole_spool = hashlib.sha256(), hashlib.sha256()
    archive_bytes = spool_bytes = 0
    rows = []
    with path.open("rb") as stream:
        initial = stamp(os.fstat(stream.fileno()))
        for index, name in enumerate(inventory.order):
            if index % 64 == 0:
                rt.check()
            pin = inventory.pins[name]
            header = stream.readline(128)
            rt.io["remote_spool_read"] += len(header)
            require(header.endswith(b"\n"), "bounded_cat_header")
            fields = header[:-1].decode("ascii").split(" ")
            require(fields == [pin["git_blob"], "blob", str(pin["bytes"])], "remote_blob_header")
            data = stream.read(pin["bytes"])
            ending = stream.read(1)
            rt.io["remote_spool_read"] += len(data) + len(ending)
            require(len(data) == pin["bytes"] and ending == b"\n", "complete_remote_blob")
            original = inventory.read(name)
            require(data == original and hashlib.sha256(data).hexdigest() == pin["sha256"]
                    and blob_id(data) == pin["git_blob"], "full_remote_bytes_SHA_and_blob:" + name)
            whole_spool.update(header)
            whole_spool.update(data)
            whole_spool.update(ending)
            spool_bytes += len(header) + len(data) + 1
            if name.startswith("parts/"):
                archive.update(data)
                archive_bytes += len(data)
            rows.append({"path": name, **pin, "complete_byte_equal": True,
                         "source_identity": inventory.identities[str(inventory.root / name)]})
        require(not stream.read(1) and
                stamp(os.fstat(stream.fileno())) == initial, "complete_stable_spool_EOF")
    require(spool_bytes == record["stdout_bytes"], "exact_cat_stdout_consumed")
    require(archive_bytes == 669748600 and archive.hexdigest() == rt.config["archive_sha256"],
            "complete_remote_3407_part_reassembly")
    require(len(rows) == 3489, "complete_remote_file_readback")
    write_new(rt.root / "READBACK_FILES.jsonl", b"".join(encoded(row) for row in rows))
    return {"files": len(rows), "public_bytes": 676920856, "archive_parts": 3407,
            "archive_bytes": archive_bytes, "archive_sha256": archive.hexdigest(),
            "cat_stdout_bytes": spool_bytes, "cat_stdout_sha256": whole_spool.hexdigest(),
            "full_content_byte_equal": True, "all_SHA256_and_Git_blob_equal": True,
            "no_archive_extraction_or_scientific_recalculation": True}

def main(rt, bundle, expected_publisher_sha):
    published, publication_pin = publisher_result(rt, expected_publisher_sha)
    inventory = Inventory(rt)
    admission = inventory.admit_all("SOURCE_ADMISSION")
    version = init_repo(rt)
    before = remote_head(rt)
    require(before == rt.expected, "normal_remote_published_HEAD")
    rt.git("fetch", "--no-tags", "--no-recurse-submodules", "--no-auto-maintenance",
           "--no-progress", "--depth=17", "--filter=blob:none", "origin", rt.config["ref"],
           timeout=1800)
    fetched = rt.git("rev-parse", "FETCH_HEAD").decode("ascii").strip()
    require(fetched == rt.expected, "fetched_normal_branch_exact_tip")
    rows = remote_tree(rt, inventory)
    base = published["details"]["normal_ref_before"]
    chain = rt.git("rev-list", "--reverse", "--ancestry-path",
                   base + ".." + rt.expected).decode("ascii").splitlines()
    require(chain == [c["commit"] for c in published["details"]["commits"]],
            "remote_actual_commit_chain")
    raw_added(rt, base, rt.expected, rows)
    unique_oids = sorted(set(rows.values()))
    blob_request = b"".join((oid + "\n").encode("ascii") for oid in unique_oids)
    rt.git("-c", "fetch.negotiationAlgorithm=noop", "fetch", "--no-tags",
           "--no-write-fetch-head", "--no-recurse-submodules", "--no-auto-maintenance",
           "--no-progress", "--filter=blob:none", "--stdin", "origin",
           data=blob_request, timeout=3000)
    isolated_read_env = disable_lazy_fetch(rt)
    read_request = b"".join((inventory.pins[name]["git_blob"] + "\n").encode("ascii")
                           for name in inventory.order)
    stdout_cap = 676920856 + 3489 * 128
    spool, command = rt.git("cat-file", "--batch", data=read_request, timeout=1200,
                            stdout_cap=stdout_cap, binary=True, extra_env=isolated_read_env)
    complete_readback = inspect_spool(rt, inventory, spool, command)
    after_source = inventory.admit_all("SOURCE_AFTER_REMOTE_READ")
    latest, _ = read_regular(publication_pin["path"], publication_pin["bytes"])
    rt.io["metadata_read"] += len(latest)
    require(hashlib.sha256(latest).hexdigest() == publication_pin["sha256"],
            "publisher_result_unchanged")
    after = remote_head(rt)
    require(after == before == fetched == rt.expected, "normal_ref_unchanged_across_full_readback")
    rt.recheck_source()
    rt.check(sweep=True)
    return {"remote": rt.config["remote"], "ref": rt.config["ref"],
            "prefix": rt.config["prefix"], "expected_published_tip": rt.expected,
            "normal_ref_before": before, "normal_ref_after": after, "fetched_tip": fetched,
            "git_version": version, "publisher_result": publication_pin,
            "fresh_cache_created_here": True, "local_object_installations": 0,
            "remote_blob_requests": len(unique_oids), "lazy_fetch_disabled_for_cat_file": True,
            "source_admission": admission, "source_after_remote_read": after_source,
            "readback": complete_readback, "all_original_scientific_rejections_preserved": True}
