"""Observe the Linux restrictions without activating the test binary."""
import json,subprocess,sys
from pathlib import Path
import reg109_relay
from sample_peer_profile import REQUIRED
from lineage_source import check,digest,wire


def verify():
    cfg=dict(build=str(Path.cwd()),program="codex_hepta_agentd-0000000000000000",
             variant=1,ix=6,images=True,label="dry")
    result={}
    for role in ("actor","scorer"):
        flags=reg109_relay.route(cfg,role)
        check((" --setenv=HEPTA_PUBLISHED_TEST_PAIR=1 " in " ".join(flags))==(role=="actor"))
        cmd=flags[:flags.index("reg109_peer.py")]
        script="""import os
from sample_peer_profile import scope,REQUIRED
from lineage_source import wire
import sys
sys.stdout.buffer.write(wire([sorted(os.sched_getaffinity(0)),{k:(scope()/k).read_text().strip() for k in REQUIRED}]))"""
        proc=subprocess.run(cmd+["-c",script],capture_output=True,timeout=45)
        check(proc.returncode==0)
        output=json.loads(proc.stdout)
        check(output==[[1],REQUIRED])
        result[role]=output
    return dict(checks=result,files={f.name:digest(f.read_text()) for f in sorted(Path.cwd().glob("*.py"))})


if __name__=="__main__":
    sys.stdout.buffer.write(wire(verify()))
