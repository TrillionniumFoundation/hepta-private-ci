"""Offline Cargo operations inside an ephemeral, isolated workspace."""
from base64 import b64decode
from hashlib import sha256
import json
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from time import monotonic_ns


def packages(text):
    data = set()
    for chunk in text.split("[[package]]")[1:]:
        fields = dict(re.findall(r'^(name|version|checksum) = "([^"]+)"',chunk,re.M))
        if "checksum" in fields:
            data.add((fields["name"],fields["version"],fields["checksum"]))
    return data


def execute(root,files):
    for name,text in files.items():
        path = root/name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.exists():
            raise ValueError("file")
        path.parent.mkdir(exist_ok=True,parents=True)
        if name=="evidence.dat":
            path.write_bytes(b64decode(text,validate=True))
        else:
            path.write_bytes(text.encode())
    env = dict(os.environ)
    commands = Path.home()/".cargo/bin"
    if commands.is_dir():
        env["PATH"] = str(commands)+os.pathsep+env.get("PATH","")
    env.update(CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",
               RUSTUP_AUTO_INSTALL="0",RUSTUP_NO_UPDATE_CHECK="1",RUSTUP_TOOLCHAIN="1.96.0",
               CARGO_TARGET_DIR=str(root/"target"),TMPDIR=str(root))
    out = {"files":len(files)}
    def invoke(key,args):
        started = monotonic_ns()
        p = subprocess.run(args,cwd=root,stdin=subprocess.DEVNULL,capture_output=True,timeout=175,env=env)
        r = dict(code=p.returncode,ns=monotonic_ns()-started)
        if p.returncode:
            err = p.stderr.decode(errors="replace")
            r["rust_errors"] = sorted(set(re.findall(r'error\[(E[0-9]{4})\]',err)))
            r["missing"] = re.findall(r'(?:download \x60|package named \x60)([a-zA-Z0-9_-]+)',err)
            r["failed"] = re.findall(r'^test ([a-zA-Z0-9_:]+) \.\.\. FAILED',p.stdout.decode(errors="replace"),re.M)
            if key=="replay":
                r["source_lines"] = [int(v) for v in re.findall(r'example[s]?/rust_transfer\.rs:([0-9]+):',err)]
                r["panicked"] = "panicked at" in err
            r["stage"] = "offline resolution" if "offline" in err else "compilation or test"
        out[key] = r
        return p
    compiler = invoke("compiler",["rustc","--version"])
    out["pinned"] = compiler.stdout.startswith(b"rustc 1.96.0 ")
    if not out["pinned"]:
        return out
    verbose = invoke("target",["rustc","-vV"])
    platform = re.search(r"(?m)^host: ([a-zA-Z0-9_\-]+)",verbose.stdout.decode()).group(1)
    metadata = invoke("metadata",["cargo","metadata","--offline","--format-version","1",
                                  "--filter-platform",platform])
    if metadata.returncode:
        return out
    resolved = (root/"Cargo.lock").read_text()
    entries = packages(resolved)
    work = json.loads(metadata.stdout)
    out["lock"] = sha256(resolved.encode()).hexdigest()
    out["third_party"] = len(entries)
    out["different"] = sorted(x[:2] for x in entries-packages(files["Cargo.lock"]))
    out["packages"] = sorted(p["name"] for p in work["packages"] if p["source"] is None)
    if out["different"] or len(out["packages"])!=3 or not entries:
        return out
    if "evidence.dat" in files:
        invoke("format",["cargo","fmt","--all","--","--check"])
        trial = invoke("replay",["cargo","run","--quiet","--frozen","--release","-p",
                                  "codex-hepta-neuron","--example","rust_transfer"])
        if not trial.returncode:
            out["result"] = json.loads(trial.stdout)
            lint=invoke("example_lint",["cargo","clippy","--frozen","--release","--no-deps",
                       "-p","codex-hepta-neuron","--example","rust_transfer","--message-format=json",
                       "--","-D","warnings"])
            out["example_codes"] = []
            for line in lint.stdout.splitlines():
                record = json.loads(line)
                if record["reason"]=="compiler-message":
                    msg = record["message"]
                    for span in msg["spans"]:
                        if span["is_primary"] and span["file_name"]=="hepta-neuron/examples/rust_transfer.rs":
                            out["example_codes"].append([span["line_start"],(msg.get("code") or {}).get("code")])
        return out
    test = invoke("tests",["cargo","test","--workspace","--lib","--frozen","--","--test-threads=2"])
    lines = re.findall(rb'test result: (?:ok|FAILED)\. ([0-9]+) passed; ([0-9]+) failed; ([0-9]+) ignored',test.stdout)
    out["groups"] = [[int(z) for z in row] for row in lines]
    if test.returncode==0:
        ignored = invoke("ignored",["cargo","test","-p","codex-hepta-infer-core","--lib",
                                    "--frozen","--","--ignored"])
        counts = re.findall(rb'test result: ok\. ([0-9]+) passed',ignored.stdout)
        out["ignored_passed"] = sum(int(x) for x in counts)
        invoke("format",["cargo","fmt","--all","--","--check"])
        lint = invoke("clippy",["cargo","clippy","--workspace","--lib","--frozen","--message-format=json",
                                "--","-D","warnings"])
        diagnostics = []
        for line in lint.stdout.splitlines():
            record = json.loads(line)
            if record["reason"]!="compiler-message":
                continue
            message = record["message"]
            if message["level"] not in ("error","warning"):
                continue
            for span in message["spans"]:
                path = span["file_name"]
                if span["is_primary"] and re.fullmatch(r"hepta-[a-z-]+/src/[a-z0-9_/]+\.rs",path):
                    diagnostics.append([path,span["line_start"],(message.get("code") or {}).get("code")])
        out["lints"] = sorted(diagnostics)[:32]
    return out


def main(raw,digest):
    body = lzma.decompress(b64decode(raw,validate=True))
    if sha256(body).hexdigest()!=digest:
        raise ValueError("payload identity")
    with tempfile.TemporaryDirectory(prefix="hepta-bridge-") as d:
        result = execute(Path(d),json.loads(body))
    print(json.dumps(dict(input=digest,**result),sort_keys=True,separators=(",",":")))
