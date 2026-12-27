"""Bounded lossless parts. Parts are gzip of concatenated bytes, never executable."""
from pathlib import Path
from hashlib import sha1, sha256
import gzip
import zlib
from split_prepare_io import ROOT, PART, need, pin, relative, encoded, unpack_part, verify_content


def output_directory(mode, host):
    names = {
        ("pack", "rog"): "transport_materials_to_desktop_v1",
        ("pack", "desktop"): "transport_workspace_to_rog_v1",
        ("pack_build", "desktop"): "transport_build_to_rog_v1",
    }
    need((mode, host) in names, "fixed_export_host_and_path")
    return ROOT / names[(mode, host)]


def pack(io, output, specs, read_original, record, boundary):
    """Three complete source reads. Source metadata equality is host-local."""
    need(len(specs) <= 12773 and len({x["path"] for x in specs}) == len(specs),
         "fixed_export_member_count")
    cap = (454337778 if io.mode == "pack" else (1 << 30) + (17 << 20))
    need(sum(x["bytes"] for x in specs) <= cap, "export_total_raw_cap")
    before, files, parts = {}, [], []
    record["source_before"] = before
    record["packed_files"], record["parts"] = files, parts
    for spec in specs:
        relative(spec["path"])
        row, raw = read_original(spec)
        need(spec.get("sha256") is not None or spec.get("git_blob") is not None,
             "fixed_content_identity_before_export")
        verify_content(spec, raw)
        need(row["pin"] == pin(raw) and len(raw) == spec["bytes"], "export_before_complete")
        before[spec["path"]] = row
    io.new_dir(output)
    buffer = bytearray()
    raw_position = 0

    def flush():
        nonlocal buffer
        if not buffer:
            return
        io.check()
        need(len(parts) < 40 and len(buffer) <= PART, "forty_32MiB_parts")
        raw = bytes(buffer)
        packed = gzip.compress(raw, compresslevel=6, mtime=0)
        need(len(packed) <= len(raw) + 65536, "bounded_gzip_expansion")
        name = "part_%03d.gz" % len(parts)
        written = io.put(output / name, packed)
        parts.append({"name": name, "raw_pin": pin(raw), "compressed_pin": pin(packed),
                      "crc32": "%08x" % (zlib.crc32(raw) & 0xffffffff),
                      "metadata": written["metadata"]})
        buffer = bytearray()

    for spec in specs:
        row, raw = read_original(spec)
        need(row == before[spec["path"]], "export_second_whole_source_equal")
        files.append({"path": spec["path"], "mode": spec["mode"], "offset": raw_position,
                      "pin": row["pin"], "source": row})
        cursor = 0
        while cursor < len(raw):
            io.check()
            n = min(PART - len(buffer), len(raw) - cursor)
            buffer.extend(raw[cursor:cursor+n])
            cursor += n
            raw_position += n
            if len(buffer) == PART:
                flush()
    flush()
    for spec in specs:
        row, raw = read_original(spec)
        need(row == before[spec["path"]], "export_third_whole_source_equal")
    for part in parts:
        row, raw = io.read(output / part["name"], PART + 65536, keep=True)
        need(row["pin"] == part["compressed_pin"] and row["metadata"] == part["metadata"],
             "packed_part_after_pin_and_metadata")
        original = unpack_part(raw, part["raw_pin"]["bytes"])
        need(pin(original) == part["raw_pin"], "packed_part_full_gunzip_readback")
    value = {"schema": "hepta.minilm.split-lossless-parts.v1",
             "format": "concatenated original bytes in deterministic file order",
             "compression": {"kind": "gzip", "compresslevel": 6, "mtime": 0,
                             "raw_part_cap": PART, "part_cap": 40},
             "files": files, "parts": parts, "file_count": len(files),
             "raw_bytes": raw_position, "boundary": boundary,
             "source_full_byte_checks": 3, "source_unchanged": True,
             "execution_in_this_stage": {"Cargo": 0, "model": 0, "qualification": 0},
             "complete": True}
    need(sum(p["raw_pin"]["bytes"] for p in parts) == raw_position
         and sum(p["compressed_pin"]["bytes"] for p in parts) <= cap + 40 * 65536,
         "complete_parts_byte_join")
    manifest_raw = encoded(value)
    need(len(manifest_raw) <= 16 << 20, "bounded_pack_metadata")
    written = io.put(output / "PACK.json", manifest_raw)
    record["pack_manifest"] = {"path": str(output / "PACK.json"),
                               "pin": written["pin"], "metadata": written["metadata"]}
    record["source_unchanged"] = True
    return value


