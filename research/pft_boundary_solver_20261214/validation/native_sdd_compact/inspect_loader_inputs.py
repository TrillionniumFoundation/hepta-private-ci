from pathlib import Path
import hashlib
import json
import struct

ROOT = Path("/run/user/1000/pft-sdd-compact-elf-20261214-v1")
report = json.loads((ROOT / "STRIP_AND_SIZE.json").read_bytes())
old = Path(report["original"]["path"]).read_bytes()
new = Path(report["compact"]["path"]).read_bytes()
sha = lambda value: hashlib.sha256(value).hexdigest()
assert sha(old) == report["original"]["sha256"] and sha(new) == report["compact"]["sha256"]
assert report["program_headers_identical"] is True
assert report["allocated_sections_identical"] is False
for side in ("before", "after"):
    header = report[side]["header"]
    assert 0 < header["shnum"] < 0xff00 and header["shstrndx"] < 0xff00
allowed = set(range(40, 48)) | set(range(60, 64))
actual_header_changes = [{"offset_decimal": offset, "offset_hex": hex(offset),
                          "old_hex": f"{old[offset]:02x}", "new_hex": f"{new[offset]:02x}"}
                         for offset in range(64) if old[offset] != new[offset]]
assert all(item["offset_decimal"] in allowed for item in actual_header_changes)
program_ranges = []
for index, program in enumerate(report["before"]["program_headers"]):
    start, end = program["offset"], program["offset"] + program["file_size"]
    a, b = bytearray(old[start:end]), bytearray(new[start:end])
    excluded = [offset for offset in allowed if start <= offset < end]
    for offset in excluded:
        a[offset - start] = 0
        b[offset - start] = 0
    assert a == b
    program_ranges.append({"index": index, "program_type": program["type"],
                           "file_offset": start, "file_bytes": end - start,
                           "excluded_absolute_header_byte_offsets": sorted(excluded),
                           "masked_sha256_old": sha(a), "masked_sha256_new": sha(b),
                           "matched": True})

def dynamic(raw):
    programs = [p for p in report["before"]["program_headers"] if p["type"] == 2]
    assert len(programs) == 1
    p = programs[0]
    assert p["file_size"] % 16 == 0
    entries = []
    for offset in range(p["offset"], p["offset"] + p["file_size"], 16):
        tag, value = struct.unpack_from("<qQ", raw, offset)
        entries.append({"tag": tag, "value": value, "file_offset": offset})
        if tag == 0:
            break
    return {"program_header": p, "entries": entries,
            "raw_sha256": sha(raw[p["offset"]:p["offset"] + p["file_size"]])}

old_dynamic, new_dynamic = dynamic(old), dynamic(new)
assert old_dynamic == new_dynamic
entries = old_dynamic["entries"]
init_ptr = [item["value"] for item in entries if item["tag"] == 25]
init_size = [item["value"] for item in entries if item["tag"] == 27]
assert len(init_ptr) == len(init_size) == 1
old_index, init_old = next((i, section) for i, section in enumerate(report["before"]["sections"]) if section["name"] == ".init_array")
new_index, init_new = next((i, section) for i, section in enumerate(report["after"]["sections"]) if section["name"] == ".init_array")
assert init_old["type"] == init_new["type"] == 14
assert init_old["entry_size"] == 0 and init_new["entry_size"] == 8
assert init_old["address"] == init_new["address"] == init_ptr[0]
assert init_old["size"] == init_new["size"] == init_size[0] and init_size[0] % 8 == 0
assert init_old["content_sha256"] == init_new["content_sha256"]
assert init_old["offset"] == init_new["offset"]
covering = [p for p in report["before"]["program_headers"] if p["type"] == 1 and p["virtual_address"] <= init_ptr[0] and init_ptr[0] + init_size[0] <= p["virtual_address"] + p["file_size"]]
assert len(covering) == 1
assert covering[0]["offset"] + init_ptr[0] - covering[0]["virtual_address"] == init_old["offset"]
initial_failed_sections = [x for x in report["allocated_section_checks"] if not x["matched"]]
assert len(initial_failed_sections) == 1 and initial_failed_sections[0]["section"] == ".init_array"
for key in init_old:
    if key not in {"name_offset", "entry_size"}:
        assert init_old[key] == init_new[key]
review = {
    "schema": "hepta.sdd.compact-elf-loader-input-readback.v1",
    "original_sha256": sha(old), "new_sha256": sha(new),
    "original_strict_metadata_gate": False,
    "specific_metadata_difference": {"section": ".init_array", "field": "sh_entsize",
                                     "old": 0, "new": 8,
                                     "old_field_file_offset": report["before"]["header"]["shoff"] + old_index * 64 + 56,
                                     "new_field_file_offset": report["after"]["header"]["shoff"] + new_index * 64 + 56},
    "allowed_elf_header_fields": [
        {"field": "e_shoff", "byte_offsets_inclusive": [40, 47], "old": report["before"]["header"]["shoff"], "new": report["after"]["header"]["shoff"]},
        {"field": "e_shnum", "byte_offsets_inclusive": [60, 61], "old": report["before"]["header"]["shnum"], "new": report["after"]["header"]["shnum"]},
        {"field": "e_shstrndx", "byte_offsets_inclusive": [62, 63], "old": report["before"]["header"]["shstrndx"], "new": report["after"]["header"]["shstrndx"]},
    ],
    "actual_elf_header_byte_changes": actual_header_changes,
    "every_program_header_referenced_file_range": program_ranges,
    "pt_dynamic_old": old_dynamic, "pt_dynamic_new": new_dynamic,
    "dt_init_array": init_ptr[0], "dt_init_arraysz": init_size[0],
    "init_array_entry_count_at_elf64_pointer_width": init_size[0] // 8,
    "init_array_content_sha256": init_old["content_sha256"],
    "init_array_old": init_old, "init_array_new": init_new,
    "new_artifact_transport_can_be_qualified": True,
    "native_qualification_executed_by_this_review": False,
    "limits": ["This is a new artifact identity, not the original binary hash.",
               "The original strict metadata gate remains false.",
               "No general behavior equivalence is proved; self-reading programs and ELF tooling can observe changes.",
               "The fixed three native fixtures must be run on the new artifact on both hosts."],
    "primary_abi_sources": ["https://gabi.xinuos.com/elf/08-dynamic.html", "https://gabi.xinuos.com/elf/03-sheader.html"],
}
target = ROOT / "LOADER_INPUT_READBACK.json"
with target.open("x") as handle:
    json.dump(review, handle, indent=2, sort_keys=True)
print(json.dumps({"report": str(target), "bytes": target.stat().st_size, "sha256": sha(target.read_bytes()),
                  "original_strict_metadata_gate": False, "program_ranges": len(program_ranges),
                  "dynamic_entries": len(entries), "dt_init_array": init_ptr[0], "dt_init_arraysz": init_size[0],
                  "actual_header_changes": actual_header_changes, "new_artifact_transport_can_be_qualified": True}))
