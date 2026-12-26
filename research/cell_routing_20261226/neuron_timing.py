"""Measure the original timeout, a volatile control and a scoped disk rerun."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

from neuron_workspace import CRATES,require,verify

NAME = "pending_receipt_budget_is_protected_from_other_appends_and_released_by_result"
CASE = "durable_control::neuron::tests::"+NAME
TARGET = "codex-hepta-infer-core"
OVERRIDE = f"""
[[profile.local.overrides]]
filter = 'package({TARGET}) & test(={CASE})'
slow-timeout = {{ period = "30s", terminate-after = 16 }}
"""


def probe(base):
    values = []
    with tempfile.TemporaryDirectory(dir=base) as d:
        with (Path(d)/"scratch").open("xb") as f:
            for _ in range(64):
                start = time.monotonic_ns()
                f.write(bytes(384))
                f.flush()
                os.fsync(f.fileno())
                values.append(time.monotonic_ns()-start)
    return dict(n=len(values),mean_ns=statistics.mean(values),median_ns=statistics.median(values),
                min_ns=min(values),max_ns=max(values),total_ns=sum(values))


def run(rs,mode,label):
    require(mode in ("volatile","scoped","original","single"),"mode")
    require(label.isalnum() and len(label)<40,"label")
    path = rs.parent/("diagnostic-"+label)
    path.mkdir(mode=0o700)
    config = rs/".config/nextest.toml"
    cfg = config.read_bytes()
    upstream = (rs.parent/"original/nextest.toml").read_bytes().split(b"[test-groups.",1)[0]
    require(cfg==upstream,"initial nextest configuration")
    report = rs/"target/nextest/local/junit.xml"
    if report.is_file():
        report.rename(path/"previous.xml")
    folder = Path("/dev/shm") if mode=="volatile" else rs.parent/"tmp"
    env = {k:os.environ[k] for k in ("HOME","PATH","LANG","CARGO_HOME","RUSTUP_HOME") if k in os.environ}
    env.update(RUSTUP_TOOLCHAIN="1.96.0",RUSTUP_AUTO_INSTALL="0",CARGO_NET_OFFLINE="true",
               CARGO_INCREMENTAL="0",CARGO_BUILD_JOBS="2",CARGO_TERM_COLOR="never",NO_COLOR="1",
               PYTHONDONTWRITEBYTECODE="1")
    require(shutil.disk_usage(folder).free>32*1024**2,"temporary storage")
    meta = dict(lock=verify(rs),mode=mode,fsync=probe(folder))
    subset = mode in ("volatile","single")
    packages = ["-p",TARGET] if subset else [v for n in CRATES for v in ("-p","codex-"+n)]
    args = ["just","test","--offline","--locked",*packages,
            "--test-threads","1" if subset else "2","--retries","0"]
    if subset:
        args += ["-E","test(="+CASE+")"]
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        env["TMPDIR"] = tmp
        try:
            if mode=="scoped":
                config.write_bytes(cfg+OVERRIDE.encode())
            r = subprocess.run(args,cwd=rs,env=env,capture_output=True,text=True)
            (path/"nextest.log").write_text(r.stdout+r.stderr)
            meta["status"] = r.returncode
        finally:
            if config.read_bytes()!=cfg:
                config.write_bytes(cfg)
    if report.is_file():
        shutil.copyfile(report,path/"current.xml")
        doc = ET.parse(report).getroot()
        cases = []
        for suite in doc.findall("testsuite"):
            for c in suite.findall("testcase"):
                status = next((v for v in ("failure","error","skipped") if c.find(v) is not None),"passed")
                cases.append((suite.attrib["name"],c.attrib["name"],status))
                if c.attrib["name"]==CASE:
                    meta["focus"] = dict(status=status,seconds=float(c.attrib["time"]))
        meta["passed"] = sum(s=="passed" for _,_,s in cases)
        meta["total"] = len(cases)
        meta["cases_sha256"] = hashlib.sha256(
            json.dumps(sorted(cases),separators=(",",":")).encode()).hexdigest()
        meta["names_sha256"] = hashlib.sha256(
            json.dumps(sorted((a,b) for a,b,_ in cases),separators=(",",":")).encode()).hexdigest()
    require(meta["lock"]==verify(rs),"lock after test")
    return meta


if __name__=="__main__":
    os.umask(0o077)
    result = run(Path(sys.argv[1]).resolve(),sys.argv[2],sys.argv[3])
    print(json.dumps(result,sort_keys=True))
    sys.exit(result["status"] or int(result.get("focus",{}).get("status")!="passed"))
