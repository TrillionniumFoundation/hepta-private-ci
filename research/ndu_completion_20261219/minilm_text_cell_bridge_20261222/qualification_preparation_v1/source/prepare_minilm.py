"""Create the frozen MiniLM qualification tree/cache from the accepted Agentd copy.
No Cargo, model, downloaded input, default profile refresh or AUTH is executed/written.
"""
from pathlib import Path, PurePosixPath
from hashlib import sha1, sha256
import json
import os
import stat
import byte_inputs as bio

BASE_COMMIT = "eed3f9e1e63c775135294da4c539c4361befa3c0"
SOURCE_COMMIT = "70d18433fd973274b3a679f0824e3dc73fff5df7"
OLD_TREE = Path("/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1/run_v1/workspace")
OLD_CACHE = Path("/home/qian-qi/.cache/ndu-agentd-neuron-install-qualification-282018167c22-v1/run_v1/cargo_home")
ROOT = Path("/home/qian-qi/.cache/ndu-mm384-282018-v2")
SOURCE_COUNT, SOURCE_BYTES = 10505, 110829486
BASE_COUNT, BASE_BYTES = 10492, 110705193
CACHE_COUNT, CACHE_BYTES = 2268, 343508292


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def relative(name, cache=False):
    bio.require(type(name) is str and name and "\0" not in name and "\\" not in name and
                len(name.encode()) <= 1024, "bounded_relative_name")
    p = PurePosixPath(name)
    bio.require(not p.is_absolute() and str(p) == name and
                all(v not in ("", ".", "..") for v in p.parts) and
                (cache or ".git" not in p.parts), "relative_path_components")
    return p


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    primary = None
    try:
        os.fsync(fd)
    except BaseException as exc:
        primary = exc
        raise
    finally:
        try:
            os.close(fd)
        except BaseException as exc:
            bio.CLEANUP.append({"type": type(exc).__name__, "message": str(exc)})
            if primary is None:
                raise


def directory(path, output, work):
    bio.require(path == output or output in path.parents, "new_owned_directory")
    if path == output:
        bio.require(path.resolve(strict=True) == path and path.is_dir(), "new_output_is_plain")
        return
    directory(path.parent, output, work)
    if os.path.lexists(path):
        bio.require(path.resolve(strict=True) == path and stat.S_ISDIR(path.lstat().st_mode),
                    "owned_plain_directory")
        return
    path.mkdir(mode=0o700)
    work["directories_created"] += 1
    bio.require(work["directories_created"] <= 20000, "bounded_created_directories")
    sync_dir(path.parent)


def metadata_digest(root, expected, deadline):
    rows = {}
    for name in sorted(expected):
        bio.check_time(deadline)
        path = root / name
        st = path.lstat()
        want_link = expected[name]["mode"] == "120000"
        bio.require(stat.S_ISLNK(st.st_mode) if want_link else
                    stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "source_metadata_kind")
        rows[name] = list(bio.stamp(st))
    raw = json.dumps(rows, sort_keys=True, separators=(",", ":")).encode()
    bio.require(len(raw) <= 4 * 1024 ** 2, "source_metadata_serialization_bound")
    return {"files": len(rows), "sha256": sha256(raw).hexdigest()}


