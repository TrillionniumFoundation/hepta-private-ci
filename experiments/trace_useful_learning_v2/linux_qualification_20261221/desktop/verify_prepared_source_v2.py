import collections
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tarfile
import time

BASE = Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
SOURCE = BASE / "source"
EXPECTED_TREE = "ee850c3f8d29da5bac7260d9399b173acfb3f6f8"
EXPECTED_CODEX = "0040786aab89b22d17cdd5331437fe5abdd838ad"
EXPECTED_MANIFEST = "c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3"
EXPECTED_ARCHIVE = "48df64144d0e5d1796778794c5f2c672e536cb67df48d93228eea3ca3b76bdc7"

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def run(argv, cwd=None, env=None, limit=20000):
    result = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=45)
    return {"argv": argv, "exit_code": result.returncode, "stdout": result.stdout[:limit], "stderr": result.stderr[:limit]}

def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def git_tree(entries):
    root = {}
    for entry in entries:
        cursor = root
        parts = entry["path"].split("/")
        for part in parts[:-1]:
            cursor = cursor.setdefault(part, {})
        if parts[-1] in cursor:
            raise RuntimeError("duplicate tree path " + entry["path"])
        cursor[parts[-1]] = (entry["mode"], entry["git_blob_sha1"])
    def render(node):
        data = bytearray()
        for name in sorted(node, key=lambda n: (n + "/" if isinstance(node[n], dict) else n).encode()):
            item = node[name]
            if isinstance(item, dict):
                mode, oid = "40000", render(item)
            else:
                mode, oid = item
            data.extend(mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(oid))
        return hashlib.sha1(b"tree " + str(len(data)).encode() + b"\0" + data).hexdigest()
    return render(root), render(root["codex-rs"])

def verify_source(manifest):
    actual = []
    expected_paths = {entry["path"] for entry in manifest["entries"]}
    actual_paths = set()
    for directory, dirs, files in os.walk(SOURCE, followlinks=False):
        for name in list(dirs):
            p = Path(directory) / name
            if p.is_symlink():
                actual_paths.add(p.relative_to(SOURCE).as_posix())
                dirs.remove(name)
        for name in files:
            actual_paths.add((Path(directory) / name).relative_to(SOURCE).as_posix())
    if actual_paths != expected_paths:
        raise RuntimeError("source path set mismatch " + repr({"missing": sorted(expected_paths-actual_paths), "extra": sorted(actual_paths-expected_paths)}))
    for e in manifest["entries"]:
        p = SOURCE / e["path"]
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode):
            data = os.readlink(p).encode()
            mode = "120000"
        elif stat.S_ISREG(st.st_mode):
            data = p.read_bytes()
            mode = "100755" if st.st_mode & stat.S_IXUSR else "100644"
        else:
            raise RuntimeError("unsupported source file type " + e["path"])
        row = {"path": e["path"], "type": "blob", "mode": mode, "bytes": len(data),
               "sha256": hashlib.sha256(data).hexdigest(), "git_blob_sha1": blob(data)}
        if row != e:
            raise RuntimeError("source entry mismatch " + repr({"expected": e, "actual": row}))
        actual.append(row)
    tree, codex = git_tree(actual)
    if tree != EXPECTED_TREE or codex != EXPECTED_CODEX:
        raise RuntimeError("reconstructed tree mismatch")
    return {"verified_entries": len(actual), "actual_tree": tree, "actual_codex_tree": codex, "path_type_mode_blob_sha256_all_equal": True}

def install():
    manifest_path = BASE / "input/combined-source-manifest.json"
    archive_path = BASE / "input/combined-source-ee850c3f.tar.gz"
    if digest(manifest_path) != EXPECTED_MANIFEST or digest(archive_path) != EXPECTED_ARCHIVE:
        raise RuntimeError("input digest changed")
    manifest = json.loads(manifest_path.read_text())
    if manifest["combined_tree"] != EXPECTED_TREE or len(manifest["entries"]) != 13585:
        raise RuntimeError("wrong manifest header")
    SOURCE.mkdir()
    with tarfile.open(archive_path, "r:gz") as tf:
        members = tf.getmembers()
        for m in members:
            pure = PurePosixPath(m.name)
            if pure.is_absolute() or ".." in pure.parts or not (m.isfile() or m.isdir() or m.issym()):
                raise RuntimeError("unsafe/unsupported archive entry " + m.name)
            if m.issym():
                target = PurePosixPath(m.linkname)
                if target.is_absolute():
                    raise RuntimeError("absolute source symlink")
                proposed = SOURCE / pure.parent / target
                if not proposed.resolve().is_relative_to(SOURCE):
                    raise RuntimeError("escaping source symlink")
        for m in members:
            target = SOURCE / m.name
            if not target.parent.resolve().is_relative_to(SOURCE):
                raise RuntimeError("escaped archive parent")
            if m.isdir():
                target.mkdir(parents=True, exist_ok=True)
                os.chmod(target, 0o755)
            elif m.issym():
                target.parent.mkdir(parents=True, exist_ok=True)
                os.symlink(m.linkname, target)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with tf.extractfile(m) as source_file, target.open("xb") as output:
                    shutil.copyfileobj(source_file, output)
                os.chmod(target, m.mode & 0o777)
    identity = verify_source(manifest)
    (BASE / "source-installation-verification.json").write_text(json.dumps(identity, indent=2)+"\n")
    return identity

