"""Bind one original systemd invocation before releasing the worker handshake."""
import os
from pathlib import Path
import resource
import signal
import time
import traceback
import custody as C
import source_guard as Q
import clock_common as K
import prepare
import retained_service as R

def main(capsule,msha):
    started=time.monotonic()
    capsule,_,binding,protocol=K.load_capsule(capsule,msha);a=K.actions(binding)
    work=prepare.work_for(a,binding);root=work/"evidence"
    C.write_new(root/"SINGLE_DISPATCH_LOCK",b"one original clock4 qualification\n")
    frozen=C.strict(C.read(root/"FROZEN_ENVIRONMENT.private.json",4*C.MiB))
    C.save(root/"LAUNCH_ENVIRONMENT_BEFORE.json",prepare.audit_environment(frozen))
    signal.signal(signal.SIGALRM,signal.SIG_DFL);signal.signal(signal.SIGXCPU,signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,{signal.SIGALRM,signal.SIGXCPU})
    C.need(not ({signal.SIGALRM,signal.SIGXCPU}&signal.pthread_sigmask(signal.SIG_BLOCK,set())),"unmasked original controller CPU and observer signals")
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_AS,(2*C.GiB,2*C.GiB))
    resource.setrlimit(resource.RLIMIT_CPU,(600,650))
    R.C=C;R.WORK=root;R.STATE={"actions":a,"tools":frozen["tools"],"environment":frozen["environment"]}
    s=R.STATE;s["unit"]=work.name
    s["description"]="Hepta clock4 "+a["run_id"]+" "+msha
    s["cgroup"]="/system.slice/"+s["unit"]+".service"
    absent=R.show("unit_before_creation");s["unit_before_creation"]=absent
    C.need(absent["LoadState"]=="not-found" and absent["MainPID"]=="0" and absent["InvocationID"]=="",
           "new original unit only, never another attempt")
    for name in ("WORKER.stdout","WORKER.stderr"):C.write_new(root/"control"/name,b"")
    props={"Description":s["description"],"RemainAfterExit":"yes","MemoryMax":str(12*C.GiB),
        "MemorySwapMax":"0","TasksMax":"4096","CPUQuota":"200%","CPUQuotaPeriodSec":"100ms",
        "RuntimeMaxSec":"7200","TimeoutStopSec":"5","KillMode":"control-group","OOMPolicy":"stop",
        "StandardOutput":"append:"+str(root/"control/WORKER.stdout"),
        "StandardError":"append:"+str(root/"control/WORKER.stderr")}
    argv=[R.tool("sudo"),"-n","--",R.tool("systemd-run"),"--quiet","--service-type=exec",
        "--unit="+s["unit"],"--uid="+str(os.getuid()),"--gid="+str(os.getgid()),"--working-directory="+str(work)]
    argv += ["--property="+k+"="+v for k,v in props.items()]
    argv += ["--",R.tool("env"),"-i"]+[k+"="+v for k,v in sorted(frozen["environment"].items())]
    argv += [R.tool("python3"),"-I","-S","-B",str(capsule/"controls/entry.py"),
        "worker",str(capsule),msha]
    s["service_start_argv"]=argv;s["service_properties"]=props
    C.save(root/"control/SERVICE_INTENT.private.json",{"argv":argv,"actions":a,"capsule_sha256":msha,
        "limits":props,"automatic_retries":0,"bound_before_clock_test_release":True})
    failure=None
    try:
        s["service_start_attempted"]=True
        result,_,_=R.command(argv,"start_original_service",seconds=8,cap=65536)
        s["service_start_result"]=result;C.need(result["exit_code"]==0,"actual original service start")
        before=R.show("original_running_identity");R.identity(before);s["unit_before"]=before
        C.need(before["MainPID"].isdecimal() and int(before["MainPID"])>0 and
            before["ActiveState"]=="active" and before["SubState"]=="running","actual running original leader")
        R.PIDFD=os.pidfd_open(int(before["MainPID"]),0)
        fdinfo=C.read_kernel("/proc/self/fdinfo/"+str(R.PIDFD)).decode()
        s["pidfd_fdinfo_before"]=fdinfo
        C.need(next((x.split(":",1)[1].strip() for x in fdinfo.splitlines() if x.startswith("Pid:")),None)==
            before["MainPID"],"actual original kernel task")
        cgroup=C.read_kernel("/proc/"+before["MainPID"]+"/cgroup").decode();s["worker_process_cgroup"]=cgroup
        C.need(cgroup.splitlines()==["0::"+s["cgroup"]],"original unified cgroup")
        C.need(before["RemainAfterExit"]=="yes" and before["KillMode"]=="control-group" and
            before["OOMPolicy"]=="stop" and before["MemoryMax"]==str(12*C.GiB) and
            before["MemorySwapMax"]=="0" and before["TasksMax"]=="4096" and
            R.usec(before["RuntimeMaxUSec"])==7200000000 and R.usec(before["TimeoutStopUSec"])==5000000 and
            R.usec(before["CPUQuotaPerSecUSec"])==2000000 and R.usec(before["CPUQuotaPeriodUSec"])==100000,
            "actual service ceilings")
        R.capture_original_cgroup();s["cgroup_limits"]=R.group_limits()
        C.need(s["cgroup_limits"]=={"memory.max":str(12*C.GiB),"memory.swap.max":"0","pids.max":"4096",
            "cpu.max":"200000 100000"},"actual kernel cgroup limits")
        C.save(root/"ORIGINAL_SERVICE_PERMIT.json",{"main_pid":int(before["MainPID"]),"invocation_id":s["invocation"],
            "manifest_sha256":msha,"observed_running":True,"cgroup_capture":s["cgroup_capture"]})
        last_log_scan=0.0
        while not C.pidfd_ready(R.PIDFD):
            C.need(time.monotonic()-started<7220,"bounded observation of the original service")
            for name in ("WORKER.stdout","WORKER.stderr"):
                C.need((root/"control"/name).stat().st_size<=32*C.MiB,"worker stream cap")
            if time.monotonic()-last_log_scan>=5:
                K.log_bounds(root);K.free_guard(root);last_log_scan=time.monotonic()
            time.sleep(.2)
        s["main_pidfd_exited"]=True;settle=time.monotonic();after=None
        for index in range(10):
            after=R.show("original_terminal_"+str(index))
            R.identity(after,permit_empty=True,label="original_terminal_"+str(index))
            if after["MainPID"]=="0":break
            C.need(time.monotonic()-settle<2,"actual terminal publication bound");time.sleep(.05)
        s["unit_after_main"]=after
        C.need(after["MainPID"]=="0" and after["ExecMainPID"]==before["MainPID"] and
            after["ActiveState"]=="active" and after["SubState"]=="exited" and after["ExecMainCode"]=="1" and
            after["ExecMainStatus"]=="0" and after["Result"]=="success","actual original service exit0")
        C.need(after["CPUUsageNSec"].isdecimal() and int(after["CPUUsageNSec"])<=14400*10**9,
            "aggregate service CPU ceiling, not only per-child rlimit")
        s["cgroup_before_stop"]=R.group_events("before_stop")
        C.need(s["cgroup_before_stop"]["original_group_empty"] is True,"no original descendants at success")
        result=C.strict(C.read(root/"WORKER_RESULT.json",4*C.MiB))
        saved=C.strict(C.read(root/"SAVED_REVIEW_RESULT.json",8*C.MiB))
        C.need(result["status"]==saved["status"]=="passed" and result["clock_tests"]==saved["clock_tests"]==7 and
            result["ordinary_default_lib_builds_completed"]==1 and result["test_runner_invocations"]==1 and
            result["nextest_list_invocations"]==1 and saved["full_test_ELF_verified"] is True,
            "complete actual seven clock tests plus ordinary lib and original byte review")
        for name in ("HIA_B3_builds","application_ACT_forecast_prior_calls","worker_dispatches","owner_adoptions","automatic_retries"):
            C.need(type(result[name]) is int and result[name]==0,"clock-only zero counter "+name)
    except BaseException as error:
        failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    finally:
        if s.get("service_start_attempted"):
            try:
                if s.get("invocation") is None:R.identity(R.show("failed_start_reconciliation"))
                R.stop_original()
            except BaseException as error:
                s["service_cleanup_error"]={"type":type(error).__name__,"message":str(error)}
                C.save(root/"SERVICE_CLEANUP_FAILURE.json",s["service_cleanup_error"])
        if R.PIDFD is not None:os.close(R.PIDFD);R.PIDFD=None
        if R.CGFD is not None:os.close(R.CGFD);R.CGFD=None
        C.save(root/"ORIGINAL_SERVICE_CONTROL.private.json",s,16*C.MiB)
    try:C.save(root/"LOG_BOUNDS_FINAL_OUTER.json",K.log_bounds(root))
    except BaseException as error:
        if failure is None:failure={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
    accepted=(failure is None and s.get("systemd_scope_closed") is True and s.get("service_cleanup_error") is None)
    C.save(root/"OUTER_RESULT.json",{"schema":"hepta.clock4.outer-result.r0","accepted":accepted,"operation_mode":"clock4-qualification",
        "failure":failure,"original_unit":s["unit"],"original_invocation":s.get("invocation"),
        "cgroup_observed_empty":s.get("cgroup_observed_empty") is True,"elapsed_seconds":time.monotonic()-started,
        "final_authority_requires_original_Actions_run_job_upload":True})
    C.fsync_dir(root/"control");C.fsync_dir(root)
    C.need(accepted and time.monotonic()-started<7250,"closed original service acceptance including final fsync")