class Archive:
    def __init__(self, io, path, expected, cap, allowed_count):
        self.io, self.path, self.input_rows = io, Path(path), {}
        value, row, raw = io.json(path, expected, 32 << 20)
        self.input_rows["PACK.json"] = row
        self.value = value
        need(value["schema"] == "hepta.minilm.split-lossless-parts.v1"
             and value["complete"] is True and value["source_unchanged"] is True
             and value["source_full_byte_checks"] == 3
             and value["compression"] == {
                 "kind": "gzip", "compresslevel": 6, "mtime": 0,
                 "raw_part_cap": PART, "part_cap": 40}, "accepted_parts_contract")
        files, parts = value["files"], value["parts"]
        need(type(files) is list and len(files) <= allowed_count
             and value["file_count"] == len(files)
             and len({f["path"] for f in files}) == len(files)
             and type(parts) is list and len(parts) <= 40, "bounded_parts_inventory")
        offset = 0
        for f in files:
            relative(f["path"])
            need(set(f) == {"path", "mode", "offset", "pin", "source"}
                 and f["mode"] in ("100644", "100755", "120000")
                 and type(f["offset"]) is int and f["offset"] == offset,
                 "complete_contiguous_file_layout")
            from split_prepare_io import valid_pin
            valid_pin(f["pin"], 512 << 20)
            need(f["source"]["pin"] == f["pin"], "original_member_pin")
            offset += f["pin"]["bytes"]
        need(offset == value["raw_bytes"] <= cap, "complete_archive_raw_bound")
        total = 0
        for i, part in enumerate(parts):
            need(part["name"] == "part_%03d.gz" % i
                 and 0 < part["raw_pin"]["bytes"] <= PART
                 and part["compressed_pin"]["bytes"] <= part["raw_pin"]["bytes"] + 65536,
                 "fixed_part_name_size")
            total += part["raw_pin"]["bytes"]
        need(total == offset and (offset > 0 or parts == []), "part_and_file_total")
        self.files = files
        self.by_path = {f["path"]: f for f in files}
        self.fixed_specs = None
        self.preflight_complete = False

    def bind_specs(self, specs):
        need(set(specs) == set(self.by_path), "exact_received_fixed_member_set")
        for name, f in self.by_path.items():
            spec = specs[name]
            need(f["mode"] == spec["mode"] and f["pin"]["bytes"] == spec["bytes"]
                 and (spec.get("sha256") is None or f["pin"]["sha256"] == spec["sha256"]),
                 "fixed_received_member_shape_and_pin")
        if self.fixed_specs != specs:
            self.preflight_complete = False
        self.fixed_specs = specs

    def scan(self, wants=(), sink=None):
        """Every scan checks full parts and every member; optional sink sees one file at a time."""
        need(self.fixed_specs is not None, "fixed_specs_before_archive_read")
        if sink is not None:
            need(self.preflight_complete, "whole_archive_preflight_before_any_sink")
        self.preflight_complete = False
        wants = set(wants)
        need(wants <= set(self.by_path), "only_declared_collected_members")
        need(sum(self.by_path[k]["pin"]["bytes"] for k in wants) <= 32 << 20,
             "bounded_small_member_collection")
        got, chunks, file_index, done, digest, current = {}, [], 0, 0, None, None
        git_digest = None

        def begin():
            nonlocal digest, current, done, chunks, git_digest
            if file_index == len(self.files):
                return
            current = self.files[file_index]
            done, chunks, digest = 0, [], sha256()
            spec = self.fixed_specs[current["path"]]
            git_digest = None if spec.get("git_blob") is None else sha1(
                b"blob " + str(spec["bytes"]).encode() + b"\0")
            if sink is not None:
                sink.begin(current)

        def finish():
            nonlocal file_index
            need({"bytes": done, "sha256": digest.hexdigest()} == current["pin"],
                 "reconstructed_whole_member_SHA")
            if git_digest is not None:
                need(git_digest.hexdigest() == self.fixed_specs[current["path"]]["git_blob"],
                     "reconstructed_exact_Git_blob")
            if current["path"] in wants:
                got[current["path"]] = b"".join(chunks)
            if sink is not None:
                sink.end(current)
            file_index += 1
            begin()

        begin()
        while file_index < len(self.files) and current["pin"]["bytes"] == 0:
            finish()
        for part in self.value["parts"]:
            row, raw = self.io.read(self.path.parent / part["name"], PART + 65536, keep=True)
            need(row["pin"] == part["compressed_pin"], "complete_received_part_SHA")
            if part["name"] in self.input_rows:
                need(row == self.input_rows[part["name"]], "received_part_metadata_unchanged")
            else:
                self.input_rows[part["name"]] = row
            original = unpack_part(raw, part["raw_pin"]["bytes"])
            need(pin(original) == part["raw_pin"]
                 and "%08x" % (zlib.crc32(original) & 0xffffffff) == part["crc32"],
                 "whole_part_raw_SHA_CRC")
            cursor = 0
            while cursor < len(original):
                self.io.check()
                need(file_index < len(self.files), "no_trailing_raw_bytes")
                n = min(len(original) - cursor, current["pin"]["bytes"] - done)
                need(n > 0, "file_segment_progress")
                block = original[cursor:cursor+n]
                digest.update(block)
                if git_digest is not None:
                    git_digest.update(block)
                if current["path"] in wants:
                    chunks.append(block)
                if sink is not None:
                    sink.write(current, block)
                done += n
                cursor += n
                if done == current["pin"]["bytes"]:
                    finish()
                    while file_index < len(self.files) and current["pin"]["bytes"] == 0:
                        finish()
        need(file_index == len(self.files), "all_original_files_complete")
        self.preflight_complete = sink is None
        return got

    def final_inputs(self):
        for name, expected in self.input_rows.items():
            path = self.path if name == "PACK.json" else self.path.parent / name
            cap = 32 << 20 if name == "PACK.json" else PART + 65536
            row, _ = self.io.read(path, cap)
            need(row == expected, "transport_input_full_after:" + name)