def cache_inventory():
    inventory = json.loads((BASE / "input/locked-dependency-inventory.json").read_text())
    home = Path.home()
    cargo = home / ".cargo"
    cache_roots = sorted((cargo / "registry/cache").glob("*"))
    source_roots = sorted((cargo / "registry/src").glob("*"))
    rows = []
    for package in inventory["registry_packages"]:
        key = package["name"]+"-"+package["version"]
        archives = [r/(key+".crate") for r in cache_roots if (r/(key+".crate")).is_file()]
        source = [r/key for r in source_roots if (r/key).is_dir()]
        hashes = [{"path":str(p),"sha256":digest(p)} for p in archives]
        bad = [h for h in hashes if h["sha256"] != package["checksum"]]
        if bad:
            raise RuntimeError("registry checksum mismatch "+key)
        rows.append({"package":key,"locked_checksum":package["checksum"],"matching_archives":hashes,"source_directories":[str(p) for p in source],"archive_available":bool(archives)})
    git_dbs = [p for p in (cargo/"git/db").glob("*") if p.is_dir()]
    git_rows=[]
    for package in inventory["git_packages"]:
        revision = package["source"].split("#")[-1]
        present=[]
        for db in git_dbs:
            check=subprocess.run(["git","--git-dir",str(db),"cat-file","-e",revision+"^{commit}"],capture_output=True)
            if check.returncode == 0: present.append(str(db))
        git_rows.append({**package,"revision_present_in":present})
    output={"registry_packages":rows,"git_packages":git_rows,"summary":{"registry_count":len(rows),"archive_present":sum(r["archive_available"] for r in rows),"missing_archives":[r["package"] for r in rows if not r["archive_available"]],"git_package_count":len(git_rows),"git_revisions_present":sum(bool(r["revision_present_in"]) for r in git_rows)}}
    (BASE/"offline-cache-inventory.json").write_text(json.dumps(output,indent=2)+"\n")
    return output["summary"]

def environment():
    home=Path.home()
    env=os.environ.copy()
    env["PATH"]=str(home/".cargo/bin")+":/usr/local/bin:/usr/bin:/bin"
    env["RUSTUP_TOOLCHAIN"]="1.96.0-x86_64-unknown-linux-gnu"
    commands=[
      [str(home/".cargo/bin/rustc"),"-Vv"],
      [str(home/".cargo/bin/cargo"),"--version"],
      [str(home/".cargo/bin/rustup"),"component","list","--toolchain",env["RUSTUP_TOOLCHAIN"],"--installed"],
      [str(home/".cargo/bin/just"),"--version"],
      [str(home/".cargo/bin/cargo-nextest"),"--version"],
      ["/usr/bin/pkg-config","--modversion","openssl"],
    ]
    results=[run(c,env=env) for c in commands]
    controls={}
    for relative in [".cargo/config.toml","scripts/run-nextest.py","scripts/just-shell.py","codex-rs/Cargo.toml"]:
        p=SOURCE/relative
        controls[relative]={"sha256":digest(p),"bytes":p.stat().st_size,"text":p.read_text()}
    data={"commands":results,"controls":controls,"cargo_lock_sha256":digest(SOURCE/"codex-rs/Cargo.lock")}
    (BASE/"toolchain-and-entrypoints.json").write_text(json.dumps(data,indent=2)+"\n")
    return {"commands":results,"control_files":{k:{"sha256":v["sha256"],"bytes":v["bytes"]} for k,v in controls.items()},"cargo_lock_sha256":data["cargo_lock_sha256"]}

started=time.time()
try:
    manifest_path=BASE/"input/combined-source-manifest.json"
    if digest(manifest_path)!=EXPECTED_MANIFEST:
        raise RuntimeError("manifest changed")
    manifest=json.loads(manifest_path.read_text())
    source_identity=verify_source(manifest)
    source_identity["mode_semantics"]="Git tracked mode (100644/100755/120000), exactly as manifest. Git archive POSIX group-write bits are observed separately and do not change Git blob/tree."
    source_identity["posix_regular_mode_counts"]=dict(collections.Counter(oct(stat.S_IMODE((SOURCE/e["path"]).lstat().st_mode)) for e in manifest["entries"] if e["mode"]!="120000"))
    source_identity["preparation_v1_failure"]="v1 required physical 0644/0755 beyond Git tracked mode; Git archive exported .bazelignore as 0664. All extracted source bytes were retained, no chmod/source edit performed for this correction."
    (BASE/"source-installation-verification-v2.json").write_text(json.dumps(source_identity,indent=2)+"\n")
    toolchain=environment()
    cache=cache_inventory()
    result={"completed":True,"source":source_identity,"environment":toolchain,"cache":cache,"wall_seconds":time.time()-started}
    (BASE/"PREPARATION_RESULT_V2.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
except Exception as e:
    result={"completed":False,"error":str(e),"wall_seconds":time.time()-started}
    (BASE/"PREPARATION_FAILURE_V2.json").write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2),flush=True)
    raise

