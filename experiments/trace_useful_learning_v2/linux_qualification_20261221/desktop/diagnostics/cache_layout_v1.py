import hashlib
import json
import os
from pathlib import Path
import time
import tomllib

BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
SOURCE=BASE/"source"
OUT=BASE/"diagnostics"/"cache-layout-v1.json"
paths=[]
for directory in [SOURCE/"codex-rs",*(SOURCE/"codex-rs").parents]:
    paths.extend((directory/".cargo/config.toml",directory/".cargo/config"))
paths.extend((Path.home()/".cargo/config.toml",Path.home()/".cargo/config"))
seen=set()
records=[]
for path in paths:
    if str(path) in seen:
        continue
    seen.add(str(path))
    item={"path":str(path),"exists":path.is_file()}
    if path.is_file():
        raw=path.read_bytes()
        item.update({"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
        try:
            config=tomllib.loads(raw.decode())
            item["build"]={k:v for k,v in config.get("build",{}).items() if k in ("target-dir","build-dir","jobs")}
            item["unstable"]={k:v for k,v in config.get("unstable",{}).items() if k in ("build-dir",)}
        except (UnicodeDecodeError,tomllib.TOMLDecodeError) as error:
            item["parse_error"]=str(error)
    records.append(item)
env_keys=("CARGO_HOME","CARGO_BUILD_BUILD_DIR","CARGO_BUILD_TARGET_DIR","CARGO_TARGET_DIR")
env={k:os.environ.get(k) for k in env_keys}
candidate_roots=[]
for record in records:
    for k,v in record.get("build",{}).items():
        if k in ("build-dir","target-dir") and isinstance(v,str) and v.startswith("/"):
            candidate_roots.append(v)
for k,v in env.items():
    if k!="CARGO_HOME" and v and v.startswith("/"):
        candidate_roots.append(v)
observations=[]
prefixes=("codex_hepta_infer_worker_host-","cell_circuit_route-","decision_replay_binding-",
          "native_terminal_capture_driver-","native_terminal_capture_durable_driver-",
          "native_terminal_capture_durable_history-")
for raw in sorted(set(candidate_roots)):
    p=Path(raw)
    row={"path":raw,"exists":p.is_dir()}
    if p.is_dir():
        row["root_entries"]=sorted(x.name for x in p.iterdir())[:100]
        dep=p/"debug/deps"
        if dep.is_dir():
            entries=list(dep.iterdir())
            row["deps_entries"]=len(entries)
            row["selected_test_candidates"]=[]
            for f in sorted(entries):
                if f.is_file() and f.name.startswith(prefixes):
                    with f.open("rb") as stream:
                        magic=stream.read(4).hex()
                    row["selected_test_candidates"].append({"name":f.name,"bytes":f.stat().st_size,"elf_magic":magic})
    observations.append(row)
value={"schema":"linux_existing_cargo_layout_readonly_v1","observed_unix_s":time.time(),
       "configuration_scope":"Only current Cargo build-directory/target-directory/jobs fields are retained; no registry credentials or unrelated configuration is emitted.",
       "configs":records,"current_diagnostic_process_env":env,
       "environment_scope":"Current read-only diagnostic environment, not a reconstruction of the terminated process environment.",
       "absolute_configured_roots":observations,
       "rust_commands_executed":[],"mutations":"Only this new diagnostic JSON; source and all caches unchanged."}
with OUT.open("x") as out:
    json.dump(value,out,ensure_ascii=False,indent=2)
    out.write("\n")
print(json.dumps(value,indent=2))
