"""Byte-only complete-evidence packaging into eight bounded private ZIP parts."""
import io
from pathlib import Path
import stat
import zipfile

PART_NAMES = tuple("GuardRelax22_PART_%02d.private.zip" % i for i in range(8))
SUMMARY_NAME = "GUARD_RELAX22_SUMMARY.private.json"
CHUNK = 262144
PART_BOUND = 3932160

def packed_info(name):
    info = zipfile.ZipInfo(name, date_time=(1980,1,1,0,0,0))
    info.create_system = 3
    info.external_attr = (stat.S_IFREG|0o600) << 16
    info.compress_type = zipfile.ZIP_STORED
    return info

def package(C, run_root, package_root, cfg, artifact_root, owner_summary):
    """Only bytes/hashes/CRC. Never imports or evaluates task arithmetic."""
    run_root, package_root, artifact_root = map(Path, (run_root, package_root, artifact_root))
    inventory = C.tree_inventory(run_root)
    sources = [("run/"+name, run_root/name) for name in sorted(inventory["members"])]
    metadata_root=package_root/"metadata_once"
    metadata_inventory=C.tree_inventory(metadata_root,byte_limit=4<<20,file_limit=16)
    sources += [("metadata/"+name,metadata_root/name) for name in sorted(metadata_inventory["members"])]
    sources += [("private_inputs/"+name, Path(cfg["private_input_root"])/name) for name in C.INPUT_NAMES]
    sources += [("control/EXECUTION_CONFIG.json", package_root/"EXECUTION_CONFIG.json"),
                ("control/SOURCE_FREEZE.json", package_root/"SOURCE_FREEZE.json"),
                ("control/ENTRY_SOURCE.py", Path(cfg["entry_path"]))]
    for name in ("ROOT_EXTERNAL_REQUEST.json",):
        sources.append(("control/"+name, package_root/name))
    C.need(len(sources) <= C.RESOURCE["run_files"] + 12, "BUNDLE_MEMBER_COUNT")
    original, fragments, total, sequence = {}, [], 0, 0
    for name, path in sources:
        C.relative(name)
        raw = C.read(path)
        total += len(raw)
        C.need(total <= C.RESOURCE["bundle_source_bytes"], "BUNDLE_SOURCE_BYTES")
        expected = inventory["members"].get(name[len("run/"):]) if name.startswith("run/") else None
        if name.startswith("metadata/"):
            expected=metadata_inventory["members"][name[len("metadata/"):]]
        if expected is not None:
            C.need(C.digest(raw) == expected, "RUN_AND_METADATA_BYTES_STABLE_FOR_PACKAGING")
        original[name] = {**C.digest(raw), "chunks": []}
        for offset in range(0, len(raw), CHUNK):
            sequence += 1
            fragments.append((name, "chunks/%06d.bin" % sequence, offset, raw[offset:offset+CHUNK]))
    C.need(len(fragments) <= 2048, "BOUNDED_FRAGMENT_COUNT")
    cursor, parts = 0, []
    for part_name in PART_NAMES:
        buffer, members, estimated = io.BytesIO(), [], 22
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
            while cursor < len(fragments):
                name, chunk_name, offset, piece = fragments[cursor]
                overhead = 76 + 2*len(chunk_name.encode("utf8"))
                if estimated + overhead + len(piece) > PART_BOUND:
                    break
                archive.writestr(packed_info(chunk_name), piece)
                detail = {"part": part_name, "member": chunk_name, "offset": offset, **C.digest(piece)}
                original[name]["chunks"].append(detail)
                members.append(detail)
                estimated += overhead + len(piece)
                cursor += 1
        raw_zip = buffer.getvalue()
        C.need(len(raw_zip) == estimated and len(raw_zip) <= PART_BOUND, "EXACT_ZIP_STORED_BOUND")
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as check:
            C.need(len(check.infolist()) == len(members), "PART_MEMBER_COUNT")
            for item, detail in zip(check.infolist(), members):
                C.need(item.filename == detail["member"]
                       and C.digest(check.read(item)) == {"bytes": detail["bytes"], "sha256": detail["sha256"]},
                       "PART_BYTE_CRC_READBACK")
        C.create(artifact_root/part_name, raw_zip)
        parts.append({"name": part_name, **C.digest(raw_zip), "fragments": len(members)})
    C.need(cursor == len(fragments), "ALL_FRAGMENTS_FIT_EIGHT_PARTS")
    for descriptor in original.values():
        position = 0
        for chunk in descriptor["chunks"]:
            C.need(chunk["offset"] == position, "CONTIGUOUS_ORIGINAL_REASSEMBLY")
            position += chunk["bytes"]
        C.need(position == descriptor["bytes"], "COMPLETE_ORIGINAL_REASSEMBLY_LENGTH")
    summary = {"schema": "hepta.guard-relax22.private-delivery.v2", "execution_id": C.KEY,
        "owner_summary": owner_summary, "originals": original, "parts": parts,
        "original_files": len(original), "original_bytes": total, "fragment_count": len(fragments),
        "all_original_bytes_packaged": True,
        "source_package_private_input_contains_full_frozen_source": True,
        "original_metadata_files_included":metadata_inventory["files"],
        "numerical_recalculation_performed_by_packager": False,
        "root_external_exit_remains_authoritative": True,
        "hard_kill_before_this_summary_may_leave_only_durable_prefix_parts": True}
    summary_raw = C.json_bytes(summary)
    C.need(len(summary_raw) <= 1 << 20, "SUMMARY_ONE_MIB")
    C.create(artifact_root/SUMMARY_NAME, summary_raw)
    artifact_bytes = sum(x["bytes"] for x in parts) + len(summary_raw)
    C.need(artifact_bytes <= C.RESOURCE["artifacts_total_bytes"], "ALL_OWN_ARTIFACT_BYTES")
    C.fsync_dir(artifact_root)
    return {"parts": parts, "summary": C.digest(summary_raw), "artifact_bytes": artifact_bytes,
            "complete": True}
