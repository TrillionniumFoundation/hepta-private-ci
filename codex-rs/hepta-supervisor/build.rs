fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("linux") {
        // Keep DWARF for the private fixture without requiring Bazel's pinned
        // linker. Some Cargo hosts only support whole-debug-section compression.
        println!(
            "cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-debug-sections=zlib"
        );
    }
}
