"""Compare the same-object pair; never exempt build-ID from the strict gate."""

import argparse
import hashlib
import json
import mmap
from pathlib import Path
import struct
import traceback
import zlib


SHF_ALLOC = 2
SHF_COMPRESSED = 0x800
SHT_NOBITS = 8


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Elf:
    def __init__(self, path):
        self.path = Path(path)
        self.file = self.path.open("rb")
        self.data = mmap.mmap(self.file.fileno(), 0, access=mmap.ACCESS_READ)
        self.identity = self.data[:16]
        assert self.identity[:7] == b"\x7fELF\x02\x01\x01", "Expected ELF64 little-endian version 1"
        keys = ("type", "machine", "version", "entry", "phoff", "shoff", "flags", "ehsize", "phentsize", "phnum", "shentsize", "shnum", "shstrndx")
        self.header = dict(zip(keys, struct.unpack_from("<HHIQQQIHHHHHH", self.data, 16), strict=True))
        h = self.header
        assert h["ehsize"] == 64 and h["shentsize"] == 64 and h["phentsize"] == 56
        assert 0 < h["shnum"] < 4096 and 0 <= h["shstrndx"] < h["shnum"]
        assert h["shoff"] + h["shnum"] * 64 <= len(self.data)
        names = ("name_offset", "type", "flags", "addr", "offset", "size", "link", "info", "align", "entsize")
        sections = [dict(zip(names, struct.unpack_from("<IIQQQQIIQQ", self.data, h["shoff"] + i * 64), strict=True)) for i in range(h["shnum"])]
        strings = sections[h["shstrndx"]]
        table = self.data[strings["offset"]:strings["offset"] + strings["size"]]
        self.sections = {}
        for index, section in enumerate(sections):
            start = section["name_offset"]
            end = table.find(b"\0", start)
            assert 0 <= start <= end
            name = table[start:end].decode("utf-8")
            assert name not in self.sections
            assert section["type"] == SHT_NOBITS or section["offset"] + section["size"] <= len(self.data)
            self.sections[name] = {**section, "index": index}
        self.program_headers = []
        assert h["phoff"] + h["phnum"] * 56 <= len(self.data)
        keys = ("type", "flags", "offset", "vaddr", "paddr", "filesz", "memsz", "align")
        for index in range(h["phnum"]):
            item = dict(zip(keys, struct.unpack_from("<IIQQQQQQ", self.data, h["phoff"] + index * 56), strict=True))
            assert item["offset"] + item["filesz"] <= len(self.data)
            self.program_headers.append(item)

    def section_bytes(self, item):
        return b"" if item["type"] == SHT_NOBITS else self.data[item["offset"]:item["offset"] + item["size"]]

    def close(self):
        self.data.close()
        self.file.close()


