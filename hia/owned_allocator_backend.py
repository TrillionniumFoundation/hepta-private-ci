"""One explicit bounded allocator profile; legacy six-section objects stay closed."""
import hashlib
import struct

MODULE = "gaussian_pairwise_frame"
MODULES = (MODULE, "gaussian_pairwise_forecast")
PROFILE = "libc-calloc-free-v1"
LOCK_FIELD = "gaussian_pairwise_allocator_profile"
PROFILE_FIELDS = ("allocator_profile", "owned_build_helper_sha256", "owned_cargo_helper_sha256", "owned_object_helper_sha256")


def admitted_profile(lock, *, seed_only):
    declared = lock.get(LOCK_FIELD)
    present = [name for name in MODULES if name in lock["modules"]]
    if not present:
        if declared is not None:
            raise ValueError("allocator profile names an absent locked module")
        return None
    if declared != PROFILE:
        raise ValueError("Gaussian pairwise requires its explicit bounded allocator profile")
    if seed_only:
        raise ValueError("the allocator profile requires the actual complete B3 build")
    if any(lock["modules"].count(name) != 1
           or lock.get("entry_profiles", {}).get(name) != "borrowed-buffers-u32-v1"
           for name in present):
        raise ValueError("allocator profile requires the explicit borrowed-buffer ABI")
    return PROFILE


def inspect_named_object(data, symbol):
    """Inspect GNU symbol-renamed ET_REL bytes; never repair an input object."""
    if symbol not in {"codex_hia_" + name for name in MODULES} or len(data) < 64:
        raise ValueError("unexpected allocator module or truncated ELF")
    header = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    ident, kind, machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, count, names = header
    if (ident != b"\x7fELF\x02\x01\x01\x00" + b"\0" * 8
            or (kind, machine, version, entry, phoff, flags, ehsize, phsize, phnum, shsize, count)
            != (1, 62, 1, 0, 0, 0, 64, 0, 0, 64, 7)
            or not 1 <= names < count or shoff % 8 or shoff + count * 64 != len(data)):
        raise ValueError("outside the named allocator ELF header")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * 64) for i in range(count)]
    if any(sections[0]):
        raise ValueError("nonzero null section")
    for row in sections[1:]:
        if row[3] or row[4] < 64 or row[4] + row[5] > shoff:
            raise ValueError("allocator section outside payload")
    occupied = sorted((row[4], row[4] + row[5]) for row in sections[1:] if row[5])
    if any(left[1] > right[0] for left, right in zip(occupied, occupied[1:])):
        raise ValueError("overlapping allocator ELF sections")

    def payload(row):
        return data[row[4]:row[4] + row[5]]

    def name_at(strings, offset):
        if not 0 <= offset < len(strings):
            raise ValueError("ELF string offset outside table")
        end = strings.find(b"\0", offset)
        if end < 0:
            raise ValueError("ELF string has no terminator")
        return strings[offset:end]

    name_bytes = payload(sections[names])
    by_name = {}
    for index, row in enumerate(sections):
        name = name_at(name_bytes, row[0])
        if name in by_name:
            raise ValueError("duplicate ELF section name")
        by_name[name] = (index, row)
    if set(by_name) != {b"", b".text", b".rela.text", b".symtab", b".strtab", b".shstrtab", b".note.GNU-stack"}:
        raise ValueError("allocator ELF section inventory differs")
    text_index, text = by_name[b".text"]
    symbol_index, sym = by_name[b".symtab"]
    string_index, strings = by_name[b".strtab"]
    name_index, name_row = by_name[b".shstrtab"]
    _, stack = by_name[b".note.GNU-stack"]
    _, rela = by_name[b".rela.text"]
    if (by_name[b""][0] != 0 or name_index != names
            or (text[1], text[2], text[4], text[6], text[7], text[8], text[9]) != (1, 6, 64, 0, 0, 16, 0)
            or text[5] == 0
            or (sym[1], sym[2], sym[5], sym[6], sym[7], sym[8], sym[9]) != (2, 0, 120, string_index, 2, 8, 24)
            or (strings[1], strings[2], strings[6], strings[7], strings[8], strings[9]) != (3, 0, 0, 0, 1, 0)
            or (name_row[1], name_row[2], name_row[6], name_row[7], name_row[8], name_row[9]) != (3, 0, 0, 0, 1, 0)
            or (stack[1], stack[2], stack[5], stack[6], stack[7], stack[8], stack[9]) != (1, 0, 0, 0, 0, 1, 0)
            or (rela[1], rela[6], rela[7], rela[8], rela[9]) != (4, symbol_index, text_index, 8, 24)
            or rela[2] not in (0, 0x40) or not 24 <= rela[5] <= 12000 * 24 or rela[5] % 24):
        raise ValueError("named allocator section shape differs")
    string_data = payload(strings)
    declared_names = string_data.split(b"\0")
    if (len(declared_names) != 5 or declared_names[0] != b"" or declared_names[-1] != b""
            or set(declared_names[1:-1]) != {symbol.encode("ascii"), b"calloc", b"free"}):
        raise ValueError("unexpected named allocator strings")
    symbols = [struct.unpack_from("<IBBHQQ", data, sym[4] + i * 24) for i in range(5)]
    if any(symbols[0]) or symbols[1] != (0, 3, 0, text_index, 0, 0):
        raise ValueError("allocator local symbols differ")
    imports, exports = {}, 0
    for index, item in enumerate(symbols[2:], 2):
        name, info, other, section, value, size = item
        name = name_at(string_data, name)
        if info != 18 or other != 0:
            raise ValueError("allocator symbol binding/type/visibility differs")
        if name == symbol.encode("ascii"):
            if section != text_index or value != 0 or not 0 < size <= text[5]:
                raise ValueError("allocator entry extent differs")
            exports += 1
        elif name in (b"calloc", b"free"):
            if section != 0 or value != 0 or size != 0 or name in imports.values():
                raise ValueError("allocator import is not exact")
            imports[index] = name
        else:
            raise ValueError("extra allocator symbol")
    if exports != 1 or set(imports.values()) != {b"calloc", b"free"}:
        raise ValueError("allocator export/import inventory differs")
    relocations = []
    previous = -1
    for at in range(rela[4], rela[4] + rela[5], 24):
        offset, info, addend = struct.unpack_from("<QQq", data, at)
        import_name = imports.get(info >> 32)
        if (not previous + 4 < offset or not 1 <= offset <= text[5] - 4
                or info & 0xffffffff != 4 or import_name is None or addend != -4
                or data[text[4] + offset - 1] != 0xe8
                or data[text[4] + offset:text[4] + offset + 4] != bytes(4)):
            raise ValueError("relocation is not an exact allocator CALL rel32")
        relocations.append({"offset": offset, "symbol": import_name.decode(), "type": "R_X86_64_PLT32", "addend": -4})
        previous = offset
    return {"profile": PROFILE, "exports": [symbol], "undefined_symbols": ["calloc", "free"],
            "relocations": relocations, "text_sha256": hashlib.sha256(payload(text)).hexdigest(),
            "object_sha256": hashlib.sha256(data).hexdigest(), "object_bytes": len(data)}