def admit(plan, chunks, bundle_raw, desired_tree, cache_manifest, lengths_raw, pairs_raw, work, deadline):
    old_tree = {}
    bio.require(len(chunks) == 4 and set(chunks) == set(plan["source_maps"]),
                "four_complete_source_map_parts")
    for index, name in enumerate(sorted(chunks), 1):
        bio.check_time(deadline)
        raw = chunks[name]
        bio.require(pin(raw) == plan["source_maps"][name], "fixed_full_source_map_part")
        part = json.loads(raw)
        bio.require(set(part) == {"schema", "index", "parts", "source_commit", "files"} and
                    part["schema"] == "hepta.agentd-neuron.qualification-source-map-part.v1" and
                    part["index"] == index and part["parts"] == 4 and
                    part["source_commit"] == BASE_COMMIT and len(part["files"]) == 2623,
                    "fixed_map_part_identity")
        for row in part["files"]:
            bio.check_time(deadline)
            bio.require(set(row) == {"path", "mode", "bytes", "sha256", "blob_sha"} and
                        row["mode"] in ("100644", "100755", "120000"), "source_member_shape")
            relative(row["path"])
            bio.require(row["path"] not in old_tree and type(row["bytes"]) is int and
                        0 <= row["bytes"] <= 2 * 1024 ** 2 and
                        len(row["sha256"]) == 64 and len(row["blob_sha"]) == 40 and
                        set(row["sha256"] + row["blob_sha"]) <= set("0123456789abcdef"),
                        "unique_bounded_source_pin")
            old_tree[row["path"]] = {k: row[k] for k in ("mode", "bytes", "sha256", "blob_sha")}
    bio.require(len(old_tree) == BASE_COUNT and
                sum(p["bytes"] for p in old_tree.values()) == BASE_BYTES,
                "complete_published_Agentd_base")
    bio.require(desired_tree["schema"] == "hepta.minilm.real-worker-tree.v1" and
                desired_tree["base_commit"] == SOURCE_COMMIT and
                desired_tree["root"] == str(ROOT / "checkout_v1") and
                desired_tree["count"] == SOURCE_COUNT and desired_tree["bytes"] == SOURCE_BYTES,
                "unchanged_frozen_MiniLM_tree")
    wanted_tree = desired_tree["files"]
    bio.require(len(wanted_tree) == SOURCE_COUNT and
                sum(p["bytes"] for p in wanted_tree.values()) == SOURCE_BYTES and
                not (set(old_tree) - set(wanted_tree)), "no_base_member_omitted")
    files = {}
    for name, wanted in wanted_tree.items():
        relative(name)
        bio.require(wanted["mode"] in ("100644", "100755", "120000") and
                    type(wanted["bytes"]) is int and 0 <= wanted["bytes"] <= 2 << 20,
                    "bounded_fixed_target_member")
        if name in old_tree and all(wanted[k] == old_tree[name][k] for k in ("mode", "bytes", "blob_sha")):
            files[name] = dict(old_tree[name])
        else:
            files[name] = dict(wanted)
    bio.require(pin(bundle_raw) == plan["source_bundle"], "fixed_full_published_source_bundle")
    bundle = json.loads(bundle_raw)
    bio.require(set(bundle) == {"schema", "source_commit", "files"} and
                bundle["schema"] == "hepta.minilm.qualification-source-delta.v1" and
                bundle["source_commit"] == SOURCE_COMMIT and len(bundle["files"]) == 17,
                "seventeen_exact_frozen_files")
    members = {}
    for row in bundle["files"]:
        bio.check_time(deadline)
        bio.require(set(row) == {"path", "mode", "bytes", "sha256", "blob_sha", "encoding", "content"} and
                    row["encoding"] == "utf-8" and type(row["content"]) is str and
                    row["path"] in files and row["path"] not in members and row["mode"] == "100644",
                    "one_utf8_published_member")
        raw = row["content"].encode("utf-8")
        wanted = files[row["path"]]
        bio.require(row["bytes"] == wanted["bytes"] and row["mode"] == wanted["mode"],
                    "frozen_overlay_member_shape")
        wanted["sha256"] = row["sha256"]
        bio.require(pin(raw) == {k: wanted[k] for k in ("bytes", "sha256")} and
                    bio.blob_id(raw) == wanted["blob_sha"] == row["blob_sha"] and
                    {k: row[k] for k in ("mode", "bytes", "sha256")} ==
                    {k: wanted[k] for k in ("mode", "bytes", "sha256")},
                    "published_full_source_bytes_and_Git_blob")
        members[row["path"]] = raw
    bio.require(sorted(members) == plan["bundle_paths"] and
                sum(len(raw) for raw in members.values()) == 178333, "exact_bundle_projection")
    for name, wanted in files.items():
        if name not in members:
            bio.require(name in old_tree and {k: wanted[k] for k in ("mode", "bytes", "sha256")} ==
                        {k: old_tree[name][k] for k in ("mode", "bytes", "sha256")},
                        "unmodified_actual_source_has_same_complete_pin")
    bio.require(cache_manifest["schema"] == "hepta.minilm.fixed-cargo-cache.v1" and
                cache_manifest["root"] == str(ROOT / "cargo_home") and
                cache_manifest["count"] == CACHE_COUNT and cache_manifest["total_bytes"] == CACHE_BYTES and
                len(cache_manifest["files"]) == CACHE_COUNT,
                "original_2268_cache_manifest")
    bio.require(pin(lengths_raw) == plan["inputs"]["CACHE_LENGTHS.actual.json"],
                "complete_saved_cache_length_projection")
    lengths = json.loads(lengths_raw)
    bio.require(lengths["schema"] == "hepta.minilm.original-cache-complete-lengths.v1" and
                lengths["publication"] == "4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8" and
                lengths["preparation"] == plan["cache_length_origin"] and
                lengths["preparation_complete"] is True and lengths["whole_build_passed"] is False,
                "prepared_bytes_do_not_change_failed_build")
    cache_files = lengths["files"]
    bio.require(set(cache_files) == set(cache_manifest["files"]) and
                sum(p["bytes"] for p in cache_files.values()) == CACHE_BYTES,
                "all_2268_actual_lengths_and_original_total")
    for name, original in cache_manifest["files"].items():
        bio.require(cache_files[name]["sha256"] == original["sha256"] and
                    (original["bytes"] is None or cache_files[name]["bytes"] == original["bytes"]),
                    "original_cache_SHA_and_every_known_length_unchanged")
    for name, spec in cache_files.items():
        relative(name, cache=True)
        bio.require(set(spec) == {"bytes", "sha256"} and type(spec["bytes"]) is int and
                    0 <= spec["bytes"] <= 64 * 1024 ** 2 and len(spec["sha256"]) == 64 and
                    set(spec["sha256"]) <= set("0123456789abcdef"), "fixed_cache_member_pin")
    pair_rows = json.loads(pairs_raw)["pairs"]
    bio.require(len(pair_rows) == 10 and len({p["primary"] for p in pair_rows}) == 10 and
                len({p["alias"] for p in pair_rows}) == 10 and
                all(p["primary"] in cache_files and p["alias"] not in cache_files and
                    cache_files[p["primary"]] == p["pin"] for p in pair_rows),
                "only_original_ten_pack_alias_pairs")
    pairs = {p["primary"]: p["alias"] for p in pair_rows}
    work["source_admission_complete"] = True
    bio.require(len(set(files) - set(old_tree)) == 13 and
                len(set(members) & set(old_tree)) == 4 and len(files) - len(members) == 10488,
                "exact_four_replacements_thirteen_additions")
    return files, members, old_tree, cache_files, pairs


