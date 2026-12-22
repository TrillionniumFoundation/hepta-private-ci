import collections
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time

BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
SOURCE=BASE/"source"
TARGET=BASE/"target-linux-rust196"
OUT=BASE/"diagnostics"/"cargo-metadata-v1"
OUT.mkdir(exist_ok=False)
env=os.environ.copy()
env.update({"PATH":"/home/qian-qi/.cargo/bin:/usr/local/bin:/usr/bin:/bin",
            "RUSTUP_TOOLCHAIN":"1.96.0-x86_64-unknown-linux-gnu",
            "CARGO_TARGET_DIR":str(TARGET),"CARGO_BUILD_JOBS":"2",
            "TMPDIR":"/tmp/hlc-d01ae8c518bc-v1"})
argv=["/home/qian-qi/.cargo/bin/cargo","metadata","--no-deps","--locked","--offline","--format-version","1"]
started=time.time()
p=subprocess.run(argv,cwd=SOURCE/"codex-rs",env=env,capture_output=True,timeout=60)
for name,data in (("stdout.json",p.stdout),("stderr.txt",p.stderr)):
    with (OUT/name).open("xb") as out:
        out.write(data)
record={"schema":"linux_readonly_actual_cargo_metadata_v1","argv":argv,"cwd":str(SOURCE/"codex-rs"),
        "exit_code":p.returncode,"wall_seconds":time.time()-started,
        "explicit_environment":{k:env[k] for k in ("RUSTUP_TOOLCHAIN","CARGO_TARGET_DIR","CARGO_BUILD_JOBS","TMPDIR")},
        "stdout_bytes":len(p.stdout),"stdout_sha256":hashlib.sha256(p.stdout).hexdigest(),
        "stderr_bytes":len(p.stderr),"stderr_sha256":hashlib.sha256(p.stderr).hexdigest(),
        "compiler_or_test_run":False,"source_mutations_requested":False}
if p.returncode==0:
    m=json.loads(p.stdout)
    record["metadata_top_level_keys"]=sorted(m)
    record["workspace_root"]=m.get("workspace_root")
    record["target_directory"]=m.get("target_directory")
    record["build_directory"]=m.get("build_directory")
    record["packages"]=len(m.get("packages",[]))
    record["workspace_members"]=len(m.get("workspace_members",[]))
    roots=set(str(x) for x in (m.get("build_directory"),m.get("target_directory")) if x)
    observations=[]
    prefixes=("codex_hepta_infer_worker_host-","cell_circuit_route-","decision_replay_binding-",
              "native_terminal_capture_driver-","native_terminal_capture_durable_driver-",
              "native_terminal_capture_durable_history-")
    for name in sorted(roots):
        root=Path(name)
        value={"root":name,"exists":root.is_dir()}
        if root.is_dir():
            value["root_entries"]=sorted(x.name for x in root.iterdir())[:100]
            for rel in ("debug",".fingerprint","debug/.fingerprint","debug/deps"):
                path=root/rel
                item={"exists":path.is_dir()}
                if path.is_dir():
                    entries=list(path.iterdir())
                    item["entries"]=len(entries)
                    if rel=="debug/deps":
                        item["suffix_counts"]=dict(collections.Counter(x.suffix or "<no suffix>" for x in entries if x.is_file()))
                        item["selected_test_candidates"]=[]
                        for f in sorted(entries):
                            if f.is_file() and f.name.startswith(prefixes):
                                st=f.stat()
                                with f.open("rb") as reader:
                                    magic=reader.read(4).hex()
                                item["selected_test_candidates"].append({"name":f.name,"bytes":st.st_size,"executable":bool(st.st_mode&stat.S_IXUSR),"elf_magic":magic})
                value[rel]=item
        observations.append(value)
    record["directory_observations"]=observations
with (OUT/"METADATA_OBSERVATION.json").open("x") as out:
    json.dump(record,out,ensure_ascii=False,indent=2)
    out.write("\n")
print(json.dumps(record,indent=2))
raise SystemExit(p.returncode)
