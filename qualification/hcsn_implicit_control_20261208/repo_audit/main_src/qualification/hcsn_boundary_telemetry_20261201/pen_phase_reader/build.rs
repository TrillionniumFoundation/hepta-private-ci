use std::env;
use std::path::PathBuf;
use std::process::Command;

fn main() {
    println!("cargo:rerun-if-env-changed=HEPTA_LIBTORCH");
    println!("cargo:rerun-if-env-changed=HEPTA_TORCH_CXX11_ABI");
    println!("cargo:rerun-if-env-changed=CXX");
    println!("cargo:rerun-if-changed=src/aten.cpp");
    if env::var_os("CARGO_FEATURE_ATEN").is_none() {
        return;
    }
    let root = PathBuf::from(
        env::var_os("HEPTA_LIBTORCH")
            .expect("set HEPTA_LIBTORCH to the verified libtorch directory"),
    );
    let abi = env::var("HEPTA_TORCH_CXX11_ABI")
        .expect("set HEPTA_TORCH_CXX11_ABI to 0 or 1 as built by libtorch");
    assert!(abi == "0" || abi == "1");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let object = out.join("aten.o");
    let compiler = env::var_os("CXX").unwrap_or_else(|| "c++".into());
    assert!(Command::new(compiler)
        .args(["-std=c++17", "-O2", "-fPIC", "-c", "src/aten.cpp", "-o"])
        .arg(&object)
        .arg("-I")
        .arg(root.join("include"))
        .arg(format!("-D_GLIBCXX_USE_CXX11_ABI={abi}"))
        .status()
        .expect("C++ compiler")
        .success());
    assert!(Command::new("ar")
        .args(["crs"])
        .arg(out.join("libpen_aten.a"))
        .arg(&object)
        .status()
        .expect("ar")
        .success());
    println!("cargo:rustc-link-search=native={}", out.display());
    println!(
        "cargo:rustc-link-search=native={}",
        root.join("lib").display()
    );
    println!("cargo:rustc-link-lib=static=pen_aten");
    for name in ["torch_cpu", "c10", "stdc++"] {
        println!("cargo:rustc-link-lib=dylib={name}");
    }
}
