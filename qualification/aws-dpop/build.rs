use std::env;
use std::fs;
use std::path::PathBuf;

fn main() {
    let manifest = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap());
    let source = manifest.join("../../codex-rs/third_party/aws-config-1.12.0/src/login/dpop.rs");
    println!("cargo:rerun-if-changed={}", source.display());
    let original = fs::read_to_string(&source).expect("read the actual AWS 1.12 DPoP source");
    // The product's port/provider suite uses the entire provider crate. It stays
    // registered there. This isolated oracle retains the complete production
    // module and its five local tests, and adds the four original interop cases.
    let product_port_suite =
        "#[cfg(test)]\n#[path = \"dpop_port_tests.rs\"]\nmod port_tests;\n";
    assert_eq!(
        original.matches(product_port_suite).count(),
        1,
        "the independently registered product port suite changed"
    );
    let borrowed = original.replacen(product_port_suite, "", 1);
    let output = PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("current_dpop.rs");
    fs::write(output, borrowed).expect("write the source-bound DPoP test module");
}
