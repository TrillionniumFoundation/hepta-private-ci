def pack_complete_originals(output, names, entries, start):
    """Data-only finalization after the single unchanged worker has stopped."""
    import zipfile
    pack_start, pack_cpu = time.monotonic(), time.process_time()
    def deadline(): need(time.monotonic() - start < 599, "archive_finalization_deadline")
    deadline()
    need(len(names) == 30 and len(set(names)) == 30 and
         all(Path(n).name == n and n.isascii() for n in names), "archive_fixed_names")
    rows = {r["name"]: r for r in entries}
    need(len(entries) == len(rows) == 30 and set(rows) == set(names) and all(0 <= r["bytes"] <= 4 * 1024**2 for r in rows.values()),
         "archive_original_bounds")
    manifest_name = "COMPLETE_ARCHIVE_MANIFEST.json"
    need(manifest_name not in rows and "00_COMPLETE_H3.zip" not in rows, "archive_reserved_names")
    manifest = encoded({"schema": "wsp-H3-complete-original-artifact-archive-v1",
        "scientific_key": CONFIG["key"], "phase": "H", "original_artifact_count": 30,
        "originals": [rows[n] for n in sorted(names)],
        "missing_markers_remain_not_produced": True, "compression": "ZIP_STORED",
        "archive_cost_receipt_is_in_normal_stdout": True})
    need(len(manifest) <= 16384, "archive_manifest_bound")
    members = sorted(names) + [manifest_name]
    expected_size = (sum(r["bytes"] for r in rows.values()) + len(manifest) + 22 +
                     sum(76 + 2 * len(n.encode("ascii")) for n in members))
    need(expected_size <= 32 * 1024**2, "archive_provider_single_artifact_bound")
    temp, final = output / ".H3_COMPLETE.part", output / "00_COMPLETE_H3.zip"
    need(not temp.exists() and not final.exists(), "archive_create_only")
    packed_bytes = verified_bytes = 0
    with open(temp, "xb") as stream:
        os.chmod(temp, 0o600)
        with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
            for n in members:
                deadline()
                if n == manifest_name: raw = manifest
                else:
                    fd = os.open(output / n, os.O_RDONLY | os.O_NOFOLLOW)
                    with os.fdopen(fd, "rb") as source:
                        st = os.fstat(source.fileno())
                        need(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
                             st.st_size == rows[n]["bytes"], "archive_open_identity")
                        raw = source.read(rows[n]["bytes"] + 1)
                    need(len(raw) == rows[n]["bytes"] and hashlib.sha256(raw).hexdigest() == rows[n]["sha256"],
                         "archive_exact_original_bytes")
                    packed_bytes += len(raw)
                info = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
                info.create_system, info.external_attr = 3, 0o100600 << 16
                archive.writestr(info, raw, compress_type=zipfile.ZIP_STORED)
        stream.flush(); os.fsync(stream.fileno())
    need(temp.stat().st_size == expected_size, "archive_exact_encoded_size")
    with zipfile.ZipFile(temp, "r") as archive:
        need(archive.namelist() == members, "archive_exact_member_order")
        for info in archive.infolist():
            need(time.monotonic() - start < 599 and info.compress_type == zipfile.ZIP_STORED and
                 info.file_size <= 4 * 1024**2 and not info.flag_bits & 1, "archive_readback_bounds")
            raw = archive.read(info.filename); verified_bytes += len(raw)
            if info.filename == manifest_name: need(raw == manifest, "archive_manifest_exact")
            else:
                expected = rows[info.filename]
                need(len(raw) == expected["bytes"] and hashlib.sha256(raw).hexdigest() == expected["sha256"],
                     "archive_member_readback_identity")
    identity = pin(temp)
    deadline()
    os.link(temp, final, follow_symlinks=False); temp.unlink(); sync_dir(output)
    deadline()
    return {"name": final.name, **identity, "members": 31, "originals": 30,
        "original_bytes_read_and_hashed": packed_bytes,
        "archive_member_readback_bytes": verified_bytes,
        "archive_sha256_read_bytes": identity["bytes"],
        "parent_cpu_seconds": time.process_time() - pack_cpu,
        "wall_seconds_through_fsync": time.monotonic() - pack_start,
        "wrapper_elapsed_seconds_through_fsync": time.monotonic() - start,
        "deadline_seconds": 599, "deadline_kind": "cooperative checks within unchanged provider 600s",
        "archive_does_not_make_missing_markers_original_outputs": True}
