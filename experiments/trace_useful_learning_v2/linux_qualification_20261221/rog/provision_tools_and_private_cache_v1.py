import hashlib,json,os,shutil,subprocess,tarfile,time
from pathlib import Path,PurePosixPath
BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-rog-v1")
ORIGIN_CARGO=Path.home()/".cargo"
CARGO=BASE/"cargo-home"
TOOLS=BASE/"tools"
SOURCE=BASE/"source"
INDEX="index.crates.io-1949cf8c6b5b557f"
started=time.time()
step="initial"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def write(p,value):
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("x") as f:json.dump(value,f,indent=2);f.write("\n")
def copy(src,dst):
    if src.is_symlink() or not src.is_file():raise RuntimeError("non-regular dependency input: "+str(src))
    dst.parent.mkdir(parents=True,exist_ok=True)
    with src.open("rb") as a,dst.open("xb") as b:shutil.copyfileobj(a,b)
def extract_checked(archive,expected,dest,manifest_name,allowed):
    if sha(archive)!=expected:raise RuntimeError("archive changed "+str(archive))
    with tarfile.open(archive,"r:gz") as tf:
        ms=tf.getmembers()
        if len(ms)!=len(allowed) or {m.name for m in ms}!=set(allowed):raise RuntimeError("unexpected bundle paths")
        for m in ms:
            p=PurePosixPath(m.name)
            if not m.isfile() or p.is_absolute() or ".." in p.parts:raise RuntimeError("unsafe bundle")
            target=dest/p;target.parent.mkdir(parents=True,exist_ok=True)
            with tf.extractfile(m) as inp,target.open("xb") as out:shutil.copyfileobj(inp,out)
            os.chmod(target,m.mode&0o777)
    metadata=json.loads((dest/manifest_name).read_text())
    for item in metadata["items"]:
        target=dest/item["path"]
        if target.stat().st_size!=item["bytes"] or sha(target)!=item["sha256"]:raise RuntimeError("bundle member changed")
    return metadata
