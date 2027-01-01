// This explicit native feature uses the exact artifact directory admitted by
// its build script. No test loads arbitrary object bytes as executable code.
#[path = "../../../../hia/cargo_owned_object.rs"]
mod admission;

fn original() -> Vec<u8> {
    let directory = std::env::var_os("CODEX_HIA_NATIVE_LIB_DIR").unwrap_or_else(|| {
        panic!("explicit native qualification requires its original artifact directory")
    });
    std::fs::read(std::path::PathBuf::from(directory).join("gaussian_pairwise_frame.namespaced.o"))
        .unwrap_or_else(|_| panic!("read exact source-built allocator object"))
}

fn section(data: &[u8], kind: u32) -> (usize, usize) {
    let table = u64::from_le_bytes(
        data[40..48]
            .try_into()
            .unwrap_or_else(|_| panic!("section table")),
    ) as usize;
    for index in 1..7 {
        let at = table + 64 * index;
        if u32::from_le_bytes(
            data[at + 4..at + 8]
                .try_into()
                .unwrap_or_else(|_| panic!("section type")),
        ) == kind
        {
            let offset = u64::from_le_bytes(
                data[at + 24..at + 32]
                    .try_into()
                    .unwrap_or_else(|_| panic!("section offset")),
            );
            return (
                at,
                usize::try_from(offset).unwrap_or_else(|_| panic!("section fits address width")),
            );
        }
    }
    panic!("required actual section");
}

#[test]
fn original_allocator_object_and_truncated_or_overlapping_sections() {
    let data = original();
    let symbol = "codex_hia_gaussian_pairwise_frame";
    assert!(!admission::text(&data, symbol).is_empty());
    for length in [0, 63, data.len() - 1] {
        assert!(std::panic::catch_unwind(|| admission::text(&data[..length], symbol)).is_err());
    }
    let (header, _) = section(&data, 4);
    let mut changed = data.clone();
    changed[header + 24..header + 32].copy_from_slice(&64_u64.to_le_bytes());
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
    changed = data;
    changed[header + 32..header + 40].copy_from_slice(&u64::MAX.to_le_bytes());
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
}

#[test]
fn allocator_relocations_cannot_target_other_symbols_or_writes() {
    let data = original();
    let (_, relocation) = section(&data, 4);
    let symbol = "codex_hia_gaussian_pairwise_frame";
    for info in [(2_u64 << 32) | 4, (3_u64 << 32) | 1] {
        let mut changed = data.clone();
        changed[relocation + 8..relocation + 16].copy_from_slice(&info.to_le_bytes());
        assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
    }
    let mut changed = data.clone();
    changed[relocation + 16..relocation + 24].copy_from_slice(&0_i64.to_le_bytes());
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
    let offset = u64::from_le_bytes(
        data[relocation..relocation + 8]
            .try_into()
            .expect("relocation offset"),
    ) as usize;
    changed = data.clone();
    changed[64 + offset - 1] = 0xe9;
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
    changed = data;
    changed[64 + offset] = 1;
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
}

#[test]
fn allocator_import_and_executable_stack_are_not_open_ended() {
    let data = original();
    let symbol = "codex_hia_gaussian_pairwise_frame";
    let at = data
        .windows(7)
        .position(|bytes| bytes == b"calloc\0")
        .expect("actual calloc name");
    let mut changed = data.clone();
    changed[at..at + 6].copy_from_slice(b"malloc");
    assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
    let table = u64::from_le_bytes(data[40..48].try_into().expect("section table")) as usize;
    for index in 1..7 {
        let header = table + index * 64;
        let kind = u32::from_le_bytes(
            data[header + 4..header + 8]
                .try_into()
                .expect("section type"),
        );
        let size = u64::from_le_bytes(
            data[header + 32..header + 40]
                .try_into()
                .expect("section size"),
        );
        if kind == 1 && size == 0 {
            changed = data;
            changed[header + 8..header + 16].copy_from_slice(&4_u64.to_le_bytes());
            assert!(std::panic::catch_unwind(|| admission::text(&changed, symbol)).is_err());
            return;
        }
    }
    panic!("actual stack-note section");
}
