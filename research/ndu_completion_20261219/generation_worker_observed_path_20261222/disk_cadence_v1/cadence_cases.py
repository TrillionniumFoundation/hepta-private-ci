"""Six finite cadence/pipe cases using the original real owned-child lifecycle."""
import json
import os
from pathlib import Path
import re
import stat
import time

NAMES = ("D01_original_prescan_clock_stalls_large_pipe",
    "D02_completion_clock_drains_same_large_pipes",
    "D03_two_full_samples_have_ten_second_completion_gap",
    "D04_next_command_carries_sample_without_new_peak",
    "D05_actual_command_deadline_reaches_meter",
    "D06_invalid_carried_clock_rejects_before_child")
BULK = """import fcntl,os
caps=[fcntl.fcntl(fd,fcntl.F_GETPIPE_SZ) for fd in (1,2)]
assert all(0<c<=1048576 for c in caps)
os.write(2,('pipe-capacity:%d,%d\\n'%tuple(caps)).encode())
for fd,byte in ((1,b'A'),(2,b'B')):
 data=byte*(2*1024**2)
 while data:
  used=os.write(fd,data); assert used>0; data=data[used:]
"""
PERIODIC = """import os,time
end=time.monotonic()+13
while time.monotonic()<end:
 os.write(1,b'tick\\n'); time.sleep(0.05)
os.write(2,b'done\\n')
"""


class SampleMeter:
    def __init__(self, bio, root, delay, global_deadline):
        self.bio, self.assets, self.delay = bio, root, delay
        self.deadline, self.rows, self.peak = global_deadline, [], 0
        self.last_completed_ns = self.last_completed_source = None
        bio.write_new(root/"scan-marker.bin",b"actual ordinary file\n")

    def sample(self, root, deadline=None, strict=False):
        self.bio.require(Path(root) == self.assets,"fixture_fixed_scan_root")
        active = self.deadline if deadline is None else deadline
        self.bio.require(len(self.rows)<16,"fixture_scan_attempt_cap")
        row = {"started_ns":time.monotonic_ns(),"deadline":active,
               "finished_ns":None,"complete":False,"bytes":0,"entries":0,"first_error":None}
        self.rows.append(row)
        try:
            stop = time.monotonic()+self.delay
            while time.monotonic()<stop:
                self.bio.check_time(active)
                time.sleep(min(0.02,max(0,stop-time.monotonic())))
            for base,dirs,files in os.walk(root,followlinks=False):
                self.bio.check_time(active)
                self.bio.require(not dirs,"fixture_scan_flat_case")
                for name in sorted(files):
                    self.bio.check_time(active)
                    info=(Path(base)/name).lstat()
                    row["entries"] += 1
                    self.bio.require(stat.S_ISREG(info.st_mode) and
                        row["entries"]<=16,"fixture_regular_scan_extent")
                    row["bytes"] += info.st_size
                    self.bio.require(row["bytes"]<=8*1024**2,"fixture_scan_bytes")
            self.bio.check_time(active)
            row["complete"]=True
            self.last_completed_ns=time.monotonic_ns()
            self.last_completed_source={"root":str(root),"sample":len(self.rows),
                "complete":True,"completed_ns":self.last_completed_ns,
                "started_ns":row["started_ns"],"bytes":row["bytes"],
                "scope":"controlled-delay actual fixture-file scan, not seven-root performance"}
            self.peak=max(self.peak,row["bytes"])
            return row["bytes"]
        except BaseException as exc:
            row["first_error"]={"type":type(exc).__name__,"message":str(exc)}
            raise
        finally:
            row["finished_ns"]=time.monotonic_ns()

    def __call__(self, root):
        return self.sample(root)

    def report(self):
        return {"actual_full_scans":self.rows,"peak":self.peak,
                "last_completed_source":self.last_completed_source}


