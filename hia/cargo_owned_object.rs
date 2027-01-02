// Read-only admission for the explicitly selected Gaussian allocator object.
// This is not a relaxation of cargo_build.rs's closed six-section profile.

fn word(data: &[u8], at: usize, width: usize) -> usize {
    let end = at
        .checked_add(width)
        .unwrap_or_else(|| panic!("ELF word overflow"));
    let bytes = data
        .get(at..end)
        .unwrap_or_else(|| panic!("truncated ELF word"));
    let mut value = 0_u64;
    for (index, byte) in bytes.iter().enumerate() {
        value |= u64::from(*byte) << (8 * index);
    }
    usize::try_from(value).unwrap_or_else(|_| panic!("ELF value exceeds address width"))
}

fn string_at(strings: &[u8], offset: usize) -> &[u8] {
    let tail = strings
        .get(offset..)
        .unwrap_or_else(|| panic!("ELF string offset"));
    let end = tail
        .iter()
        .position(|byte| *byte == 0)
        .unwrap_or_else(|| panic!("ELF string terminator"));
    &tail[..end]
}

/// Return the admitted text only after checking every section, symbol and relocation.
pub(crate) fn text<'a>(data: &'a [u8], symbol: &str) -> &'a [u8] {
    assert!(matches!(
        symbol,
        "codex_hia_gaussian_pairwise_frame" | "codex_hia_gaussian_pairwise_forecast"
    ));
    assert!(
        data.len() >= 64
            && data[..16] == *b"\x7fELF\x02\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00"
    );
    for (offset, width, expected) in [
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
        (60, 2, 7),
    ] {
        assert_eq!(word(data, offset, width), expected, "allocator ELF header");
    }
    let table = word(data, 40, 8);
    let names = word(data, 62, 2);
    assert!((1..7).contains(&names) && table.is_multiple_of(8));
    assert_eq!(
        table.checked_add(7 * 64),
        Some(data.len()),
        "allocator section table"
    );
    let mut sections = Vec::with_capacity(7);
    for index in 0..7 {
        let at = table + index * 64;
        sections.push([
            word(data, at, 4),
            word(data, at + 4, 4),
            word(data, at + 8, 8),
            word(data, at + 16, 8),
            word(data, at + 24, 8),
            word(data, at + 32, 8),
            word(data, at + 40, 4),
            word(data, at + 44, 4),
            word(data, at + 48, 8),
            word(data, at + 56, 8),
        ]);
    }
    assert_eq!(sections[0], [0; 10], "allocator null section");
    let mut occupied = Vec::new();
    for row in &sections[1..] {
        let end = row[4]
            .checked_add(row[5])
            .unwrap_or_else(|| panic!("ELF section overflow"));
        assert!(
            row[3] == 0 && row[4] >= 64 && end <= table,
            "allocator section bounds"
        );
        if row[5] != 0 {
            occupied.push((row[4], end));
        }
    }
    occupied.sort_unstable();
    assert!(
        occupied.windows(2).all(|pair| pair[0].1 <= pair[1].0),
        "overlapping ELF sections"
    );
    let payload = |row: &[usize; 10]| &data[row[4]..row[4] + row[5]];
    let names_data = payload(&sections[names]);
    let mut inventory = std::collections::BTreeMap::new();
    for (index, row) in sections.iter().enumerate() {
        assert!(
            inventory
                .insert(string_at(names_data, row[0]), (index, row))
                .is_none(),
            "duplicate ELF section"
        );
    }
    let expected: std::collections::BTreeSet<&[u8]> = [
        b"".as_slice(),
        b".text",
        b".rela.text",
        b".symtab",
        b".strtab",
        b".shstrtab",
        b".note.GNU-stack",
    ]
    .into_iter()
    .collect();
    assert_eq!(
        inventory
            .keys()
            .copied()
            .collect::<std::collections::BTreeSet<_>>(),
        expected
    );
    let get = |name: &[u8]| {
        *inventory
            .get(name)
            .unwrap_or_else(|| panic!("required ELF section"))
    };
    let (text_index, text) = get(b".text");
    let (symbol_index, symbols) = get(b".symtab");
    let (string_index, strings) = get(b".strtab");
    let (name_index, name_row) = get(b".shstrtab");
    let (_, stack) = get(b".note.GNU-stack");
    let (_, rela) = get(b".rela.text");
    assert_eq!(get(b"").0, 0);
    assert_eq!(name_index, names);
    assert_eq!(
        [
            text[1], text[2], text[4], text[6], text[7], text[8], text[9]
        ],
        [1, 6, 64, 0, 0, 16, 0]
    );
    assert!(text[5] > 0);
    assert_eq!(
        [
            symbols[1], symbols[2], symbols[5], symbols[6], symbols[7], symbols[8], symbols[9]
        ],
        [2, 0, 120, string_index, 2, 8, 24]
    );
    for row in [strings, name_row] {
        assert_eq!(
            [row[1], row[2], row[6], row[7], row[8], row[9]],
            [3, 0, 0, 0, 1, 0]
        );
    }
    assert_eq!(
        [
            stack[1], stack[2], stack[5], stack[6], stack[7], stack[8], stack[9]
        ],
        [1, 0, 0, 0, 0, 1, 0]
    );
    assert_eq!(
        [rela[1], rela[6], rela[7], rela[8], rela[9]],
        [4, symbol_index, text_index, 8, 24]
    );
    assert!(
        matches!(rela[2], 0 | 0x40) && (24..=12000 * 24).contains(&rela[5]) && rela[5] % 24 == 0
    );
    let strings_data = payload(strings);
    let declared: Vec<_> = strings_data.split(|byte| *byte == 0).collect();
    assert!(declared.len() == 5 && declared[0].is_empty() && declared[4].is_empty());
    assert_eq!(
        declared[1..4]
            .iter()
            .copied()
            .collect::<std::collections::BTreeSet<_>>(),
        [symbol.as_bytes(), b"calloc", b"free"]
            .into_iter()
            .collect()
    );
    let symbol_rows: Vec<_> = (0..5)
        .map(|index| {
            let at = symbols[4] + index * 24;
            [
                word(data, at, 4),
                word(data, at + 4, 1),
                word(data, at + 5, 1),
                word(data, at + 6, 2),
                word(data, at + 8, 8),
                word(data, at + 16, 8),
            ]
        })
        .collect();
    assert_eq!(symbol_rows[0], [0; 6]);
    assert_eq!(symbol_rows[1], [0, 3, 0, text_index, 0, 0]);
    let mut imports = std::collections::BTreeMap::new();
    let mut exports = 0;
    for (index, item) in symbol_rows.iter().enumerate().skip(2) {
        let name = string_at(strings_data, item[0]);
        assert!(
            item[1] == 18 && item[2] == 0,
            "allocator symbol binding/type/visibility"
        );
        if name == symbol.as_bytes() {
            assert!(item[3] == text_index && item[4] == 0 && (1..=text[5]).contains(&item[5]));
            exports += 1;
        } else {
            assert!(
                name == b"calloc" || name == b"free",
                "unexpected allocator import"
            );
            assert_eq!(&item[3..], &[0, 0, 0]);
            assert!(
                !imports.values().any(|old| *old == name),
                "duplicate allocator import"
            );
            imports.insert(index, name);
        }
    }
    assert_eq!(exports, 1);
    assert_eq!(
        imports
            .values()
            .copied()
            .collect::<std::collections::BTreeSet<_>>(),
        [b"calloc".as_slice(), b"free"].into_iter().collect()
    );
    let text_data = payload(text);
    let mut previous_end = 3;
    for at in (rela[4]..rela[4] + rela[5]).step_by(24) {
        let offset = word(data, at, 8);
        let info = word(data, at + 8, 8);
        assert!(
            offset > previous_end
                && offset >= 1
                && offset
                    .checked_add(4)
                    .is_some_and(|end| end <= text_data.len())
        );
        assert!(
            info & 0xffffffff == 4 && imports.contains_key(&(info >> 32)),
            "allocator relocation target/type"
        );
        assert_eq!(
            &data[at + 16..at + 24],
            &(-4_i64).to_le_bytes(),
            "allocator relocation addend"
        );
        assert_eq!(
            text_data[offset - 1],
            0xe8,
            "allocator relocation must be CALL rel32"
        );
        assert_eq!(&text_data[offset..offset + 4], &[0; 4]);
        previous_end = offset + 4;
    }
    text_data
}
