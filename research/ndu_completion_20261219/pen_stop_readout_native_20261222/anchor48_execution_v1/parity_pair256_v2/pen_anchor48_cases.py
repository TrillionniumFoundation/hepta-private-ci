"""One corrected pair256 saved-word parity; four passed cases and old tests are not replayed."""
from pathlib import Path
from hashlib import sha256
import json
import os
import re
import stat
import byte_inputs as bio
import worker_checks as checks
import pen_prepare
import pen_readout_cases as prior

NAMES=[
    "policy::stop_readout::anchor48::tests::anchor48_baseline_failure_precedes_checkpoint_and_optional",
    "policy::stop_readout::anchor48::tests::anchor48_optional_head_failure_keeps_complete_pair_and_partial_cost",
    "policy::stop_readout::anchor48::tests::anchor48_optional_success_changes_only_left_after_durable_baseline",
    "policy::stop_readout::anchor48::tests::anchor48_persistence_failure_never_starts_optional_or_overwrites",
]
LABELS=["anchor48_baseline_failure","anchor48_optional_head_failure",
        "anchor48_optional_success","anchor48_persistence_failure"]
CHILDREN=["baseline_failure","head_failure","success","persistence_failure"]
ALL_NAMES=prior.ALL_NAMES|set(NAMES)
EXTRA=[1,24,48,1,1,48,48,480,480,9,0,0,0,0,0,0,0,0,0,0,0]
ORIGINAL=[24,2,288,576,576,288,288,288,288,960,48,288,288,12,1152]
MODEL_PIN=dict(bytes=10664,sha256="2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74")
HEAD_PIN=dict(bytes=14168,sha256="6a04cd7f1d4b4084f0b4bf687ee8cec529e2e6266b4ab2c94b9fb424c4946a27")
REF_PIN=dict(bytes=6914,sha256="d30373ed0e0a000b9b01670d13415b5f6a9fd5ea04845a3792c370edf93367d2")
HEAD_PATH="/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1/stop_readout_run_v1/HEADS.bin"
DATA_SHA="8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85"
STREAM_CAP=1024**2
COLLISION=b"reserved by persistence-failure fixture\n"

def pin(raw): return dict(bytes=len(raw),sha256=sha256(raw).hexdigest())
def parse(raw):
    return json.loads(raw,object_pairs_hook=prior.no_duplicates,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite_JSON_constant")))

def envelope(records,label):
    bio.require(len(records)==2,"two_same_thread_environment_records")
    before,after=records
    common={"schema","phase","label","snapshot","body_started","first_error","work","physical_price"}
    bio.require(set(before)==common and set(after)==common|{"body_complete","same_tid","same_controls",
        "sticky_status_changed"},"same_original_FENV_schema")
    for phase,r,n in (("before",before,1),("after",after,2)):
        bio.require(r["schema"]==prior.ENV_SCHEMA and r["phase"]==phase and r["label"]==label
            and r["first_error"] is None and r["physical_price"] is None
            and r["work"]==dict(samples=n,gettid_calls=n,fegetround_calls=n,stmxcsr_calls=n),
            "explicit_fixed_label_and_environment_work")
        prior.snapshot(r["snapshot"])
    b,a=before["snapshot"],after["snapshot"]
    bio.require(before["body_started"] is False and after["body_started"] is after["body_complete"] is True
        and after["same_tid"] is after["same_controls"] is True
        and a["linux_tid"]==b["linux_tid"] and a["fe_round"]==b["fe_round"]
        and a["control"]==b["control"]
        and after["sticky_status_changed"] is (a["sticky_status"]!=b["sticky_status"]),
        "same_actual_thread_and_controls_sticky_separate")

def capture(raw,index,row,deadline,*,complete):
    bio.require(len(raw)<=STREAM_CAP,"bounded_new_case_stdout")
    lines=raw.decode("utf-8").splitlines(keepends=True)
    bio.require(len(lines)<=1024,"new_case_line_cap")
    clean=[];records=[]
    for line in lines:
        bio.check_time(deadline);at=line.find("{")
        if at<0: clean.append(line);continue
        prefix,body=line[:at],line[at:].rstrip("\r\n")
        bio.require(prefix in ("","test "+row["name"]+" ... ") and len(body.encode())<=16384
            and len(records)<3,"fixed_case_harness_and_JSON_caps")
        record=parse(body);records.append(record)
        row["records"].append(dict(pin=pin(body.encode()),record=record,accepted=False))
        clean.append(prefix)
    if complete:
        bio.require(len(records)==(3 if index==2 else 2),"fixed_case_record_count")
        envelope([records[0],records[-1]],LABELS[index])
        if index==2:
            r=records[1];wanted=[format(0x3fd0000000000000 if i in (3,9) else 0,"016x") for i in range(10)]
            bio.require(set(r)=={"schema","label","width","actual","expected","equal"}
                and r["schema"]==prior.WORD_SCHEMA and r["label"]=="anchor_fixture_scores"
                and type(r["width"]) is int and r["width"]==64 and r["equal"] is True
                and r["actual"]==r["expected"]==wanted,"ten_constant_head_integer_word_pairs")
        text="".join(clean)
        actual=re.findall(r"(?m)^test ([^\r\n]+) \.\.\.\s*ok$",text)
        bio.require(actual==[row["name"]] and re.search(r"(?m)^running 1 test$",text)
            and re.search(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 19 filtered out;",text),
