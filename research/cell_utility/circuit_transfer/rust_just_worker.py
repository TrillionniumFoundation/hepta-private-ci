"""Run the upstream just recipes in a disposable three-package workspace."""
from base64 import b64decode
from hashlib import sha1,sha256
import json
import lzma
import os
from pathlib import Path
import re
import subprocess
import shutil
import xml.etree.ElementTree as ET
from tempfile import TemporaryDirectory
from time import monotonic_ns

SOURCE="codex-rs/hepta-infer-core/src/sequence_feature_v3.rs"
ORIGINAL="685d53563195dcee0db482c67fbc1c15c4ffc6b2"
PATCHED="d3df036cf5a1d0dbf7d86bd1a8c6f695c260736f"
LOCK="34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"


def blob(path):
    d=path.read_bytes()
    return sha1(b"blob %d\0"%len(d)+d).hexdigest()


def check(root,items,receipt,suite=False):
    for name,s in items.items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("source path")
        f=root/name
        f.parent.mkdir(parents=True,exist_ok=True)
        with f.open("xb") as out:
            out.write(s.encode())
    if blob(root/SOURCE)!=ORIGINAL:
        raise ValueError("parent")
    work=root/"codex-rs"
    if sha256((work/"Cargo.lock").read_bytes()).hexdigest()!=LOCK:
        raise ValueError("lock")
    env=dict(os.environ)
    env["PATH"]=str(Path.home()/".cargo/bin")+os.pathsep+env.get("PATH","")
    env.update(RUSTUP_AUTO_INSTALL="0",RUSTUP_TOOLCHAIN="1.96.0",RUSTUP_NO_UPDATE_CHECK="1",
               CARGO_NET_OFFLINE="true",CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",TMPDIR=str(root),
               CARGO_TARGET_DIR=str(root/"target"),NEXTEST_TEST_THREADS="1",CARGO_TERM_COLOR="never",
               GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT="0",
               XDG_CONFIG_HOME=str(root/"blank-config"),PYTHONDONTWRITEBYTECODE="1")
    def run(name,args,cwd=work):
        start=monotonic_ns()
        try:
            p=subprocess.run(args,cwd=cwd,env=env,stdin=subprocess.DEVNULL,capture_output=True,
                             timeout=(1400 if suite else 850) if name=="test" else 70)
        except subprocess.TimeoutExpired as failure:
            partial=(failure.stdout or b"")+(failure.stderr or b"")
            receipt[name]=dict(timeout=True,partial_passed=len(re.findall(rb"(?m)^\s*PASS\s+",partial)))
            return None
        report=dict(code=p.returncode,elapsed_ns=monotonic_ns()-start)
        receipt[name]=report
        logs=(p.stdout+p.stderr).decode(errors="replace")
        if name=="test":
            report["counts"]=re.findall(r"(\d+) tests? run[^\n]*?([0-9]+) passed",logs)
            report["failed"]=len(re.findall(r"(?m)^\s*FAIL\s+\[",logs))
            clean=re.sub(r"\x1b\[[0-9;]*m","",logs)
            report["errors"]=sorted(set(re.findall(r"(?m)^\s*(TIMEOUT|FAIL|LEAK)\s+\[",clean)))
            report["test_ids"]=sorted(set(re.findall(
                r"(?m)^\s*(?:FAIL|TIMEOUT|LEAK|SLOW|TRY\s+[0-9]+\s+FAIL)\s+\[[^\]\n]+\]\s+[a-zA-Z0-9_-]+\s+([a-zA-Z0-9_:]+)",clean)))[:12]
            report["numbers"]=re.findall(r"\b([0-9]+ (?:failed|timed out|skipped|passed|flaky|leaky))\b",clean)[-10:]
            tests=[]
            for path in root.rglob("junit.xml"):
                for case in ET.parse(path).iter("testcase"):
                    label=case.attrib.get("name","")
                    if re.fullmatch(r"[a-zA-Z0-9_:]+",label):
                        tests.append([float(case.attrib["time"]),label,
                                     any(x.tag in ("error","failure") for x in case)])
            report["junit_cases"]=len(tests)
            durations=[]
            for line in clean.splitlines():
                match=re.search(r"^\s*(PASS|FAIL|LEAK|TIMEOUT)\s+\[\s*([0-9.]+)s\]\s+(.+)$",line)
                if not match:
                    continue
                outcome,seconds,tail=match.groups()
                label=tail.split()[-1]
                package=next((s for s in tail.split() if re.fullmatch(r"codex[-_]hepta[-_a-z]+",s)),"")
                if re.fullmatch(r"[A-Za-z0-9_:]+",label):
                    durations.append([float(seconds),package+":"+label if package else label,outcome!="PASS"])
            report["log_cases"]=len(durations)
            report["duration_source"]="JUnit"
            if len(durations)>len(tests):
                report["duration_source"]="nextest"
                tests=durations
            if suite:
                report["case_seconds"]={label:t for t,label,_ in tests}
                if len(report["case_seconds"])!=len(tests):
                    report["case_seconds"]=[[label,t] for t,label,_ in tests]
            report["slowest"]=sorted(tests,reverse=True)[:4]
            report["failed_cases"]=[label for _,label,bad in tests if bad][:8]
        if name=="lint":
            warnings=[]
            for x in p.stdout.splitlines():
                msg=json.loads(x)
                if msg["reason"]=="compiler-message":
                    body=msg["message"]
                    for spot in body["spans"]:
                        file=spot["file_name"]
                        if spot["is_primary"] and re.fullmatch(r"hepta-[a-z-]+/src/[a-z0-9_/]+\.rs",file):
                            warnings.append([file,spot["line_start"],(body.get("code") or {}).get("code")])
            report["lints"]=warnings[:32]
        if p.returncode:
            report["signals"]=[t for t in ("nextest","failed to parse","config","filter","unknown argument",
                          "offline","python","not found","no packages","SyntaxError","tomllib","toolchain",
                          "error parsing","no test","did not match","rustfmt","failed to load") if t in logs]
        return p.returncode==0
    for i,args in enumerate((["init","-q"],["add","--","."],
                             ["-c","user.name=LocalProjection","-c","user.email=projection@invalid.example",
                              "commit","-qm","Unmodified public projection"],
                             ["apply","--check","sequence_empty.patch"],["apply","sequence_empty.patch"])):
        if not run("prepare"+str(i),["git",*args],root):
            return
    receipt["updated"]=blob(root/SOURCE)
    if receipt["updated"]!=PATCHED:
        raise ValueError("patch")
    just=shutil.which("just",path=env["PATH"]) is not None
    receipt["used_just"]=just
    long="terminate-after = 12" in items["codex-rs/.config/nextest.toml"]
    receipt["test_timeout_s"]=360 if long else 60
    if not just:
        env.update(NEXTEST_PROFILE="local",RUST_MIN_STACK="8388608",CODEX_REPO_ROOT=str(root))
    packages=["-p","codex-hepta-infer-core"]
    if suite:
        packages+=["-p","codex-hepta-types","-p","codex-hepta-neuron"]
    receipt["packages"]=packages[1::2]
    run("test",(["just","test"] if just else ["python3","../scripts/run-nextest.py"])+[
                *packages,"--lib","--locked","--offline",
                "--run-ignored","all","--test-threads","1"])
    run("lint",["cargo","clippy","--frozen","--workspace","--lib","--message-format=json","--","-D","warnings"])
    run("fmt",["just","fmt"] if just else ["python3","../scripts/format.py"])
    receipt["after_format"]=blob(root/SOURCE)
    receipt["unchanged"]=all((root/path).read_bytes()==s.encode() for path,s in items.items() if path!=SOURCE)


def exercise(raw,pin,suite=False):
    body=lzma.decompress(b64decode(raw,validate=True))
    if sha256(body).hexdigest()!=pin:
        raise ValueError("archive")
    receipt=dict(payload=pin)
    with TemporaryDirectory(prefix="hepta-checked-projection-") as name:
        check(Path(name),json.loads(body),receipt,suite)
    print(json.dumps(receipt,sort_keys=True))
