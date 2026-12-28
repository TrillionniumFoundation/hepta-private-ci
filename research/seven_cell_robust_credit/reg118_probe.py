"""Reproduce the direct or the observed read-only opt-in test against a pinned local model."""
import json,os
from pathlib import Path
import subprocess,sys
from reg118_provider import MODEL,live
from reg118_observe import observe
from contextlib import nullcontext


def run(rs,model,tag,out):
    if tag not in {"direct","observed"}:
        raise ValueError("select direct or observed")
    args=["just","test","-p","codex-hepta-agentd","--cargo-profile","ci-test","--locked","--offline",
          "--run-ignored","ignored-only","--test-threads","1","--retries","0","--success-output","immediate",
          "real_agentd_loopback_provider_read_only_smoke"]
    out.mkdir()
    with live(model,out/"model.log") as port:
        mode=observe(port) if tag=="observed" else nullcontext((port,[]))
        with mode as (address,records):
            env=dict(os.environ,HEPTA_LOCAL_PROVIDER_BASE_URL=f"http://127.0.0.1:{address}/v1",
                     HEPTA_LOCAL_PROVIDER_MODEL=MODEL)
            with (out/"cargo.log").open("xb") as f:
                subprocess.run(args,cwd=rs,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    with (out/"records.json").open("x") as dst:
        print(json.dumps(records,separators=(",",":"),sort_keys=True),file=dst)
    if tag=="observed":
        [reply]=records
        if not (reply["exact"] and reply["done_matches"] and reply["message_matches"]
                and reply["tool_calls"]==0 and reply["completed"]==1 and reply["http"]==200):
            raise ValueError("inspect receipt")
    return records


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))))
