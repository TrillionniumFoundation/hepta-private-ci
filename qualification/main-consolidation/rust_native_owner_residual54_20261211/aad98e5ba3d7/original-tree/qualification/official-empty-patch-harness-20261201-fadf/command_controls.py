"""Real owned subprocess controls; no Docker, task, model or network calls."""
import json
import os
from pathlib import Path
import sys
import time

from host_commands import CommandOwner, require, save_json


def main():
    output = Path(sys.argv[1]).resolve()
    output.mkdir(mode=0o700)
    environment = {key:os.environ[key] for key in ["PATH","LD_LIBRARY_PATH","LANG"] if key in os.environ}
    owner = CommandOwner(output/"commands",environment,time.monotonic()+15)
    controls = []
    status = "FAILED"
    try:
        actual = owner.run("normal",[sys.executable,"-c","print('recorded')"],output)
        require(actual==b"recorded\n" and owner.records[-1]["returncode"]==0,"real normal output/exit")
        require(isinstance(owner.records[-1]["wait4"]["cpu_user_ns"],int),"real wait4 observation")
        controls.append("normal_output_and_wait4")
        try:
            owner.run("nonzero",[sys.executable,"-c","raise SystemExit(3)"],output)
        except RuntimeError:
            require(owner.records[-1]["returncode"]==3,"actual nonzero rejected")
        else:
            raise RuntimeError("nonzero was accepted")
        controls.append("nonzero_is_not_success")
        owner.run("signal",[sys.executable,"-c","import os,signal; os.kill(os.getpid(),signal.SIGTERM)"],
                  output,accepted=(-15,))
        require(owner.records[-1]["returncode"]==-15,"signal exit retained")
        controls.append("signal_exit_retained")
        try:
            owner.run("timeout",[sys.executable,"-c","import time; time.sleep(3)"],output,timeout=0.1)
        except RuntimeError:
            require(owner.records[-1]["owned_group_killed"] and owner.records[-1]["returncode"]==-9,
                    "actual timeout kills and reaps owned child")
        else:
            raise RuntimeError("timeout was accepted")
        controls.append("timeout_owned_group_reaped")
        try:
            owner.run("output-bound",[sys.executable,"-c","import os; os.write(1,b'x'*(4*1024**2+2))"],output)
        except RuntimeError:
            require(owner.records[-1]["stdout_bytes"]==4*1024**2+1,"actual bounded output prefix retained")
        else:
            raise RuntimeError("excess output was accepted")
        controls.append("output_cap_preserves_actual_prefix")
        code = "import subprocess,sys; subprocess.Popen([sys.executable,'-c','import time; time.sleep(3)']); print('parent-exited')"
        try:
            owner.run("inherited-pipe",[sys.executable,"-c",code],output,timeout=0.3)
        except RuntimeError:
            require(owner.records[-1]["returncode"]==0 and owner.records[-1]["owned_group_killed"]
                    and owner.records[-1]["state"]=="FAILED_OR_UNKNOWN"
                    and owner.records[-1]["leader_exit_observed_without_reaping"]
                    and owner.records[-1]["waitid_exit"]["reaped"] is False,
                    "parent exit cannot release the leader before incomplete-group cleanup")
        else:
            raise RuntimeError("unfinished inherited pipe was accepted")
        controls.append("parent_zero_does_not_hide_incomplete_group")
        status = "OWNED_SUBPROCESS_CONTROLS_PASS"
    finally:
        report = {"status":status,"controls_passed":len(controls),"controls":controls,
                  "records":owner.records,"task_calls":0,"docker_calls":0,"model_calls":0,"network_calls":0}
        save_json(output/"RESULT.json",report)
        print(json.dumps({key:report[key] for key in ["status","controls_passed","task_calls","docker_calls"]}))
    return 0 if status=="OWNED_SUBPROCESS_CONTROLS_PASS" else 1


if __name__=="__main__":
    raise SystemExit(main())