def one(index, row, old, new, bio, output, python, deadline, bounded, pin, work):
    mode=index+1
    case=output/row["name"]
    case.mkdir(mode=0o700)
    delay=1.05 if mode in (1,2) else (2.0 if mode==5 else 0.02)
    meter=SampleMeter(bio,case,delay,deadline)
    if mode==4:
        meter.sample(case,deadline=deadline)
    if mode==6:
        meter.last_completed_ns=time.monotonic_ns()+60_000_000_000
        meter.last_completed_source={"root":str(case),"complete":True,
                                     "completed_ns":meter.last_completed_ns}
    seconds={1:4,2:8,3:18,4:4,5:0.4,6:4}[mode]
    code=BULK if mode in (1,2) else (PERIODIC if mode==3 else
        ("import time; time.sleep(5)" if mode==5 else
         "import os; os.write(1,b'carry\\n'); os.write(2,b'carry\\n')"))
    argv=[str(python),"-I","-S","-B","-c",code]
    env={"PATH":"/usr/bin:/bin","LANG":"C.UTF-8","LC_ALL":"C.UTF-8","PYTHONHASHSEED":"0"}
    command_deadline=min(deadline,time.monotonic()+seconds)
    row.update(command_deadline=command_deadline,nominal_seconds=seconds,
               controlled_scan_delay_seconds=delay)
    returned,error=None,None
    work["owner_calls_started"]+=1
    try:
        returned=(old if mode==1 else new).run(argv,case,env,case,"owned",
            command_deadline,3*1024**2,stderr_limit=3*1024**2,
            disk_root=case,disk_limit=8*1024**2,disk_measure=meter)
        work["owner_calls_returned"]+=1
        work["owner_unmetered_stdout_return_bytes"]+=len(returned["stdout"])
    except BaseException as exc:
        error=exc
    finally:
        row["actual_scan_report"]=meter.report()
        row["caught"]=None if error is None else {"type":type(error).__name__,"message":str(error)}
    receipt_raw=bounded(case/"owned.receipt.json",65536)
    receipt=json.loads(receipt_raw)
    row["receipt"],row["receipt_pin"]=receipt,pin(receipt_raw)
    streams={}
    if receipt["started"]:
        work["actual_child_starts"]+=1
        bio.require(all(receipt[k] is True for k in
            ("wait_returned","waitpid_ECHILD","process_group_absent")) and
            receipt["eof"]=={"stdout":True,"stderr":True} and
            receipt["cleanup_error"] is None,"fixture_real_child_closed")
        for key in ("stdout","stderr"):
            raw=bounded(case/("owned."+key+".bin"),3*1024**2)
            bio.require(pin(raw)=={"bytes":receipt["observed_bytes"][key],
                "sha256":receipt["observed_sha256"][key]} and
                len(raw)==receipt["retained_log_bytes"][key],"fixture_complete_stream_identity")
            streams[key]=raw
    else:
        bio.require(mode==6 and receipt["returncode"] is None and
                    not receipt["wait_returned"],"fixture_only_clock_reject_before_start")
    if mode in (1,5,6):
        bio.require(error is not None and receipt["passed"] is False and
            receipt["first_error"]["message"]==(
            "completed_disk_clock_identity" if mode==6 else "absolute_deadline"),
            "fixture_expected_original_rejection")
    else:
        bio.require(error is None and returned is not None and receipt["passed"] and
                    receipt["returncode"]==0,"fixture_actual_success")
        expected=(json.dumps(returned["receipt"],sort_keys=True,separators=(",",":"),
                             allow_nan=False)+"\n").encode()
        bio.require(expected==receipt_raw and returned["stdout"]==streams["stdout"],
                    "fixture_original_receipt_and_stdout_bytes")

    if mode in (1,2):
        header,rest=streams["stderr"].split(b"\n",1)
        match=re.fullmatch(rb"pipe-capacity:([0-9]+),([0-9]+)",header)
        bio.require(match is not None,"fixture_observed_pipe_capacities")
        row["actual_pipe_capacity"]=[int(x) for x in match.groups()]
        bio.require(all(0<x<=1048576 for x in row["actual_pipe_capacity"]),
                    "fixture_pipe_capacity_bound")
        if mode==1:
            bio.require(len(streams["stdout"])<2*1024**2 and len(meter.rows)>=2,
                        "fixture_original_counterexample")
        else:
            bio.require(streams["stdout"]==b"A"*(2*1024**2) and
                        rest==b"B"*(2*1024**2),"fixture_same_full_pipe_payload")
    if mode==3:
        completed=[r for r in meter.rows if r["complete"]]
        bio.require(len(completed)>=2 and all(
            b["started_ns"]-a["finished_ns"]>=10_000_000_000
            for a,b in zip(completed,completed[1:])) and
            receipt["disk_sampling"]["minimum_start_gap_ns"]>=10_000_000_000,
            "fixture_completion_spacing")
    if mode==4:
        bio.require(len(meter.rows)==1 and receipt["disk_sampling"]["attempted"]==0 and
                    receipt["disk_sampling"]["returned"]==0 and
                    receipt["owned_disk_peak_sampled_bytes"] is None and
                    receipt["disk_sampling"]["carried_source"]==
                    receipt["latest_complete_disk_sample_source"],
                    "fixture_no_cached_sample_as_command_peak")
    if mode==5:
        bio.require(len(meter.rows)==1 and meter.rows[0]["deadline"]==command_deadline and
                    not meter.rows[0]["complete"] and
                    receipt["disk_sampling"]["attempted"]==1 and
                    receipt["disk_sampling"]["returned"]==0 and
                    receipt["owned_disk_peak_sampled_bytes"] is None,
                    "fixture_meter_obeys_actual_command_deadline")
    if mode==6:
        bio.require(not meter.rows and receipt["disk_sampling"]["attempted"]==0,
                    "fixture_no_sample_or_child_after_bad_clock")
    row.update(status="passed",passed=True)
