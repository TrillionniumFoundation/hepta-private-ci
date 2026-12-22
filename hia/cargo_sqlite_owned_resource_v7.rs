// The optional v7 feature admits a real source package before static linking.
// The build owner supplies its location; it cannot masquerade as the old v6 pin.
fn link_sqlite_owned_resource_v7() {
    use std::path::PathBuf;

    const VARIABLE: &str = "HIA_SQLITE_OWNED_RESOURCE_V7_PACKAGE";
    println!("cargo:rerun-if-env-changed={VARIABLE}");
    let target = std::env::var("TARGET").unwrap_or_else(|_| panic!("Cargo target"));
    let host = std::env::var("HOST").unwrap_or_else(|_| panic!("Cargo host"));
    assert_eq!(
        target, "x86_64-unknown-linux-gnu",
        "v7 target is not qualified"
    );
    assert_eq!(host, target, "v7 cross compilation is not qualified");
    let package = PathBuf::from(std::env::var_os(VARIABLE).unwrap_or_else(|| panic!(
        "sqlite-owned-resource-v7 requires an actual source-built HIA_SQLITE_OWNED_RESOURCE_V7_PACKAGE"
    )));
    assert!(package.is_absolute(), "v7 package path must be absolute");
    assert_eq!(
        package
            .canonicalize()
            .unwrap_or_else(|_| panic!("v7 package directory")),
        package
    );
    let manifest = PathBuf::from(
        std::env::var_os("CARGO_MANIFEST_DIR").unwrap_or_else(|| panic!("Cargo manifest")),
    );
    let root = manifest
        .join("../../..")
        .canonicalize()
        .unwrap_or_else(|_| panic!("repository root"));
    let hia = root.join("hia");
    let output =
        PathBuf::from(std::env::var_os("OUT_DIR").unwrap_or_else(|| panic!("Cargo output")));
    let output = output
        .canonicalize()
        .unwrap_or_else(|_| panic!("canonical Cargo output"));
    for path in [
        hia.clone(),
        root.join("codex-rs/Cargo.lock"),
        package.clone(),
    ] {
        let path = path
            .to_str()
            .unwrap_or_else(|| panic!("UTF-8 v7 build input"));
        assert!(
            !path.contains(['\n', '\r']),
            "invalid v7 build input spelling"
        );
        println!("cargo:rerun-if-changed={path}");
    }
    let result = std::process::Command::new("python3")
        .arg("-I")
        .arg("-B")
        .arg(hia.join("sqlite_owned_resource_v7_package.py"))
        .arg("--package")
        .arg(&package)
        .arg("--repository")
        .arg(&root)
        .arg("--output")
        .arg(&output)
        .arg("--target")
        .arg(&target)
        .output()
        .unwrap_or_else(|_| panic!("run v7 package admission"));
    assert!(
        result.status.success(),
        "v7 package admission failed: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    let text = std::str::from_utf8(&result.stdout)
        .unwrap_or_else(|_| panic!("v7 admission protocol is UTF-8"));
    let rows: Vec<_> = text.lines().collect();
    assert_eq!(rows.len(), 3, "v7 admission protocol record count");
    assert_eq!(
        rows[0],
        "codex.hia.sqlite-owned-resource-cargo-admission.v7"
    );
    let directory = PathBuf::from(rows[1]);
    assert_eq!(
        directory
            .canonicalize()
            .unwrap_or_else(|_| panic!("admitted Cargo directory")),
        directory
    );
    assert_eq!(
        directory.parent(),
        Some(output.as_path()),
        "v7 output escaped Cargo directory"
    );
    hia_checked(&directory.join("libhepta_sqlite_owned_v7.a"), rows[2]);
    println!("cargo:rustc-link-search=native={}", directory.display());
    println!("cargo:rustc-link-lib=static=hepta_sqlite_owned_v7");
    for system in ["pthread", "dl", "m"] {
        println!("cargo:rustc-link-lib={system}");
    }
}
