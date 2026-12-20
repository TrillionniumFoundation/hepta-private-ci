// Closed adapter ELF and two-member archive admission. Pure HIA checks stay separate.
fn hia_fd_members(data: &[u8]) -> (&[u8], &[u8]) {
    assert!(
        data.starts_with(b"!<arch>\n"),
        "FD ordinary archive required"
    );
    let mut at = 8usize;
    let mut index_count = 0;
    let mut members = Vec::new();
    while at < data.len() {
        let header = data
            .get(
                at..at
                    .checked_add(60)
                    .unwrap_or_else(|| panic!("FD archive header")),
            )
            .unwrap_or_else(|| panic!("truncated FD archive header"));
        assert_eq!(&header[58..], b"`\n", "FD archive header");
        let name = std::str::from_utf8(&header[..16])
            .unwrap_or_else(|_| panic!("FD member name"))
            .trim_end_matches(' ');
        let digits = std::str::from_utf8(&header[48..58])
            .unwrap_or_else(|_| panic!("FD member size"))
            .trim_matches(' ');
        assert!(
            !digits.is_empty() && digits.bytes().all(|v| v.is_ascii_digit()),
            "FD member size"
        );
        let size: usize = digits
            .parse()
            .unwrap_or_else(|_| panic!("FD member size overflow"));
        at += 60;
        let end = at
            .checked_add(size)
            .unwrap_or_else(|| panic!("FD member extent"));
        let payload = data
            .get(at..end)
            .unwrap_or_else(|| panic!("truncated FD member"));
        if name == "/" {
            index_count += 1;
            assert!(index_count <= 1, "duplicate FD symbol index");
        } else {
            let expected = ["adapter.o/", "policy.o/"];
            assert_eq!(
                Some(&name),
                expected.get(members.len()),
                "FD ordered two-member inventory"
            );
            members.push(payload);
        }
        if !size.is_multiple_of(2) {
            assert_eq!(data.get(end), Some(&b'\n'), "FD archive padding");
        }
        at = end
            .checked_add(size % 2)
            .unwrap_or_else(|| panic!("FD archive padding overflow"));
    }
    assert_eq!(at, data.len());
    assert_eq!(members.len(), 2, "FD two-member inventory");
    (members[0], members[1])
}

fn hia_fd_adapter_text<'a>(data: &'a [u8], module: &str) -> &'a [u8] {
    let (size, call, public, policy) = match module {
        "fd_transfer" => (
            307,
            0x8b,
            "codex_hia_fd_transfer",
            "codex_hia_fd_transfer_policy_v1",
        ),
        "fd_sync" => (87, 0x30, "codex_hia_fd_sync", "codex_hia_fd_sync_policy_v1"),
        _ => panic!("unknown FD adapter profile"),
    };
    assert_eq!(
        data.get(..16),
        Some((b"\x7fELF\x02\x01\x01\0\0\0\0\0\0\0\0\0").as_slice())
    );
    for (at, width, expected) in [
        (16, 2, 1),
        (18, 2, 62),
        (20, 4, 1),
        (24, 8, 0),
        (32, 8, 0),
        (48, 4, 0),
        (52, 2, 64),
        (54, 2, 0),
        (56, 2, 0),
        (58, 2, 64),
        (60, 2, 9),
        (62, 2, 8),
    ] {
        assert_eq!(hia_word(data, at, width), expected, "FD ELF header");
    }
    let table = hia_word(data, 40, 8);
    assert_eq!(
        table.checked_add(576),
        Some(data.len()),
        "FD ELF table bounds"
    );
    let mut rows = [[0usize; 10]; 9];
    let layout = [
        (0, 4),
        (4, 4),
        (8, 8),
        (16, 8),
        (24, 8),
        (32, 8),
        (40, 4),
        (44, 4),
        (48, 8),
        (56, 8),
    ];
    for (i, row) in rows.iter_mut().enumerate() {
        for (j, (offset, width)) in layout.iter().enumerate() {
            row[j] = hia_word(data, table + i * 64 + offset, *width);
        }
    }
    assert_eq!(rows[0], [0; 10], "FD null section");
    let payload = |row: [usize; 10]| {
        assert_eq!(row[3], 0, "FD section address");
        assert!(row[4] >= 64, "FD section offset");
        let end = row[4]
            .checked_add(row[5])
            .unwrap_or_else(|| panic!("FD section overflow"));
        assert!(end <= table, "FD section outside payload");
        data.get(row[4]..end)
            .unwrap_or_else(|| panic!("FD section extent"))
    };
    let name = |strings: &[u8], offset: usize, expected: &str| {
        let tail = strings
            .get(offset..)
            .unwrap_or_else(|| panic!("FD string offset"));
        let end = tail
            .iter()
            .position(|v| *v == 0)
            .unwrap_or_else(|| panic!("FD string terminator"));
        assert_eq!(&tail[..end], expected.as_bytes(), "FD name");
    };
    let names = payload(rows[8]);
    let expected_names = [
        "",
        ".text",
        ".rela.text",
        ".data",
        ".bss",
        ".note.GNU-stack",
        ".symtab",
        ".strtab",
        ".shstrtab",
    ];
    for (row, expected) in rows.iter().zip(expected_names) {
        name(names, row[0], expected);
    }
    let profile = |row: [usize; 10], expected: [usize; 7]| {
        assert_eq!(
            [row[1], row[2], row[5], row[6], row[7], row[8], row[9]],
            expected,
            "FD ELF section profile"
        );
        let _ = payload(row);
    };
    profile(rows[1], [1, 6, size, 0, 0, 16, 0]);
    profile(rows[2], [4, 64, 24, 6, 1, 8, 24]);
    profile(rows[3], [1, 3, 0, 0, 0, 1, 0]);
    profile(rows[4], [8, 3, 0, 0, 0, 1, 0]);
    profile(rows[5], [1, 0, 0, 0, 0, 1, 0]);
    profile(rows[6], [2, 0, 72, 7, 1, 8, 24]);
    for row in [rows[7], rows[8]] {
        assert_eq!(
            [row[1], row[2], row[6], row[7], row[8], row[9]],
            [3, 0, 0, 0, 1, 0]
        );
        let _ = payload(row);
    }
    let symbols = payload(rows[6]);
    let strings = payload(rows[7]);
    assert_eq!(&symbols[..24], &[0; 24], "FD null symbol");
    for (entry, symbol, info, visibility, section, length) in [
        (&symbols[24..48], public, 18, 0, 1, size),
        (&symbols[48..72], policy, 16, 2, 0, 0),
    ] {
        name(strings, hia_word(entry, 0, 4), symbol);
        assert_eq!(
            (entry[4], entry[5]),
            (info, visibility),
            "FD symbol binding"
        );
        assert_eq!(hia_word(entry, 6, 2), section, "FD symbol section");
        assert_eq!(hia_word(entry, 8, 8), 0, "FD symbol value");
        assert_eq!(hia_word(entry, 16, 8), length, "FD symbol length");
    }
    let relocation = payload(rows[2]);
    assert_eq!(
        hia_word(relocation, 0, 8),
        call,
        "FD call relocation offset"
    );
    assert_eq!(
        hia_word(relocation, 8, 8),
        (2usize << 32) | 4,
        "FD one policy relocation"
    );
    assert_eq!(
        &relocation[16..24],
        &(-4i64).to_le_bytes(),
        "FD relocation addend"
    );
    let text = payload(rows[1]);
    assert_eq!(
        &text[call - 1..call + 4],
        b"\xe8\0\0\0\0",
        "FD policy call instruction"
    );
    text
}
