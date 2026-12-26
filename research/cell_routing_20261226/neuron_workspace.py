"""Reconstruct a temporary three-crate qualification workspace from pinned public Git files."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
UPSTREAM = "26eb2d635916be55600fdd1c47cc4d07d24e2805"
CRATES = ("hepta-types","hepta-infer-core","hepta-neuron")
DEPS = ("serde","serde_json","sha2","pretty_assertions")


def require(ok,label):
    if not ok:
        raise ValueError(label)


def stage(src,dst):
    doc = json.loads((HERE/"neuron_files.json").read_bytes())
    require(doc["sha"]==UPSTREAM and len(doc["files"])==229,"manifest")
    dst.mkdir(mode=0o700,parents=False,exist_ok=False)
    rs = dst/"codex-rs"
    upstream = dst/"original"
    upstream.mkdir()
    seen = set()
    for path,n,digest in doc["files"]:
        rel = Path(path)
        require(path==str(rel) and not rel.is_absolute() and ".." not in rel.parts,"path")
        f = src/rel
        require(f.resolve().is_relative_to(src.resolve()) and not f.is_symlink(),"source")
        b = f.read_bytes()
        oid = hashlib.sha1(b"blob %d\0"%len(b)+b).hexdigest()
        require(len(b)==n and oid==digest and path not in seen,"Git blob")
        seen.add(path)
        dest = dst/rel
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(b)
    for name in ("Cargo.toml","Cargo.lock"):
        shutil.copyfile(rs/name,upstream/name)
    old = (rs/"Cargo.toml").read_text()
    lines = [l for l in old.splitlines() if l.split(" = ")[0] in DEPS]
    require(len(lines)==len(DEPS),"dependencies")
    pkg = old[old.index("[workspace.package]"):old.index("[workspace.dependencies]")]
    lints = old[old.index("[workspace.lints]"):old.index("[workspace.metadata.cargo-shear]")]
    dev = old[old.index("[profile.dev]"):old.index("[profile.dev-small]")]
    manifest = ('[workspace]\nmembers = '+json.dumps(CRATES)+'\nresolver = "2"\n\n'
                +pkg+'[workspace.dependencies]\n'+'\n'.join(lines)+'\n\n'+lints+dev)
    (rs/"Cargo.toml").write_text(manifest)
    # The omitted packages have test groups that are invalid in a subset workspace.
    cfg = rs/".config/nextest.toml"
    shutil.copyfile(cfg,upstream/"nextest.toml")
    cfg.write_text(cfg.read_text().split("[test-groups.",1)[0])
    return rs


def identity(pkg):
    return tuple(pkg.get(k) for k in ("name","version","source","checksum"))


def verify(rs):
    source = tomllib.loads((rs.parent/"original/Cargo.lock").read_text())
    actual = tomllib.loads((rs/"Cargo.lock").read_text())
    a = {identity(p) for p in source["package"]}
    b = {identity(p) for p in actual["package"]}
    require(len(b)==len(actual["package"]) and b<=a,"package identity drift")
    require({k for k,_,s,_ in b if not s}=={"codex-"+c for c in CRATES},"local package")
    require(all((not s and not z) or (s.startswith("registry+") and len(z)==64)
                for _,_,s,z in b),"external package")
    return len(b),hashlib.sha256((rs/"Cargo.lock").read_bytes()).hexdigest()


def execute(rs):
    tmp = rs.parent/"tmp"
    tmp.mkdir(exist_ok=True)
    env = {k:os.environ[k] for k in ("HOME","PATH","LANG","CARGO_HOME","RUSTUP_HOME") if k in os.environ}
    env.update(RUSTUP_TOOLCHAIN="1.96.0",RUSTUP_AUTO_INSTALL="0",CARGO_NET_OFFLINE="true",
               CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",TMPDIR=str(tmp.resolve()),
               CARGO_TERM_COLOR="never",NO_COLOR="1",PYTHONDONTWRITEBYTECODE="1")
    results = {}
    def run(name,args,critical=True):
        r = subprocess.run(args,cwd=rs,env=env,capture_output=True,text=True)
        joined = r.stdout+r.stderr
        results[name] = dict(status=r.returncode)
        if r.returncode:
            # Workspace-local output for diagnosis only.
            (rs.parent/(name+".log")).write_text(joined)
            if critical:
                raise RuntimeError(name)
        return joined
    compiler = run("rust",["rustc","--version"]).strip()
    require(compiler.startswith("rustc 1.96.0 "),"compiler")
    run("metadata",["cargo","metadata","--offline","--format-version=1"])
    size,lock = verify(rs)
    locked = ["--offline","--locked"]
    targets = ["-p","codex-hepta-types","-p","codex-hepta-infer-core","-p","codex-hepta-neuron"]
    run("compile",["cargo","build",*locked,"--tests",*targets])
    lint = run("lint",["cargo","clippy",*locked,"--all-targets",*targets,"--message-format=json"],False)
    diagnostics = Counter()
    for line in lint.splitlines():
        if line.startswith('{"reason":"compiler-message"'):
            msg = json.loads(line)["message"]
            diagnostics[(msg["level"],(msg.get("code") or {}).get("code","unknown"))] += 1
    run("format",["cargo","fmt","--all","--","--check"],False)
    if shutil.which("cargo-nextest",path=env["PATH"]):
        report = rs/"target/nextest/local/junit.xml"
        require(not report.exists(),"old test XML")
        run("nextest",["just","test",*locked,*targets,"--test-threads","2","--retries","0"],False)
        if report.is_file():
            suites = ET.parse(report).getroot()
            names = []
            groups = Counter()
            for suite in suites.findall("testsuite"):
                for case in suite.findall("testcase"):
                    status = next((tag for tag in ("error","failure","skipped")
                                   if case.find(tag) is not None),"passed")
                    key = suite.attrib["name"].split("::")[0]+"/"+status
                    groups[key] += 1
                    names.append([suite.attrib["name"],case.attrib["name"],status])
            results["nextest"]["groups"] = dict(sorted(groups.items()))
            results["nextest"]["cases_sha256"] = hashlib.sha256(
                json.dumps(sorted(names),separators=(",",":")).encode()).hexdigest()
    else:
        results["nextest"] = {"status":"unavailable"}
    require(verify(rs)==(size,lock),"lock drift")
    return dict(compiler=compiler,packages=size,lock_sha256=lock,commands=results,
                diagnostics={"/".join(k):v for k,v in sorted(diagnostics.items())})


def qualified(report):
    commands = report["commands"]
    expected = {"rust","metadata","compile","lint","format","nextest"}
    if set(commands)!=expected or any(v["status"]!=0 for v in commands.values()):
        return False
    counts = commands["nextest"].get("groups",{})
    return counts=={"codex-hepta-types/passed":90,"codex-hepta-neuron/passed":322,
                    "codex-hepta-infer-core/passed":115}


if __name__=="__main__":
    os.umask(0o077)
    base = stage(*(Path(p).resolve() for p in sys.argv[1:]))
    report = execute(base)
    print(json.dumps(report,sort_keys=True))
    sys.exit(0 if qualified(report) else 1)