def require_same_relocations(original, named):
    expected = [{"offset": row["offset"], "symbol": row["symbol"], "type": row["type"], "addend": row["addend"]}
                for row in original["external_relocations"]]
    if expected != named["relocations"] or original["text_sha256"] != named["text_sha256"]:
        raise ValueError("renaming changed allocator code or relocation semantics")


def write_receipt(output, name, row, record, report_hash, link_fields):
    if name not in MODULES or row.get("allocator_profile") != PROFILE:
        raise ValueError("owned receipt requires the explicit module profile")
    abi = row["codex_link_abi"]
    values = {
        "module": name, "target": record["toolchain"]["target"], "mode": record["build_mode"],
        "revision": record["toolchain"]["revision"], "symbol": abi["symbol"], "object": abi["object"],
        "archive": abi["archive"], "archive_member": "hia.o", "source_sha256": row["source_sha256"],
        "toolchain_lock_sha256": record["toolchain_lock_sha256"], "build_driver_sha256": record["build_driver_sha256"],
        "cargo_helper_sha256": record["cargo_helper_sha256"], "object_sha256": abi["object_sha256"],
        "text_sha256": abi["text_sha256"], "archive_sha256": abi["archive_sha256"],
        "compiler_sha256": record["compiler_sha256"], "build_report_sha256": report_hash,
        "allocator_profile": PROFILE, "owned_build_helper_sha256": record["owned_build_helper_sha256"],
        "owned_cargo_helper_sha256": record["owned_cargo_helper_sha256"],
        "owned_object_helper_sha256": record["owned_object_helper_sha256"],
    }
    raw = "codex.hia.owned-static-link.v1\n" + "".join(f"{field}={values[field]}\n" for field in (*link_fields, *PROFILE_FIELDS))
    (output / f"{name}.owned.link").write_text(raw, encoding="ascii")