try:
    step="tools"
    TOOLS.mkdir()
    tools=extract_checked(BASE/"input/linux-qualification-binaries-v1.tar.gz",
        "6c03f716e63457e56bbbd13d817550c6f6f36e2f2d727c8bcad5df93b6673558",TOOLS,
        "TOOL_BUNDLE_MANIFEST.json",["bin/codex","bin/just","bin/cargo-nextest","CLI_BUILD_RECEIPT.json","TOOL_BUNDLE_MANIFEST.json"])
    if tools["source_tree"]!="ee850c3f8d29da5bac7260d9399b173acfb3f6f8":raise RuntimeError("wrong CLI tree")
    step="private-cache"
    CARGO.mkdir()
    inv=json.loads((BASE/"input/locked-dependency-inventory.json").read_text())
    observed=json.loads((BASE/"offline-cache-inventory.json").read_text())
    src_index=ORIGIN_CARGO/"registry/index"/INDEX
    dst_index=CARGO/"registry/index"/INDEX
    shutil.copytree(src_index/".cache",dst_index/".cache",ignore=lambda d,n: [x for x in n if Path(d).parts[-2:]==("se","rd") and x in {"serde","serde_core","serde_derive"}])
    copy(src_index/"config.json",dst_index/"config.json")
    registry=[]
    for row in observed["registry_packages"]:
        if not row["matching_archives"]:continue
        source=Path(row["matching_archives"][0]["path"])
        target=CARGO/"registry/cache"/INDEX/source.name
        copy(source,target)
        if sha(target)!=row["locked_checksum"]:raise RuntimeError("copied registry checksum changed")
        registry.append({"package":row["package"],"source":str(source),"sha256":sha(target)})
    selected=sorted({row["revision_present_in"][0] for row in observed["git_packages"]})
    git_copies=[]
    for s in selected:
        source=Path(s);target=CARGO/"git/db"/source.name
        shutil.copytree(source,target,ignore=shutil.ignore_patterns("hooks"))
        git_copies.append({"source":str(source),"destination":str(target),"hooks_copied":False})
    step="serde-supplement"
    allowed=["SUPPLEMENT_MANIFEST.json"]
    for name in ["serde","serde_core","serde_derive"]:
        allowed += ["registry/cache/"+INDEX+"/"+name+"-1.0.230.crate",
                    "registry/index/"+INDEX+"/.cache/se/rd/"+name]
    supplement=extract_checked(BASE/"input/locked-serde230-supplement-v1.tar.gz",
        "c07364852bdafbbdaad33981b4435301d1dc5af6bb23542bade3eec32dfb004b",CARGO,
        "SUPPLEMENT_MANIFEST.json",allowed)
    step="private-cache-verification"
    all_registry=[]
    for row in inv["registry_packages"]:
        key=row["name"]+"-"+row["version"]
        p=CARGO/"registry/cache"/INDEX/(key+".crate")
        d=sha(p)
        if d!=row["checksum"]:raise RuntimeError("locked registry mismatch: "+key)
        all_registry.append({"package":key,"bytes":p.stat().st_size,"sha256":d})
    git_rows=[]
    for row in inv["git_packages"]:
        rev=row["source"].split("#")[-1];found=[]
        for target in sorted((CARGO/"git/db").iterdir()):
            check=subprocess.run(["git","--git-dir",str(target),"cat-file","-e",rev+"^{commit}"],capture_output=True)
            if check.returncode==0:found.append(str(target))
        if not found:raise RuntimeError("private git revision missing: "+rev)
        git_rows.append({**row,"revision_present_in":found})
    index_rows=[]
    for p in sorted(dst_index.rglob("*")):
        if p.is_symlink():raise RuntimeError("index symlink not allowed")
        if p.is_file():index_rows.append({"path":p.relative_to(CARGO).as_posix(),"bytes":p.stat().st_size,"sha256":sha(p)})
    write(BASE/"PRIVATE_DEPENDENCY_CACHE_MANIFEST_V1.json",{"schema":"private_locked_dependency_cache_v1",
        "cargo_home":str(CARGO),"registry_packages":all_registry,"git_packages":git_rows,
        "git_copies":git_copies,"index_files":index_rows,"credential_or_global_config_copied":False,
        "global_cache_modified":False})
    step="toolchain-abi"
    env=os.environ.copy()
    env.update({"PATH":str(TOOLS/"bin")+":"+str(ORIGIN_CARGO/"bin")+":/usr/local/bin:/usr/bin:/bin",
        "RUSTUP_TOOLCHAIN":"1.96.0-x86_64-unknown-linux-gnu",
        "CARGO_HOME":str(CARGO),"CARGO_TARGET_DIR":str(BASE/"target-linux-rust196"),
        "CARGO_BUILD_JOBS":"2","TMPDIR":"/tmp/hrg-d01ae8c518bc-v1"})
    checks=[]
    commands=[
        [str(ORIGIN_CARGO/"bin/rustc"),"-Vv"],
        [str(ORIGIN_CARGO/"bin/cargo"),"--version"],
        [str(TOOLS/"bin/just"),"--version"],[str(TOOLS/"bin/cargo-nextest"),"--version"],
        ["/usr/bin/pkg-config","--modversion","openssl"],
        ["/usr/bin/file",str(TOOLS/"bin/codex")],
        ["/usr/bin/ldd",str(TOOLS/"bin/codex")]]
    for command in commands:
        r=subprocess.run(command,env=env,capture_output=True,text=True,timeout=30)
        checks.append({"argv":command,"exit_code":r.returncode,"stdout":r.stdout,"stderr":r.stderr})
        if r.returncode!=0 or "not found" in r.stdout:raise RuntimeError("tool/ABI check failed: "+str(checks[-1]))
    if not checks[0]["stdout"].startswith("rustc 1.96.0 (ac68faa20 "):raise RuntimeError("wrong Rust")
    if checks[2]["stdout"].strip()!="just 1.51.0":raise RuntimeError("wrong just")
    if not checks[3]["stdout"].startswith("cargo-nextest 0.9.137 (75ddba7e9 "):raise RuntimeError("wrong Nextest")
    write(BASE/"TOOLCHAIN_AND_ABI_V1.json",{"schema":"rog_pinned_tools_and_desktop_cli_abi_v1","checks":checks,
        "tool_bundle_sha256":"6c03f716e63457e56bbbd13d817550c6f6f36e2f2d727c8bcad5df93b6673558",
        "cli_origin_host":"desktop","cli_origin_job":"1a29b89855f-d253-73d2",
        "cli_sha256":sha(TOOLS/"bin/codex"),"cli_is_rog_build":False,
        "cli_startup_smoke_not_run":"Loader dependency check only; real native app-server integration gate will exercise execution.",
        "explicit_environment":{k:env[k] for k in ["PATH","RUSTUP_TOOLCHAIN","CARGO_HOME","CARGO_TARGET_DIR","CARGO_BUILD_JOBS","TMPDIR"]},
        "inherited_build_overrides":{k:env.get(k) for k in ["RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER","RUSTUP_HOME"]},
        "sandbox_markers":{k:k in env for k in ["CODEX_SANDBOX_NETWORK_DISABLED","CODEX_SANDBOX"]}})
    step="offline-metadata"
    log=BASE/"preflight";log.mkdir()
    cmd=[str(ORIGIN_CARGO/"bin/cargo"),"metadata","--locked","--offline","--format-version","1"]
    with (log/"cargo-metadata.stdout.json").open("xb") as out,(log/"cargo-metadata.stderr.log").open("xb") as err:
        r=subprocess.run(cmd,cwd=SOURCE/"codex-rs",env=env,stdout=out,stderr=err,timeout=120)
    if r.returncode:raise RuntimeError("full offline metadata failed, exit "+str(r.returncode))
    metadata=json.loads((log/"cargo-metadata.stdout.json").read_text())
    if metadata["target_directory"]!=env["CARGO_TARGET_DIR"] or metadata.get("build_directory",metadata["target_directory"])!=env["CARGO_TARGET_DIR"]:
        raise RuntimeError("unexpected build directory")
    result={"schema":"rog_tools_dependency_ready_v1","completed":True,
        "registry_locked_packages":len(all_registry),"all_registry_checksums_match":True,
        "git_locked_packages":len(git_rows),"all_git_revisions_present":True,
        "index_files":len(index_rows),"private_cargo_home":str(CARGO),
        "full_offline_metadata_exit_code":r.returncode,"workspace_packages":len(metadata["workspace_members"]),
        "full_metadata_sha256":sha(log/"cargo-metadata.stdout.json"),
        "cli_reused_from_desktop":True,"cli_sha256":sha(TOOLS/"bin/codex"),
        "no_rog_rust_build_or_test_yet":True,
        "compiled_target_exists":(BASE/"target-linux-rust196").exists(),
        "lock_sha256":sha(SOURCE/"codex-rs/Cargo.lock"),"wall_seconds":time.time()-started,
        "checks":checks}
    write(BASE/"TOOLS_DEPENDENCIES_READY_V1.json",result)
    print(json.dumps(result,indent=2),flush=True)
except Exception as error:
    failure={"schema":"rog_provision_failure_v1","step":step,"error":repr(error),"wall_seconds":time.time()-started}
    write(BASE/"TOOLS_DEPENDENCIES_FAILURE_V1.json",failure)
    print(json.dumps(failure,indent=2),flush=True)
    raise
