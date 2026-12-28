// Preserve complete DWARF while reducing the private fixture's repeated full-file
// release digest cost. This link option never applies to a production binary.
fn main() -> Result<(), Box<dyn std::error::Error>> {
    println!("cargo:rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        // The section-specific compression below is an LLD interface. Cargo's
        // Linux default may instead invoke GNU ld through cc (notably on ARM).
        // Select this Rust toolchain's bundled linker for this fixture only.
        let rustc = std::env::var_os("RUSTC").ok_or("Cargo did not provide RUSTC")?;
        let sysroot = std::process::Command::new(rustc)
            .args(["--print", "sysroot"])
            .output()?;
        if !sysroot.status.success() {
            return Err(format!(
                "rustc --print sysroot failed: {}",
                String::from_utf8_lossy(&sysroot.stderr)
            )
            .into());
        }
        let sysroot = String::from_utf8(sysroot.stdout)?;
        let host = std::env::var("HOST")?;
        let linker_dir = std::path::Path::new(sysroot.trim())
            .join("lib/rustlib")
            .join(host)
            .join("bin/gcc-ld");
        if !linker_dir.join("ld.lld").is_file() {
            return Err(format!(
                "the paired fixture requires this Rust toolchain's bundled LLD: {}",
                linker_dir.display()
            )
            .into());
        }
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-B{}",
            linker_dir.display()
        );
        println!("cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-fuse-ld=lld");
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-debug-sections=zlib"
        );
        // LLD normalizes compressed-section alignment. Keep the address-range section
        // uncompressed so its original 16-byte DWARF alignment and bytes are preserved.
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-sections=.debug_aranges=none"
        );
        // Only these eight non-ALLOC DWARF sections use level 9. Do not glob
        // .debug_*: .debug_gdb_scripts is an allocated runtime section.
        for section in [
            ".debug_abbrev",
            ".debug_info",
            ".debug_ranges",
            ".debug_str",
            ".debug_line",
            ".debug_rnglists",
            ".debug_line_str",
            ".debug_macro",
        ] {
            println!(
                "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-sections={section}=zlib:9"
            );
        }
    }
    Ok(())
}
