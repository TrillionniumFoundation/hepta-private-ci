"""Create-only fixed PEN four-crate successor; original locked registry sources, no subprocess."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import gzip
import io
import json
import os
import stat
import tarfile
import tomllib
import byte_inputs as bio

INFLATED_LIMIT = 128 * 1024 ** 2
MEMBER_LIMIT = 16 * 1024 ** 2
FILE_COUNT_LIMIT = 10000


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def directory(path, root, work):
    bio.require(path == root or root in path.parents, "new_owned_directory")
    if path == root:
        bio.require(path.is_dir() and path.resolve(strict=True) == path, "created_owned_root")
        return
    directory(path.parent, root, work)
    if path.exists():
        bio.require(path.resolve(strict=True) == path and path.is_dir(), "owned_plain_directory")
        return
    path.mkdir(mode=0o700)
    work["directories_created"] += 1
    bio.require(work["directories_created"] <= 4096, "directory_count_cap")
    sync_dir(path.parent)


def materialize(path, data, mode, root, work, deadline):
    bio.check_time(deadline)
    bio.require(mode in ("100644", "100755"), "regular_source_mode")
    directory(path.parent, root, work)
    row = {"path": str(path), "pin": pin(data), "mode": mode, "complete": False}
    work["writes"].append(row)
    bio.require(len(work["writes"]) <= FILE_COUNT_LIMIT + 32, "materialized_file_count")
    bio.write_new(path, data)
    os.chmod(path, 0o755 if mode == "100755" else 0o644, follow_symlinks=False)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(path.parent)
    observed, _, metadata = bio.read_file(path, deadline, len(data))
    bio.require(observed == row["pin"], "materialized_full_readback")
    row.update(complete=True, metadata=metadata)
    return {**observed, "mode": mode}


def unpack(raw, label, prefix, work, deadline, exact=None):
    bio.check_time(deadline)
    bio.require(prefix is not None or exact is not None, "rootless_workspace_requires_exact_tar_pin")
    row = {"name": label, "compressed": pin(raw), "inflated_bytes": 0,
           "members": 0, "files": 0, "payload_bytes": 0, "complete": False}
    work["archives"].append(row)
    allowance = min(MEMBER_LIMIT, INFLATED_LIMIT - work["inflated_bytes"])
    bio.require(0 < allowance and len(raw) <= 8 * 1024 ** 2, "gzip_input_and_remaining")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        data = stream.read(allowance + 1)
        row["inflated_bytes"] = len(data)
        work["inflated_bytes"] += len(data)
        bio.require(len(data) <= allowance, "bounded_gzip_expansion")
        bio.require(stream.read(1) == b"", "gzip_complete_eof")
    row["inflated_sha256"] = sha256(data).hexdigest()
    if exact is not None:
        bio.require(pin(data) == exact, "original_whole_tar_pin")
    bio.require(len(data) % 512 == 0 and data[-1024:] == b"\0" * 1024, "tar_complete_blocks")
    files, seen = {}, set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for member in archive:
            bio.check_time(deadline)
            row["members"] += 1
            work["tar_members"] += 1
            bio.require(work["tar_members"] <= 20000, "tar_member_count")
            name = member.name.rstrip("/") if member.isdir() else member.name
            path = PurePosixPath(name)
            bio.require(name and len(name.encode("utf-8")) <= 1024 and
                str(path) == name and not path.is_absolute() and
                all(x not in ("", ".", "..", ".git") for x in path.parts) and
                "\0" not in name and "\\" not in name and name not in seen,
                "safe_unique_tar_member")
            seen.add(name)
            bio.require((prefix is None or path.parts[0] == prefix) and
                (member.isdir() or member.isfile()) and not member.issparse() and
                not member.linkname and not member.mode & 0o7000, "ordinary_tar_type_prefix")
            if member.isdir():
                bio.require(member.size == 0, "zero_directory_payload")
                continue
            bio.require((prefix is None or len(path.parts) > 1) and 0 <= member.size <= MEMBER_LIMIT and
                member.size <= INFLATED_LIMIT - work["payload_bytes"], "tar_payload_reservation")
            stream = archive.extractfile(member)
            bio.require(stream is not None, "regular_member_stream")
            with stream:
                payload = stream.read(member.size + 1)
            row["payload_bytes"] += len(payload)
            work["payload_bytes"] += len(payload)
            bio.require(len(payload) == member.size, "complete_member_payload")
            row["files"] += 1
            work["regular_members"] += 1
            bio.require(work["regular_members"] <= FILE_COUNT_LIMIT, "regular_member_cap")
            files[name] = (payload, "100755" if member.mode & 0o111 else "100644")
    bio.require(files, "nonempty_exact_archive")
    row["complete"] = True
    return files


def prepare(plan, bundles, archive_inputs, output, deadline, work, *, overlay, anchor_overlay):
    """Full fixed bundle validation precedes create-only workspace and vendor writes."""
    members = {}
    bio.require(set(bundles) == set(plan["source_bundles"]) and len(bundles) == 4,
                "four_fixed_source_bundles")
    for label in sorted(bundles):
        bio.check_time(deadline)
        raw = bundles[label]
        bio.require(pin(raw) == plan["source_bundles"][label] and len(raw) <= 1024 ** 2,
                    "full_bundle_source_pin")
        document = json.loads(raw)
        bio.require(type(document) is dict and set(document) == {"schema", "files"} and
                    document["schema"] == "hepta.pen-trace.source-bundle.v1" and
                    type(document["files"]) is list, "fixed_bundle_schema")
        observed = {"name": label, "pin": pin(raw), "files": 0, "bytes": 0, "complete": False}
        work["source_bundles"].append(observed)
        for row in document["files"]:
            bio.check_time(deadline)
            bio.require(type(row) is dict and set(row) == {"path", "encoding", "content", "mode"} and
                        type(row["path"]) is str and type(row["content"]) is str and
                        row["mode"] == "100644", "fixed_regular_source_member")
            name, path = row["path"], PurePosixPath(row["path"])
            bio.require(str(path) == name and not path.is_absolute() and len(path.parts) > 1 and
                        path.parts[0] == "codex-rs" and name not in members and
                        all(x not in ("", ".", "..", ".git") for x in path.parts) and
                        "\0" not in name and "\\" not in name and len(name.encode()) <= 1024,
                        "safe_unique_fixed_source_path")
            if row["encoding"] == "utf-8":
                payload = row["content"].encode("utf-8")
            else:
                bio.require(row["encoding"] == "base64", "only_binary_fixture_base64")
                payload = base64.b64decode(row["content"], validate=True)
                bio.require(base64.b64encode(payload).decode("ascii") == row["content"],
                            "canonical_fixture_base64")
            bio.require(name in plan["workspace_after"] and len(payload) <= 1024 ** 2 and
                        {**pin(payload), "mode": row["mode"]} == plan["workspace_after"][name],
                        "complete_fixed_source_member_pin")
            members[name] = (payload, row["mode"])
            observed["files"] += 1
            observed["bytes"] += len(payload)
            bio.require(len(members) <= 183, "finite_source_member_count")
        observed["complete"] = True
    observed = {name: {**pin(raw), "mode": mode} for name, (raw, mode) in members.items()}
    bio.require(observed == plan["workspace_after"] and len(observed) == 183 and
                sum(p["bytes"] for p in observed.values()) == 1987197,
                "complete_fixed_183_file_tree_before_writes")
    bio.require(type(overlay) is dict and overlay["schema"]=="hepta.pnps-fpenv.workspace-overlay.v2"
        and overlay["base_source_count"]==183 and overlay["base_source_bytes"]==1987197
        and overlay["live8_source_count"]==186 and overlay["live8_source_bytes"]==2036676
        and len(overlay["files"])==12 and overlay["final_files"]==192
        and overlay["final_bytes"]==2101739,"fixed_twelve_overlay_members")
    overlay_rows=[];seen=set()
    work["overlay"]=dict(rows=overlay_rows,complete=False)
    for row in overlay["files"]:
        bio.check_time(deadline)
        bio.require(set(row)=={"path","source_name","base_parent","live8_parent",
            "encoding","mode","pin","content"},"fixed_overlay_fields")
        name=row["path"];path=PurePosixPath(name)
        bio.require(type(name) is str and str(path)==name and not path.is_absolute()
            and path.parts[0]=="codex-rs" and len(path.parts)>1 and name not in seen
            and all(p not in ("",".","..",".git") for p in path.parts)
            and "\0" not in name and "\\" not in name and len(name.encode())<=1024
            and row["encoding"]=="utf-8" and row["mode"]=="100644"
            and type(row["content"]) is str,"safe_fixed_overlay_source")
        seen.add(name)
        if row["base_parent"] is None:
            bio.require(name not in members,"new_overlay_path_absent_in_fixed_base")
        else:
            bio.require(name in members and
                {**pin(members[name][0]),"mode":members[name][1]}==row["base_parent"],
                "full_original_overlay_parent")
        payload=row["content"].encode("utf-8")
        bio.require(len(payload)<=262144 and pin(payload)==row["pin"],"full_overlay_candidate_pin")
        members[name]=(payload,"100644")
        overlay_rows.append(dict(path=name,base_parent=row["base_parent"],
            candidate=row["pin"],complete=True))
    observed={name:{**pin(raw),"mode":mode} for name,(raw,mode) in members.items()}
    bio.require(observed==overlay["workspace_after"] and len(observed)==192
        and sum(r["bytes"] for r in observed.values())==2101739,
        "complete_final_192_source_tree_before_writes")
    work["overlay"]["complete"]=True
    bio.require(type(anchor_overlay) is dict
        and set(anchor_overlay)=={"schema","parent_files","parent_bytes","files","final_files","final_bytes","workspace_after"}
        and anchor_overlay["schema"]=="hepta.pen-anchor48.workspace-overlay.v1"
        and anchor_overlay["parent_files"]==192 and anchor_overlay["parent_bytes"]==2101739
        and len(anchor_overlay["files"])==6 and anchor_overlay["final_files"]==196
        and anchor_overlay["final_bytes"]==2136696,"fixed_six_anchor_overlay_members")
    anchor_rows=[];seen=set()
    work["anchor_overlay"]=dict(rows=anchor_rows,complete=False)
    for row in anchor_overlay["files"]:
        bio.check_time(deadline)
        bio.require(type(row) is dict and set(row)=={"path","parent","mode","pin","content"}
            and row["mode"]=="100644" and type(row["content"]) is str,"fixed_anchor_overlay_fields")
        name=row["path"];path=PurePosixPath(name)
        bio.require(type(name) is str and str(path)==name and not path.is_absolute()
            and path.parts[:4]==("codex-rs","hepta-neuron","src","bin")
            and name not in seen and all(p not in ("",".","..",".git") for p in path.parts)
            and "\0" not in name and "\\" not in name and len(name.encode())<=1024,
            "safe_anchor_source_path")
        seen.add(name)
        if row["parent"] is None:
            bio.require(name not in members,"new_anchor_file_absent")
        else:
            bio.require(name in members and
                {**pin(members[name][0]),"mode":members[name][1]}==row["parent"],
                "exact_qualified_FENV_source_parent")
        raw=row["content"].encode("utf-8")
        bio.require(len(raw)<=65536 and pin(raw)==row["pin"],"whole_fixed_anchor_source")
        members[name]=(raw,"100644")
        anchor_rows.append(dict(path=name,parent=row["parent"],candidate=row["pin"],complete=True))
    observed={name:{**pin(raw),"mode":mode} for name,(raw,mode) in members.items()}
    bio.require(observed==anchor_overlay["workspace_after"] and len(observed)==196
        and sum(r["bytes"] for r in observed.values())==2136696,"complete_196_anchor_tree")
    work["anchor_overlay"]["complete"]=True
    lock = tomllib.loads(members["codex-rs/Cargo.lock"][0].decode("utf-8"))
    registry = sorted((p["name"], p["version"], p["source"], p["checksum"])
                      for p in lock["package"] if "source" in p)
    expected_registry = sorted((r["name"], r["version"],
        "registry+https://github.com/rust-lang/crates.io-index", r["pin"]["sha256"])
        for r in plan["archives"])
    bio.require(registry == expected_registry and len(registry) == 24,
                "all_original_locked_registry_dependencies")
    workspace, vendor, cargo_home = output / "workspace", output / "vendor", output / "cargo_home"
    for path in (workspace, vendor, cargo_home, output / "target", output / "tmp"):
        path.mkdir(mode=0o700)
        work["directories_created"] += 1
        sync_dir(path.parent)
    for name in sorted(members):
        raw, mode = members[name]
        materialize(workspace / name, raw, mode, output, work, deadline)
    work["workspace_after"] = bio.tree_identities(workspace, observed, deadline)
    bio.require(work["workspace_after"] == observed, "prepared_source_tree_complete")
    vendor_expected = {}
    for spec in plan["archives"]:
        bio.check_time(deadline)
        raw = archive_inputs[spec["path"]]
        bio.require(pin(raw) == spec["pin"], "exact_original_locked_archive")
        prefix = spec["name"] + "-" + spec["version"]
        contents = unpack(raw, prefix, prefix, work, deadline)
        manifest = tomllib.loads(contents[prefix + "/Cargo.toml"][0].decode("utf-8"))
        bio.require(manifest["package"]["name"] == spec["name"] and
                    manifest["package"]["version"] == spec["version"],
                    "unpacked_locked_package_name_version")
        sums = {}
        for name, (payload, mode) in contents.items():
            relative = PurePosixPath(name).relative_to(prefix).as_posix()
            bio.require(relative != ".cargo-checksum.json", "no_archive_checksum_file_override")
            vendor_expected[name] = materialize(vendor / name, payload, mode, output, work, deadline)
            sums[relative] = sha256(payload).hexdigest()
        checksum = (json.dumps({"package": spec["pin"]["sha256"], "files": sums},
                              sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        name = prefix + "/.cargo-checksum.json"
        bio.require(len(checksum) <= 1024 ** 2, "directory_source_checksum_bound")
        vendor_expected[name] = materialize(vendor / name, checksum, "100644", output, work, deadline)
        work["vendor_packages"].append({"name": spec["name"], "version": spec["version"],
            "archive": spec["pin"], "source_files": len(sums), "checksum_file": pin(checksum)})
    work["vendor_before"] = bio.tree_identities(vendor, vendor_expected, deadline)
    config = ('[net]\noffline = true\n[source.crates-io]\nreplace-with = "pen-locked-local"\n'
        '[source.pen-locked-local]\ndirectory = ' + json.dumps(str(vendor)) + '\n').encode()
    work["cargo_config"] = materialize(cargo_home / "config.toml", config,
                                      "100644", output, work, deadline)
    work["prepared"] = True
    return workspace, vendor_expected, config


def new_work():
    return {"prepared": False, "directories_created": 0, "inflated_bytes": 0,
        "payload_bytes": 0, "tar_members": 0, "regular_members": 0, "archives": [],
        "writes": [], "vendor_packages": [], "source_bundles": [], "workspace_before": None,
        "workspace_after": None, "vendor_before": None, "cargo_config": None}
