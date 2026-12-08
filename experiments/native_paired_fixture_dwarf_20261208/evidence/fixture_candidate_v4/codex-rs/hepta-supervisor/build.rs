// Preserve complete DWARF while reducing the private fixture's repeated full-file
// release digest cost. This link option never applies to a production binary.
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-debug-sections=zlib"
        );
        // LLD normalizes compressed-section alignment. Keep aranges uncompressed
        // so its original 16-byte DWARF alignment is preserved as well as its bytes.
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-sections=.debug_aranges=none"
        );
    }
}
