// Only the explicit v6 feature admits and pins this original source package.
fn admit_sqlite_durable_session_v6() {
    use std::path::PathBuf;

    const VARIABLE: &str = "HIA_SQLITE_DURABLE_SESSION_V6_PACKAGE";
    const PIN: &str = "HIA_SQLITE_DURABLE_SESSION_BRIDGE_SHA256";
    println!("cargo:rerun-if-env-changed={VARIABLE}");
    println!("cargo:rerun-if-env-changed={PIN}");
    let target = std::env::var("TARGET").unwrap_or_else(|_| panic!("Cargo target"));
    let host = std::env::var("HOST").unwrap_or_else(|_| panic!("Cargo host"));
    assert_eq!(
        target, "x86_64-unknown-linux-gnu",
        "v6 target is not qualified"
    );
    assert_eq!(host, target, "v6 cross compilation is not qualified");
    let package = PathBuf::from(std::env::var_os(VARIABLE).unwrap_or_else(|| {
        panic!("sqlite-error-capture requires an actual source-built HIA_SQLITE_DURABLE_SESSION_V6_PACKAGE")
    }));
    assert!(package.is_absolute(), "v6 package path must be absolute");
    assert_eq!(
        package
            .canonicalize()
            .unwrap_or_else(|_| panic!("v6 package directory")),
        package,
        "v6 package path must be canonical"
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
        let text = path
            .to_str()
            .unwrap_or_else(|| panic!("UTF-8 v6 build input"));
        assert!(
            !text.contains(['\n', '\r']),
            "invalid v6 build input spelling"
        );
        println!("cargo:rerun-if-changed={text}");
    }
    let result = std::process::Command::new("python3")
        .arg("-I")
        .arg("-B")
        .arg(hia.join("sqlite_durable_session_v6_package.py"))
        .arg("--package")
        .arg(&package)
        .arg("--repository")
        .arg(&root)
        .arg("--output")
        .arg(&output)
        .arg("--target")
        .arg(&target)
        .output()
        .unwrap_or_else(|_| panic!("run v6 package admission"));
    assert!(
        result.status.success(),
        "v6 package admission failed: {}",
        String::from_utf8_lossy(&result.stderr)
    );
    let text = std::str::from_utf8(&result.stdout)
        .unwrap_or_else(|_| panic!("v6 admission protocol is UTF-8"));
    let rows: Vec<_> = text.lines().collect();
    assert_eq!(rows.len(), 3, "v6 admission protocol record count");
    assert_eq!(
        rows[0],
        "codex.hia.sqlite-durable-session-cargo-admission.v6"
    );
    let bridge = PathBuf::from(rows[1]);
    assert_eq!(
        bridge,
        package.join("pic/artifacts/libhepta_sqlite_durable_session.so"),
        "v6 bridge path escaped its admitted package"
    );
    assert_eq!(
        bridge
            .canonicalize()
            .unwrap_or_else(|_| panic!("canonical v6 bridge")),
        bridge
    );
    hia_checked(&bridge, rows[2]);
    if let Some(inherited) = std::env::var_os(PIN) {
        assert_eq!(
            inherited.to_str(),
            Some(rows[2]),
            "inherited v6 pin differs from admitted source package"
        );
    }
    println!("cargo:rustc-env={PIN}={}", rows[2]);
}