class BlobSink:
    def __init__(self, stream, size):
        self.stream = stream
        self.digest = sha1(b"blob " + str(size).encode() + b"\0")
    def write(self, data):
        count = self.stream.write(data)
        if count is not None and count > 0:
            self.digest.update(data[:count])
        return count


def copy_regular(old, dest, expected, mode, work, output, deadline, single=True, git=None):
    directory(dest.parent, output, work)
    row = {"relative": dest.relative_to(output).as_posix(), "pin": expected, "complete": False}
    work["writes"].append(row)
    bio.require(len(work["writes"]) <= 12796, "fixed_copy_write_count")
    stream, primary = os.fdopen(os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), "wb"), None
    sink = BlobSink(stream, expected["bytes"]) if git is not None else stream
    try:
        actual, _, _ = bio.read_file(old, deadline, expected["bytes"], dest=sink, single=single)
        bio.require(actual == expected, "copied_complete_fixed_input:" + str(old))
        if git is not None:
            bio.require(sink.digest.hexdigest() == git, "copied_actual_bytes_match_published_Git_blob")
        os.fchmod(stream.fileno(), 0o755 if mode == "100755" else 0o644)
        stream.flush()
        os.fsync(stream.fileno())
    except BaseException as exc:
        primary = exc
        raise
    finally:
        bio.close_one(stream, primary)
    sync_dir(dest.parent)
    row["complete"] = True


def private_cache_snapshot(root, files, pairs, before, state, deadline):
    bio.require(state == {"complete": False, "files": {}, "bytes": 0}, "fresh_private_cache_state")
    for name, expected in files.items():
        bio.check_time(deadline)
        path = root / name
        st = path.lstat()
        if name in pairs and st.st_nlink == 2:
            alias = root / pairs[name]
            bio.require(alias.resolve(strict=True) == alias and
                        bio.stamp(alias.lstat()) == bio.stamp(st), "private_two_exact_pack_names")
            bio.require(bio.read_file(alias, deadline, expected["bytes"], single=False)[0] == expected,
                        "private_exact_pack_alias_full_pin")
        else:
            bio.require(st.st_nlink == 1, "private_single_fixed_cache_file")
        actual, _, metadata = bio.read_file(path, deadline, expected["bytes"], single=(st.st_nlink == 1))
        bio.require(actual == expected, "private_complete_cache_pin:" + name)
        if before is not None and name not in pairs:
            bio.require(metadata == before["files"][name]["metadata"], "private_cache_same_metadata")
        state["files"][name] = {"pin": actual, "metadata": metadata}
        state["bytes"] += actual["bytes"]
        bio.require(state["bytes"] <= CACHE_BYTES, "fixed_cache_total")
    for name in ("config", "config.toml", "credentials", "credentials.toml"):
        bio.require(not os.path.lexists(root / name), "no_ambient_private_cache_configuration")
    bio.require(state["bytes"] == CACHE_BYTES and len(state["files"]) == CACHE_COUNT,
                "complete_private_original_cache_inputs")
    state["complete"] = True
    return state


