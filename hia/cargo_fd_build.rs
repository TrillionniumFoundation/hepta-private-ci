// Explicit platform FD profile. It cannot admit an import into a pure HIA object.
include!("cargo_fd_elf.rs");
include!("cargo_native_fd_link_receipt.rs");
include!("cargo_native_elf_shared_fd.rs");

const HIA_FD_INPUTS: &[(&str, &str)] = &[
    ("fd_build_driver_sha256", "fd_build.py"),
    ("fd_archive_helper_sha256", "fd_archive.py"),
    ("fd_cargo_helper_sha256", "cargo_fd_build.rs"),
    ("fd_elf_helper_sha256", "cargo_fd_elf.rs"),
    ("fd_adapter_source_sha256", "fd_transfer_syscalls.S"),
    ("fd_contract_sha256", "fd_transfer.contract.json"),
    ("fd_provenance_sha256", "fd_transfer.provenance.json"),
];
const HIA_FD_FIELDS: &[&str] = &[
    "module",
    "target",
    "mode",
    "revision",
    "profile",
    "symbol",
    "policy_symbol",
    "policy_object",
    "adapter_object",
    "archive",
    "policy_member",
    "adapter_member",
    "source_sha256",
    "toolchain_lock_sha256",
    "build_driver_sha256",
    "cargo_helper_sha256",
    "fd_build_driver_sha256",
    "fd_archive_helper_sha256",
    "fd_cargo_helper_sha256",
    "fd_elf_helper_sha256",
    "fd_adapter_source_sha256",
    "fd_contract_sha256",
    "fd_provenance_sha256",
    "policy_object_sha256",
    "policy_text_sha256",
    "adapter_object_sha256",
    "adapter_text_sha256",
    "archive_sha256",
    "compiler_sha256",
    "build_report_sha256",
];