class CopySink:
    def __init__(self, io, destination, fixed_specs):
        self.io, self.destination, self.fixed_specs = io, Path(destination), fixed_specs
        self.handle, self.link_buffer, self.outputs = None, bytearray(), {}

    def begin(self, f):
        need(f["path"] in self.fixed_specs, "fixed_receiver_path")
        spec = self.fixed_specs[f["path"]]
        need(f["mode"] == spec["mode"] and f["pin"]["bytes"] == spec["bytes"],
             "received_member_exact_shape")
        if spec.get("sha256") is not None:
            need(f["pin"]["sha256"] == spec["sha256"], "received_expected_file_SHA")
        self.link_buffer = bytearray()
        if f["mode"] != "120000":
            mode = 0o755 if f["mode"] == "100755" else 0o644
            self.handle = self.io.open_new(self.destination / f["path"], spec["bytes"], mode)

    def write(self, f, block):
        if f["mode"] == "120000":
            self.link_buffer.extend(block)
            need(len(self.link_buffer) <= 7, "license_link_bound")
        else:
            self.io.append(self.handle, block)

    def end(self, f):
        if f["mode"] == "120000":
            row = self.io.symlink(self.destination / f["path"], bytes(self.link_buffer))
        else:
            handle, self.handle = self.handle, None
            row = self.io.finish(handle, f["pin"])
        self.outputs[f["path"]] = {"pin": row["pin"], "metadata": row["metadata"]}

    def close_partial(self, exc):
        if self.handle is not None:
            self.io.close(self.handle[0], exc)
            self.io.close(self.handle[1], exc)
            self.handle = None
