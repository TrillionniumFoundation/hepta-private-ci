// Only the controlled pair fixture omits unrelated dependency DWARF. Product
// binaries and libraries keep their normal profile and linker settings.
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    match std::env::var("CARGO_CFG_TARGET_OS").as_deref() {
        Ok("linux") => {
            println!("cargo:rustc-link-arg-bin=test_paired_process_fixture=-Wl,--strip-debug")
        }
        Ok("macos") => {
            println!("cargo:rustc-link-arg-bin=test_paired_process_fixture=-Wl,-S");
        }
        _ => {}
    }
}
