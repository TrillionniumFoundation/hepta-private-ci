// Preserve complete DWARF while reducing the private fixture's repeated full-file
// release digest cost. This link option never applies to a production binary.
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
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
}