fn hia_link_fd(root: &std::path::Path, dir: &std::path::Path, module: &str) {
    let raw = hia_read(&dir.join(format!("{module}.link")));
    let link = hia_parse_link(&raw, "codex.hia.fd-static-link", HIA_FD_FIELDS);
    let mode = link.mode;
    let get = |key| link.value(key);
    let symbol = format!("codex_hia_{module}");
    let policy = format!("{symbol}_policy_v1");
    let profile = format!("inherited-{}-v1", module.replace('_', "-"));
    for (key, expected) in [
        ("module", module),
        ("target", "x86_64-unknown-linux-gnu"),
        ("mode", mode),
        ("profile", profile.as_str()),
        ("symbol", symbol.as_str()),
        ("policy_symbol", policy.as_str()),
        ("policy_object", &format!("{module}.namespaced.o")),
        ("adapter_object", &format!("{module}.adapter.o")),
        ("archive", &format!("lib{symbol}.a")),
        ("policy_member", "policy.o"),
        ("adapter_member", "adapter.o"),
    ] {
        assert_eq!(get(key), expected, "FD fixed profile {key}");
    }
    let lock = hia_checked(&root.join("toolchain.json"), get("toolchain_lock_sha256"));
    let lock = std::str::from_utf8(&lock).unwrap_or_else(|_| panic!("FD toolchain JSON"));
    for (key, value) in [
        ("revision", get("revision")),
        ("target", get("target")),
        ("bootstrap_sha256", get("compiler_sha256")),
        (format!("{module}_profile").as_str(), get("profile")),
    ] {
        assert_eq!(
            hia_json_field(lock, key),
            format!("\"{value}\""),
            "FD locked field {key}"
        );
    }
    hia_checked(&root.join(format!("{module}.hepta")), get("source_sha256"));
    hia_checked(&root.join("build.py"), get("build_driver_sha256"));
    hia_checked(&root.join("cargo_build.rs"), get("cargo_helper_sha256"));
    for (key, file) in HIA_FD_INPUTS {
        hia_checked(&root.join(file.replace("fd_transfer", module)), get(key));
    }
    let report = hia_checked(&dir.join("build.json"), get("build_report_sha256"));
    let report = std::str::from_utf8(&report).unwrap_or_else(|_| panic!("FD build JSON"));
    for (key, expected) in [
        ("status", "\"built\""),
        ("build_mode", &format!("\"{mode}\"")),
        ("compiler_fixed_point", "true"),
    ] {
        assert_eq!(
            hia_json_field(report, key),
            expected,
            "FD build admission {key}"
        );
    }
    for key in [
        "toolchain_lock_sha256",
        "build_driver_sha256",
        "cargo_helper_sha256",
        "compiler_sha256",
    ] {
        assert_eq!(
            hia_json_field(report, key),
            format!("\"{}\"", get(key)),
            "FD build identity"
        );
    }
    for (key, file) in HIA_FD_INPUTS {
        let report_key = if module == "fd_sync" && file.starts_with("fd_transfer") {
            key.replacen("fd_", "fd_sync_", 1)
        } else {
            (*key).to_owned()
        };
        assert_eq!(
            hia_json_field(report, &report_key),
            format!("\"{}\"", get(key)),
            "FD profile identity"
        );
    }
    hia_admit_producer(root, dir, report, mode, get("compiler_sha256"));
    for stage in ["B1", "B2", "B3"] {
        hia_checked(
            &dir.join("bootstrap").join(format!("{stage}.image.bin")),
            get("compiler_sha256"),
        );
    }
    let policy = hia_checked(&dir.join(get("policy_object")), get("policy_object_sha256"));
    assert_eq!(
        hia_sha256(hia_object_text(&policy, get("policy_symbol"))),
        get("policy_text_sha256")
    );
    let adapter = hia_checked(
        &dir.join(get("adapter_object")),
        get("adapter_object_sha256"),
    );
    assert_eq!(
        hia_sha256(hia_fd_adapter_text(&adapter, module)),
        get("adapter_text_sha256")
    );
    let archive = hia_checked(&dir.join(get("archive")), get("archive_sha256"));
    let (captured_adapter, captured_policy) = hia_fd_members(&archive);
    assert_eq!(captured_adapter, adapter, "FD archive adapter identity");
    assert_eq!(captured_policy, policy, "FD archive policy identity");
    hia_admit_archive(
        root,
        dir,
        report,
        &link,
        &[
            ("adapter.o", adapter.as_slice()),
            ("policy.o", policy.as_slice()),
        ],
        &archive,
    );
    hia_admit_elf_naming(root, dir, report, &link, &policy, get("policy_symbol"));
    hia_admit_elf_shared_fd(root, dir, report, &link, &policy, &adapter, &archive);
    hia_admit_fd_link_receipt(root, dir, report, &link, &raw);
    let out = std::path::PathBuf::from(
        std::env::var_os("OUT_DIR").unwrap_or_else(|| panic!("FD Cargo output")),
    );
    std::fs::create_dir_all(&out).unwrap_or_else(|_| panic!("FD create staging directory"));
    let staged = out.join(get("archive"));
    std::fs::write(&staged, &archive).unwrap_or_else(|_| panic!("FD stage checked archive"));
    assert_eq!(
        std::fs::read(&staged).unwrap_or_else(|_| panic!("FD read staged archive")),
        archive
    );
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static={symbol}");
}

/// Link the separately inventoried inherited-descriptor platform component.
pub fn link_native_fd(module: &str) {
    if std::env::var_os("CARGO_FEATURE_HIA_NATIVE").is_none() {
        return;
    }
    let feature = match module {
        "fd_transfer" => "CARGO_FEATURE_FD_TRANSFER",
        "fd_sync" => "CARGO_FEATURE_FD_SYNC",
        _ => panic!("unknown FD platform component"),
    };
    assert!(
        std::env::var_os(feature).is_some(),
        "FD linking requires its explicit module feature"
    );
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
            "unsupported FD target {key}"
        );
    }
    println!("cargo:rerun-if-env-changed=CODEX_HIA_NATIVE_LIB_DIR");
    let dir = std::path::PathBuf::from(
        std::env::var_os("CODEX_HIA_NATIVE_LIB_DIR")
            .unwrap_or_else(|| panic!("FD feature requires CODEX_HIA_NATIVE_LIB_DIR")),
    );
    let root = hia_declared_source_root().unwrap_or_else(|| {
        let manifest = std::path::PathBuf::from(
            std::env::var_os("CARGO_MANIFEST_DIR")
                .unwrap_or_else(|| panic!("FD Cargo manifest directory")),
        );
        manifest
            .ancestors()
            .find(|path| path.join("hia/toolchain.json").is_file())
            .unwrap_or_else(|| panic!("FD source root"))
            .join("hia")
    });
    hia_link_fd(&root, &dir, module);
}