def compare(compressed_path, uncompressed_path):
    compressed = Elf(compressed_path)
    original = Elf(uncompressed_path)
    result = {"schema": "hepta.fixture-dwarf-exact-elf-comparison.v3", "strict_build_id_included": True,
              "compressed": {"path": str(compressed.path), "bytes": len(compressed.data), "sha256": sha(compressed.data)},
              "uncompressed": {"path": str(original.path), "bytes": len(original.data), "sha256": sha(original.data)},
              "differences": [], "sections": [], "load_segments": []}

    def check(ok, name, detail=None):
        if not ok:
            result["differences"].append({"check": name, "detail": detail})
        return bool(ok)

    try:
        check(compressed.identity == original.identity, "elf_identity")
        check({k: v for k, v in compressed.header.items() if k != "shoff"} == {k: v for k, v in original.header.items() if k != "shoff"}, "elf_header_except_section_table_offset", {"compressed": compressed.header, "uncompressed": original.header})
        check(compressed.program_headers == original.program_headers, "program_headers", {"compressed": compressed.program_headers, "uncompressed": original.program_headers})
        check(list(compressed.sections) == list(original.sections), "complete_ordered_section_population")
        assert set(compressed.sections) == set(original.sections), "Cannot compare different section populations"
        for name, base in original.sections.items():
            candidate = compressed.sections[name]
            left = compressed.section_bytes(candidate)
            right = original.section_bytes(base)
            row = {"name": name, "compressed_header": candidate, "uncompressed_header": base,
                   "compressed_raw_sha256": sha(left), "uncompressed_raw_sha256": sha(right),
                   "allocated": bool(base["flags"] & SHF_ALLOC), "dwarf": name.startswith(".debug")}
            if row["dwarf"] and not row["allocated"]:
                assert not base["flags"] & SHF_COMPRESSED
                header_keys = ("type", "addr", "link", "info", "entsize", "index", "name_offset")
                check(all(candidate[key] == base[key] for key in header_keys), name + ":debug_header_identity")
                if candidate["flags"] & SHF_COMPRESSED:
                    assert len(left) >= 24
                    algorithm, reserved, expanded_size, expanded_align = struct.unpack_from("<IIQQ", left)
                    check(algorithm == 1 and reserved == 0, name + ":zlib_header", {"type": algorithm, "reserved": reserved})
                    check(candidate["flags"] == base["flags"] | SHF_COMPRESSED, name + ":only_compressed_flag_added")
                    check(candidate["align"] == 8 and expanded_align == base["align"], name + ":alignment_preserved", {"sh_align": candidate["align"], "ch_align": expanded_align, "original": base["align"]})
                    check(expanded_size == base["size"], name + ":declared_original_size")
                    decoder = zlib.decompressobj()
                    expanded = decoder.decompress(left[24:], expanded_size + 1)
                    assert decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                    check(len(expanded) == expanded_size, name + ":exact_expanded_length")
                    equal = check(expanded == right, name + ":decompressed_original_bytes")
                    row.update(compression="zlib", decompressed_bytes=len(expanded), decompressed_sha256=sha(expanded), original_bytes_equal=equal)
                    del expanded
                else:
                    check(candidate["flags"] == base["flags"] and candidate["align"] == base["align"], name + ":uncompressed_debug_header")
                    row.update(compression="none", original_bytes_equal=check(left == right, name + ":uncompressed_debug_bytes"))
            else:
                fields = ("type", "flags", "addr", "size", "link", "info", "align", "entsize", "index", "name_offset")
                check(all(candidate[key] == base[key] for key in fields), name + ":noncompressed_metadata")
                if row["allocated"]:
                    check(candidate["offset"] == base["offset"], name + ":allocated_file_offset")
                row["original_bytes_equal"] = check(left == right, name + ":exact_bytes")
                if left != right:
                    row["differing_byte_count"] = sum(a != b for a, b in zip(left, right)) + abs(len(left) - len(right))
                    row["first_differing_offsets"] = [i for i, (a, b) in enumerate(zip(left, right)) if a != b][:128]
                    if max(len(left), len(right)) <= 4096:
                        row.update(compressed_full_hex=left.hex(), uncompressed_full_hex=right.hex())
            result["sections"].append(row)
        for index, (left, right) in enumerate(zip(compressed.program_headers, original.program_headers, strict=True)):
            if left["type"] != 1 or right["type"] != 1:
                continue
            a = compressed.data[left["offset"]:left["offset"] + left["filesz"]]
            b = original.data[right["offset"]:right["offset"] + right["filesz"]]
            result["load_segments"].append({"index": index, "compressed_sha256": sha(a), "uncompressed_sha256": sha(b), "bytes_equal": check(a == b, f"PT_LOAD[{index}]:all_bytes")})
        result["debug_section_count"] = sum(row["dwarf"] for row in result["sections"])
        result["compressed_debug_section_count"] = sum(row.get("compression") == "zlib" for row in result["sections"])
        check(result["compressed_debug_section_count"] > 0, "actual_debug_compression_present")
        result["allocated_section_count"] = sum(row["allocated"] for row in result["sections"])
        result["status"] = "passed_strict_allocation_and_full_debug_bytes" if not result["differences"] else "failed_strict_byte_gate"
        return result
    finally:
        compressed.close()
        original.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--compressed", required=True)
    parser.add_argument("--uncompressed", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    try:
        result = compare(args.compressed, args.uncompressed)
    except BaseException as error:
        result = {"schema": "hepta.fixture-dwarf-exact-elf-comparison.v3", "status": "failed", "error": repr(error), "traceback": traceback.format_exc()}
    output = Path(args.output)
    assert not output.exists()
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"path": str(output), "sha256": sha(output.read_bytes()), "status": result["status"], "differences": result.get("differences")}), flush=True)
    return 0 if result["status"] == "passed_strict_allocation_and_full_debug_bytes" else 1


if __name__ == "__main__":
    raise SystemExit(main())
