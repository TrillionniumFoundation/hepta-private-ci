from pathlib import Path
import hashlib
import json
import lzma
import shutil
import struct
import subprocess
import time

SOURCE = Path("/run/user/1000/pft-rust-staging-20261214-v1/target/debug/examples/head_sdd_compile")
OUT = Path("/run/user/1000/pft-sdd-compact-elf-20261214-v1")
ORIGINAL_SHA = "3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def elf(raw):
    assert raw[:6] == b"\x7fELF\x02\x01"
    names = ("type", "machine", "version", "entry", "phoff", "shoff", "flags",
             "ehsize", "phentsize", "phnum", "shentsize", "shnum", "shstrndx")
    header = dict(zip(names, struct.unpack_from("<HHIQQQIHHHHHH", raw, 16)))
    assert header["machine"] == 62 and header["phentsize"] == 56 and header["shentsize"] == 64
    assert 0 < header["shnum"] < 0xffff and header["shstrndx"] < header["shnum"]
    sections = []
    fields = ("name_offset", "type", "flags", "address", "offset", "size", "link", "info", "alignment", "entry_size")
    for index in range(header["shnum"]):
        offset = header["shoff"] + index * header["shentsize"]
        assert offset + 64 <= len(raw)
        section = dict(zip(fields, struct.unpack_from("<IIQQQQIIQQ", raw, offset)))
        if section["type"] != 8:
            assert section["offset"] + section["size"] <= len(raw)
        sections.append(section)
    table_section = sections[header["shstrndx"]]
    strings = raw[table_section["offset"]:table_section["offset"] + table_section["size"]]
    for section in sections:
        end = strings.index(0, section["name_offset"])
        section["name"] = strings[section["name_offset"]:end].decode("utf-8")
    for section in sections:
        section["link_target_name"] = sections[section["link"]]["name"] if section["link"] else None
        if section["type"] in (4, 9):
            section["info_target_name"] = sections[section["info"]]["name"] if section["info"] else None
        section["content_sha256"] = None if section["type"] == 8 else sha(raw[section["offset"]:section["offset"] + section["size"]])
    programs = []
    fields = ("type", "flags", "offset", "virtual_address", "physical_address", "file_size", "memory_size", "alignment")
    for index in range(header["phnum"]):
        offset = header["phoff"] + index * header["phentsize"]
        assert offset + 56 <= len(raw)
        row = dict(zip(fields, struct.unpack_from("<IIQQQQQQ", raw, offset)))
        assert row["offset"] + row["file_size"] <= len(raw)
        programs.append(row)
    return {"ident_hex": raw[:16].hex(), "header": header, "sections": sections, "program_headers": programs}


OUT.mkdir(mode=0o700, exist_ok=False)
original = SOURCE.read_bytes()
assert len(original) == 16461792 and sha(original) == ORIGINAL_SHA
target = OUT / "head_sdd_compile"
shutil.copyfile(SOURCE, target)
target.chmod(0o700)
argv = ["/usr/bin/strip", "--strip-debug", str(target)]
started = time.perf_counter()
result = subprocess.run(argv, capture_output=True, timeout=60)
strip_elapsed = time.perf_counter() - started
(OUT / "strip.stdout.txt").write_bytes(result.stdout)
(OUT / "strip.stderr.txt").write_bytes(result.stderr)
assert result.returncode == 0
compact = target.read_bytes()
before, after = elf(original), elf(compact)
header_fields = [name for name in before["header"] if name not in {"shoff", "shnum", "shstrndx"}]
header_equal = before["ident_hex"] == after["ident_hex"] and all(before["header"][key] == after["header"][key] for key in header_fields)
program_headers_equal = before["program_headers"] == after["program_headers"]
alloc_before = {item["name"]: item for item in before["sections"] if item["flags"] & 2}
alloc_after = {item["name"]: item for item in after["sections"] if item["flags"] & 2}
section_checks = []
for name in sorted(alloc_before.keys() | alloc_after.keys()):
    old, new = alloc_before.get(name), alloc_after.get(name)
    fields = [key for key in (old or new) if key not in {"name_offset", "offset", "link", "info"}]
    same = old is not None and new is not None and all(old[key] == new[key] for key in fields)
    if same and old["type"] not in (4, 9):
        same = old["info"] == new["info"]
    section_checks.append({"section": name, "matched": same,
                           "old": old, "new": new})
load_checks = []
if program_headers_equal:
    for index, row in enumerate(before["program_headers"]):
        if row["type"] != 1:
            continue
        start, end = row["offset"], row["offset"] + row["file_size"]
        old, new = bytearray(original[start:end]), bytearray(compact[start:end])
        for lower, upper in ((40, 48), (60, 64)):
            for position in range(max(start, lower), min(end, upper)):
                old[position - start] = 0
                new[position - start] = 0
        load_checks.append({"program_header_index": index, "masked_content_sha256_old": sha(old),
                            "masked_content_sha256_new": sha(new), "matched": old == new})
assert SOURCE.read_bytes() == original
compression_started = time.perf_counter()
compressed = lzma.compress(compact, preset=9)
compression_elapsed = time.perf_counter() - compression_started
(OUT / "head_sdd_compile.xz").write_bytes(compressed)
assert lzma.decompress(compressed) == compact
report = {
    "schema": "hepta.sdd.compact-elf-transform.v1",
    "original": {"path": str(SOURCE), "bytes": len(original), "sha256": ORIGINAL_SHA},
    "compact": {"path": str(target), "bytes": len(compact), "sha256": sha(compact)},
    "xz": {"path": str(OUT / "head_sdd_compile.xz"), "bytes": len(compressed), "sha256": sha(compressed)},
    "strip": {"argv": argv, "returncode": result.returncode, "elapsed_seconds": strip_elapsed,
              "stdout_sha256": sha(result.stdout), "stderr_sha256": sha(result.stderr)},
    "compression_elapsed_seconds": compression_elapsed,
    "base64_payload_bytes_without_wrapper": 4 * ((len(compressed) + 2) // 3),
    "official_kaggle_complete_source_cap": 2097152,
    "original_binary_unchanged": True,
    "section_header_only_elf_header_fields_excluded": ["shoff", "shnum", "shstrndx"],
    "other_elf_header_fields_identical": header_equal,
    "program_headers_identical": program_headers_equal,
    "allocated_sections_identical": all(item["matched"] for item in section_checks),
    "allocated_section_checks": section_checks,
    "load_checks_excluding_only_elf_section_table_header_bytes": load_checks,
    "text_sha256": alloc_after[".text"]["content_sha256"],
    "before": before, "after": after,
    "native_qualification_executed": False,
    "scope": "A new transport artifact identity. Structural comparison does not replace fixed native qualification or establish cloud execution.",
}
(OUT / "STRIP_AND_SIZE.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
summary = {key: report[key] for key in ("original", "compact", "xz", "base64_payload_bytes_without_wrapper", "official_kaggle_complete_source_cap", "original_binary_unchanged", "other_elf_header_fields_identical", "program_headers_identical", "allocated_sections_identical", "text_sha256", "native_qualification_executed")}
summary["load_checks_all_passed"] = bool(load_checks) and all(item["matched"] for item in load_checks)
summary["report_path"] = str(OUT / "STRIP_AND_SIZE.json")
summary["report_sha256"] = sha((OUT / "STRIP_AND_SIZE.json").read_bytes())
print(json.dumps(summary), flush=True)
assert header_equal and program_headers_equal and summary["allocated_sections_identical"] and summary["load_checks_all_passed"]
