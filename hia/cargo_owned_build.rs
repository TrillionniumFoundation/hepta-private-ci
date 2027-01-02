// Included in a separate build-script module after the unchanged cargo_build.rs.
// Only this named profile may link the closed calloc/free ET_REL object.
use super::*;

mod owned_object {
    include!("cargo_owned_object.rs");
}

const OWNED_PROFILE: &str = "libc-calloc-free-v1";
const OWNED_FIELDS: &[&str] = &[
    "allocator_profile",
    "owned_build_helper_sha256",
    "owned_cargo_helper_sha256",
    "owned_object_helper_sha256",
];

/// Validate the new lock, fixed-point build and bounded allocator object, then
/// link its captured archive. This does not authorize a business observation.
pub fn link_owned_native(module: &str) {
    let feature = match module {
        "gaussian_pairwise_frame" => "CARGO_FEATURE_GAUSSIAN_PAIRWISE_FRAME",
        "gaussian_pairwise_forecast" => "CARGO_FEATURE_GAUSSIAN_PAIRWISE_FORECAST",
        _ => panic!("allocator module scope"),
    };
    assert!(std::env::var_os(feature).is_some());
    assert!(std::env::var_os("CARGO_FEATURE_HIA_NATIVE").is_some());
    for (key, value) in [
        ("CARGO_CFG_TARGET_OS", "linux"),
        ("CARGO_CFG_TARGET_ARCH", "x86_64"),
        ("CARGO_CFG_TARGET_ENV", "gnu"),
        ("CARGO_CFG_TARGET_POINTER_WIDTH", "64"),
        ("CARGO_CFG_TARGET_ENDIAN", "little"),
    ] {
        assert_eq!(
            std::env::var(key).as_deref(),
            Ok(value),
            "unsupported allocator target {key}"
        );
    }
    println!("cargo:rerun-if-env-changed=CODEX_HIA_NATIVE_LIB_DIR");
    let dir = std::path::PathBuf::from(
        std::env::var_os("CODEX_HIA_NATIVE_LIB_DIR")
            .unwrap_or_else(|| panic!("allocator feature requires CODEX_HIA_NATIVE_LIB_DIR")),
    );
    let root = hia_declared_source_root().unwrap_or_else(|| {
        let manifest = std::path::PathBuf::from(
            std::env::var_os("CARGO_MANIFEST_DIR")
                .unwrap_or_else(|| panic!("Cargo manifest directory")),
        );
        manifest
            .ancestors()
            .find(|path| path.join("hia/toolchain.json").is_file())
            .unwrap_or_else(|| panic!("HIA source root"))
            .join("hia")
    });
    let receipt_bytes = hia_read(&dir.join(format!("{module}.owned.link")));
    assert!(
        receipt_bytes.starts_with(b"codex.hia.owned-static-link.v1\n"),
        "exact allocator receipt version"
    );
    let fields: Vec<_> = HIA_LINK_FIELDS
        .iter()
        .chain(OWNED_FIELDS)
        .copied()
        .collect();
    let link = hia_parse_link(&receipt_bytes, "codex.hia.owned-static-link", &fields);
    let get = |key| link.value(key);
    let symbol = format!("codex_hia_{module}");
    let object_name = format!("{module}.namespaced.o");
    let archive_name = format!("lib{symbol}.a");
    for (key, expected) in [
        ("module", module),
        ("mode", "native-selfhost"),
        ("target", "x86_64-unknown-linux-gnu"),
        ("symbol", &symbol),
        ("object", &object_name),
        ("archive", &archive_name),
        ("archive_member", "hia.o"),
        ("allocator_profile", OWNED_PROFILE),
    ] {
        assert_eq!(get(key), expected, "allocator receipt {key}");
    }
    let lock = hia_checked(&root.join("toolchain.json"), get("toolchain_lock_sha256"));
    let lock = std::str::from_utf8(&lock).unwrap_or_else(|_| panic!("toolchain JSON UTF8"));
    for (key, expected) in [
        ("revision", get("revision")),
        ("target", get("target")),
        ("bootstrap_sha256", get("compiler_sha256")),
        ("gaussian_pairwise_allocator_profile", OWNED_PROFILE),
    ] {
        assert_eq!(
            hia_json_field(lock, key),
            format!("\"{expected}\""),
            "allocator lock {key}"
        );
    }
    hia_checked(&root.join(format!("{module}.hepta")), get("source_sha256"));
    for (path, field) in [
        ("build.py", "build_driver_sha256"),
        ("cargo_build.rs", "cargo_helper_sha256"),
        ("owned_allocator_backend.py", "owned_build_helper_sha256"),
        ("cargo_owned_build.rs", "owned_cargo_helper_sha256"),
        ("cargo_owned_object.rs", "owned_object_helper_sha256"),
    ] {
        hia_checked(&root.join(path), get(field));
    }
    let report = hia_checked(&dir.join("build.json"), get("build_report_sha256"));
    let report = std::str::from_utf8(&report).unwrap_or_else(|_| panic!("build JSON UTF8"));
    for (key, expected) in [
        ("schema", "\"codex.hia.native-build.v1\""),
        ("status", "\"built\""),
        ("build_mode", "\"native-selfhost\""),
        ("compiler_fixed_point", "true"),
        (
            "gaussian_pairwise_allocator_profile",
            "\"libc-calloc-free-v1\"",
        ),
    ] {
        assert_eq!(
            hia_json_field(report, key),
            expected,
            "allocator build {key}"
        );
    }
    for key in [
        "toolchain_lock_sha256",
        "build_driver_sha256",
        "cargo_helper_sha256",
        "compiler_sha256",
        "owned_build_helper_sha256",
        "owned_cargo_helper_sha256",
        "owned_object_helper_sha256",
    ] {
        assert_eq!(
            hia_json_field(report, key),
            format!("\"{}\"", get(key)),
            "build/receipt disagreement"
        );
    }
    hia_admit_producer(&root, &dir, report, link.mode, get("compiler_sha256"));
    for generation in ["B1", "B2", "B3"] {
        hia_checked(
            &dir.join("bootstrap")
                .join(format!("{generation}.image.bin")),
            get("compiler_sha256"),
        );
    }
    let object = hia_checked(&dir.join(&object_name), get("object_sha256"));
    assert_eq!(
        hia_sha256(owned_object::text(&object, &symbol)),
        get("text_sha256")
    );
    let archive = hia_checked(&dir.join(&archive_name), get("archive_sha256"));
    assert_eq!(
        hia_archive_member(&archive),
        object,
        "owned archive/object disagreement"
    );
    hia_admit_archive(
        &root,
        &dir,
        report,
        &link,
        &[("hia.o", object.as_slice())],
        &archive,
    );
    hia_admit_elf_naming(&root, &dir, report, &link, &object, &symbol);
    hia_admit_elf_shared(&root, &dir, report, &link, &object, &archive, &symbol);
    assert!(
        !hia_link_receipt_selected(report),
        "owned v1 has its own canonical receipt"
    );
    hia_admit_link_receipt(&root, &dir, report, &link, &receipt_bytes);
    let out = std::path::PathBuf::from(
        std::env::var_os("OUT_DIR").unwrap_or_else(|| panic!("Cargo output directory")),
    );
    std::fs::create_dir_all(&out).unwrap_or_else(|_| panic!("create Cargo output directory"));
    let staged = out.join(&archive_name);
    std::fs::write(&staged, &archive).unwrap_or_else(|_| panic!("stage checked allocator archive"));
    assert_eq!(
        std::fs::read(&staged).unwrap_or_else(|_| panic!("read staged allocator archive")),
        archive
    );
    if module == "gaussian_pairwise_forecast" {
        println!(
            "cargo:rustc-env=CODEX_HIA_GAUSSIAN_PAIRWISE_FORECAST_ARCHIVE_SHA256={}",
            get("archive_sha256")
        );
    }
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static={symbol}");
    println!("cargo:rustc-link-lib=dylib=c");
}
