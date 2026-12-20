"""Closed two-object archive and x86-64 syscall adapter profile."""
import struct

ENTRY = "codex_hia_fd_transfer"
POLICY = "codex_hia_fd_transfer_policy_v1"
PROFILES = {
    "fd_transfer": ("inherited-fd-transfer-v1", ENTRY, POLICY, 307, 0x8b),
    "fd_sync": ("inherited-fd-sync-v1", "codex_hia_fd_sync", "codex_hia_fd_sync_policy_v1", 87, 0x30),
}


def require(value, message):
    if not value:
        raise ValueError(message)


def members(data):
    require(data.startswith(b"!<arch>\n"), "FD archive must be ordinary")
    at, result, indexes = 8, {}, 0
    while at < len(data):
        header = data[at:at + 60]
        require(len(header) == 60 and header[58:] == b"`\n", "FD archive header")
        name = header[:16].decode("ascii").rstrip(" ")
        digits = header[48:58].decode("ascii").strip(" ")
        require(bool(digits) and digits.isascii() and digits.isdigit(), "FD member size")
        size, start = int(digits), at + 60
        end = start + size
        require(end <= len(data), "FD archive payload")
        if name == "/":
            indexes += 1
            require(indexes <= 1, "duplicate FD symbol index")
        else:
            require(name in ("adapter.o/", "policy.o/") and name not in result,
                    "unexpected or duplicate FD archive member")
            result[name] = data[start:end]
        if size % 2:
            require(data[end:end + 1] == b"\n", "FD archive padding")
        at = end + size % 2
    require(at == len(data) and list(result) == ["adapter.o/", "policy.o/"],
            "FD archive must have exactly the ordered adapter and policy")
    return result


def adapter_text(data, module="fd_transfer"):
    _, entry, policy, size, call = PROFILES[module]
    require(len(data) >= 64, "truncated FD adapter")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    require(h[0] == b"\x7fELF\x02\x01\x01\x00" + b"\0" * 8 and
            h[1:6] == (1, 62, 1, 0, 0) and h[7:12] == (0, 64, 0, 0, 64)
            and h[12:] == (9, 8) and h[6] + 576 == len(data),
            "FD adapter ELF profile")
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, h[6] + i * 64) for i in range(9)]
    require(not any(sections[0]), "non-null FD ELF null section")

    def payload(row):
        require(row[3] == 0 and row[4] >= 64 and row[4] + row[5] <= h[6],
                "FD section bounds")
        return data[row[4]:row[4] + row[5]]

    strings = payload(sections[8])
    expected = ["", ".text", ".rela.text", ".data", ".bss", ".note.GNU-stack",
                ".symtab", ".strtab", ".shstrtab"]
    names = []
    for row in sections:
        end = strings.find(b"\0", row[0])
        require(end >= row[0], "FD section name")
        names.append(strings[row[0]:end].decode("ascii"))
    require(names == expected, "FD adapter section inventory")
    text, rela, data_s, bss, stack, sym, strtab, shstr = sections[1:]
    require((text[1], text[2], text[5], text[6], text[7], text[8], text[9])
            == (1, 6, size, 0, 0, 16, 0), "FD adapter text profile")
    require((rela[1], rela[2], rela[5], rela[6], rela[7], rela[8], rela[9])
            == (4, 64, 24, 6, 1, 8, 24), "FD adapter relocation profile")
    for row, kind, flags in ((data_s, 1, 3), (bss, 8, 3), (stack, 1, 0)):
        require((row[1], row[2], row[5], row[6], row[7], row[8], row[9])
                == (kind, flags, 0, 0, 0, 1, 0), "FD adapter empty section")
        payload(row)
    require((sym[1], sym[2], sym[5], sym[6], sym[7], sym[8], sym[9])
            == (2, 0, 72, 7, 1, 8, 24), "FD adapter symbol table")
    for row in (strtab, shstr):
        require((row[1], row[2], row[6], row[7], row[8], row[9])
                == (3, 0, 0, 0, 1, 0), "FD adapter strings")
    st = payload(strtab)
    symbols = list(struct.iter_unpack("<IBBHQQ", payload(sym)))
    require(not any(symbols[0]), "non-null FD symbol")
    for row, name, info, visibility, index, length in (
        (symbols[1], entry, 18, 0, 1, size),
        (symbols[2], policy, 16, 2, 0, 0),
    ):
        end = st.find(b"\0", row[0])
        require(end >= row[0] and st[row[0]:end] == name.encode("ascii") and
                row[1:] == (info, visibility, index, 0, length),
                "FD adapter public/import symbol")
    relocation = struct.unpack("<QQq", payload(rela))
    require(relocation == (call, (2 << 32) | 4, -4),
            "FD adapter must have its one policy call relocation")
    code = payload(text)
    require(code[call - 1:call + 4] == b"\xe8\0\0\0\0", "FD policy call encoding")
    return code