def prepare(files, members, cache_files, pairs, old_tree, cache_before, output, work, deadline):
    bio.require(work["source_admission_complete"] is True and cache_before["complete"] is True,
                "all_fixed_inputs_admitted_before_copy")
    bio.require(output == ROOT and work["old_tree_before"] is not None and
                metadata_digest(OLD_TREE, old_tree, deadline) == work["old_tree_before"],
                "preflight_all_base_bytes_before_payload_writes")
    for child in ("checkout_v1", "cargo_home"):
        (output / child).mkdir(mode=0o700)
        work["directories_created"] += 1
        sync_dir(output)
    workspace, cache = output / "checkout_v1", output / "cargo_home"
    for name, spec in files.items():
        bio.check_time(deadline)
        work["active"] = "checkout_v1/" + name
        dest = workspace / name
        wanted = {k: spec[k] for k in ("bytes", "sha256")}
        if name in members:
            directory(dest.parent, output, work)
            row = {"relative": work["active"], "pin": wanted, "complete": False}
            work["writes"].append(row)
            bio.require(len(work["writes"]) <= 12796, "fixed_copy_write_count")
            bio.write_new(dest, members[name])
            os.chmod(dest, 0o644, follow_symlinks=False)
            row["complete"] = True
        elif spec["mode"] == "120000":
            bio.require(name == "codex-rs/vendor/bubblewrap/LICENSE", "only_source_license_symlink")
            path = OLD_TREE / name
            before = path.lstat()
            bio.require(stat.S_ISLNK(before.st_mode), "original_source_link_kind")
            raw = os.readlink(path).encode()
            bio.require(raw == b"COPYING" and pin(raw) == wanted and
                        bio.blob_id(raw) == spec["blob_sha"] and
                        bio.stamp(path.lstat()) == bio.stamp(before), "original_exact_source_link")
            directory(dest.parent, output, work)
            work["writes"].append({"relative": work["active"], "pin": wanted, "complete": False})
            os.symlink("COPYING", dest)
            sync_dir(dest.parent)
            work["writes"][-1]["complete"] = True
        else:
            copy_regular(OLD_TREE / name, dest, wanted, spec["mode"], work, output, deadline,
                         git=spec["blob_sha"])
        work["source_files_copied"] += 1
        work["source_bytes_copied"] += spec["bytes"]
    expected = {name: {k: row[k] for k in ("mode", "bytes", "sha256")} for name, row in files.items()}
    bio.tree_identities(workspace, expected, deadline)
    work["workspace_complete"] = True
    for name, expected_pin in cache_files.items():
        bio.check_time(deadline)
        work["active"] = "cargo_home/" + name
        path = OLD_CACHE / name
        before = path.lstat()
        bio.require(list(bio.stamp(before)) == cache_before["files"][name]["metadata"],
                    "original_cache_metadata_between_snapshot_and_copy")
        if before.st_nlink != 1:
            bio.require(name in pairs and before.st_nlink == 2 and
                        (OLD_CACHE / pairs[name]).resolve(strict=True) == OLD_CACHE / pairs[name] and
                        bio.stamp((OLD_CACHE / pairs[name]).lstat()) == bio.stamp(before),
                        "only_exact_old_pack_alias_during_copy")
        copy_regular(path, cache / name, expected_pin, "100644", work, output, deadline,
                     single=(before.st_nlink == 1))
        bio.require(bio.stamp(path.lstat()) == bio.stamp(before), "old_cache_copy_metadata_unchanged")
        work["cache_files_copied"] += 1
        work["cache_bytes_copied"] += expected_pin["bytes"]
    bio.require((work["source_files_copied"], work["source_bytes_copied"],
                 work["cache_files_copied"], work["cache_bytes_copied"]) ==
                (SOURCE_COUNT, SOURCE_BYTES, CACHE_COUNT, CACHE_BYTES), "complete_source_and_cache_copy")
    work["private_cache_before"] = {"complete": False, "files": {}, "bytes": 0}
    private_cache_snapshot(cache, cache_files, pairs, None, work["private_cache_before"], deadline)
    work.update(prepared=True, active=None)
    return workspace, expected


def new_work():
    return {"prepared": False, "source_admission_complete": False, "active": None,
            "directories_created": 0, "writes": [], "old_tree_before": None, "old_tree_after": None,
            "workspace_complete": False, "workspace_after_complete": False,
            "source_files_copied": 0, "source_bytes_copied": 0,
            "cache_files_copied": 0, "cache_bytes_copied": 0,
            "private_cache_before": None, "private_cache_after": None}
