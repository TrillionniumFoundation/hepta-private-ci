fn main() {
    println!("cargo::rerun-if-changed=build.rs");
    if std::env::var("CARGO_CFG_TARGET_ENV").as_deref() == Ok("msvc") {
        // TLS dependencies can bring in CNG even though the filesystem helper
        // does not use it. Loading it at process startup breaks restricted tokens.
        println!("cargo::rustc-link-arg-bin=codex-fs-helper=/DELAYLOAD:bcrypt.dll");
        println!("cargo::rustc-link-arg-bin=codex-fs-helper=delayimp.lib");
    }
}
