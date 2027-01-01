"""Observe the exact installed Rust toolchain on the proposed provider; install nothing."""
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import time

base = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
out = base / "pocket4_toolchain_probe_v1"
out.mkdir(parents=True, exist_ok=False)
began = time.monotonic()
cargo_bin = Path.home() / ".cargo/bin"
result = {"schema":"hepta.hcsn.observer.provider-toolchain-probe.v1","accepted":False,
          "python":platform.python_version(),"machine":platform.machine(),"platform":platform.system(),
          "affinity":sorted(os.sched_getaffinity(0)),"disk_free_bytes":shutil.disk_usage(base).free,
          "steps":[],"failures":[],"toolchain_installations":0,"build_calls":0,"fixture_test_calls":0,
          "source_mutations":0,"science_or_hia_replays":0}
def save():
    (out/"RESULT.json").write_text(json.dumps(result,indent=2)+"\n")
def command(name,args):
    row={"name":name,"popen_attempted":True,"returned":False}
    result["steps"].append(row);save()
    try:
        with (out/(name+".stdout")).open("xb") as stdout,(out/(name+".stderr")).open("xb") as stderr:
            proc=subprocess.run(args,stdin=subprocess.DEVNULL,stdout=stdout,stderr=stderr,timeout=10,check=False)
        row["returned"]=True;row["returncode"]=proc.returncode
        row["stdout"]=(out/(name+".stdout")).read_text()
        row["stderr"]=(out/(name+".stderr")).read_text()
        if proc.returncode:raise RuntimeError(name+" failed")
        return row["stdout"]
    finally:
        save()
save()
try:
    if result["platform"]!="Linux" or result["machine"]!="x86_64":
        raise RuntimeError("Frozen archive and fixtures require Linux x86_64")
    listed=command("toolchain_list",[str(cargo_bin/"rustup"),"toolchain","list"])
    if not any(line.startswith("1.95.0-") for line in listed.splitlines()):
        raise RuntimeError("Rust 1.95.0 is not already installed; no auto-install")
    rust=command("rust_version",[str(cargo_bin/"rustc"),"+1.95.0","--version"])
    cargo=command("cargo_version",[str(cargo_bin/"cargo"),"+1.95.0","--version"])
    components=command("installed_components",[str(cargo_bin/"rustup"),"component","list","--installed","--toolchain","1.95.0"])
    if not rust.startswith("rustc 1.95.0") or not cargo.startswith("cargo 1.95.0"):
        raise RuntimeError("Exact tool versions differ")
    rows=components.splitlines()
    missing=[name for name in ("cargo","rustc","rust-std","clippy","rustfmt")
             if not any(line==name or line.startswith(name+"-") for line in rows)]
    result["missing_components"]=missing
    if missing:raise RuntimeError("Frozen toolchain components unavailable")
    if result["disk_free_bytes"]<6442450944:raise RuntimeError("Unchanged 6 GiB admission minimum")
    result["nextest_archive_required"]={"bytes":11729134,"sha256":"38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"}
    result["accepted"]=True
except BaseException as exc:
    result["failures"].append({"type":type(exc).__name__,"message":str(exc)})
finally:
    result["elapsed_seconds"]=time.monotonic()-began
    save();print(json.dumps(result),flush=True)
raise SystemExit(0 if result["accepted"] else 1)
