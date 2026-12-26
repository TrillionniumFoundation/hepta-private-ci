"""Fixed four lifecycle cases and one retained fit0 HEADS parity; no old test replay."""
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
REF_PIN=dict(bytes=3958,sha256="79b62c80cf69928f3bcccf3d9f5ff9f223824a50e481fb1c338d50154e9003c0")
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
            "one_actual_new_test_no_empty_filter")
        row["actual_names"]=actual
        for item in row["records"]: item["accepted"]=True

def directory(path):
    bio.require(path.resolve(strict=True)==path,"canonical_owned_checkpoint_directory")
    st=path.lstat()
    bio.require(stat.S_ISDIR(st.st_mode) and st.st_uid==os.getuid() and st.st_mode&0o7777==0o700,
        "owned_mode0700_checkpoint_directory")
    return list(bio.stamp(st))

def checkpoint_files(output,deadline):
    """Read only five fixed directories and their two fixed names; preserve failure prefixes."""
    files={};roots=[]
    cases=output/"anchor48_cases"
    if os.path.lexists(cases):
        directory(cases);seen=set()
        with os.scandir(cases) as entries:
            for item in entries:
                bio.check_time(deadline)
                bio.require(item.name in CHILDREN and item.name not in seen,"only_four_case_directories")
                seen.add(item.name);roots.append(cases/item.name)
    parity=output/"anchor48_parity"
    if os.path.lexists(parity): roots.append(parity)
    for root in roots:
        before=directory(root);names={}
        with os.scandir(root) as entries:
            for item in entries:
                bio.check_time(deadline)
                bio.require(item.name in ("BASELINE.pending.json","BASELINE.json")
                    and item.name not in names,"only_fixed_baseline_names")
                st=(root/item.name).lstat();meta=list(bio.stamp(st))
                bio.require(stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid()
                    and st.st_mode&0o7777==0o600 and 0<st.st_size<=32768 and st.st_nlink in (1,2),
                    "bounded_regular_private_baseline")
                names[item.name]=meta
        paired=len(names)==2 and all(m[5]==2 for m in names.values())
        if paired:
            bio.require(names["BASELINE.pending.json"]==names["BASELINE.json"],
                "exact_retained_two_name_inode_contract")
        else:
            bio.require(all(m[5]==1 for m in names.values()),"partial_baseline_independent_single_names")
            bio.require("BASELINE.json" not in names or
                root==cases/"persistence_failure","no_single_published_baseline_outside_collision_fixture")
        for name,meta in names.items():
            path=root/name;p,raw,opened=bio.read_file(path,deadline,32768,keep=True,single=not paired)
            bio.require(opened==meta,"checkpoint_opened_same_observed_inode")
            if name=="BASELINE.json" and not paired:
                bio.require(raw==COLLISION,"exact_collision_fixture_retained")
            files[path.relative_to(output).as_posix()]=dict(path=str(path),pin=p,metadata=meta)
        for name,meta in names.items():
            bio.require(list(bio.stamp((root/name).lstat()))==meta,"checkpoint_names_stable_after_full_reads")
        bio.require(directory(root)==before,"checkpoint_directory_unchanged_during_reads")
    return files

def parity_packet(workspace,output,spec,reference_raw,deadline,inputs_before):
    bio.require(pin(reference_raw)==REF_PIN and spec["reference_pin"]==REF_PIN
        and spec["heads"]==dict(path=HEAD_PATH,pin=HEAD_PIN)
        and spec["fit_pair_index"]==0 and spec["deadline_ms"]==60000
        and spec["tail_reserve_ms"]==1000,"frozen_root_fit0_parity_contract")
    reference=parse(reference_raw)
    bio.require(set(reference)=={"schema","fit_pair_index","inputs","input_sha256","heads_sha256",
        "feature_words","left_scores_f64_le","right_original_f32","output_classes","source_pins","extraction"}
        and reference["schema"]=="hepta.pen-anchor48.saved-parity.v1"
        and reference["fit_pair_index"]==0 and reference["heads_sha256"]==HEAD_PIN["sha256"]
        and reference["output_classes"]==[0,0],"original_left_new_head_and_original_right_classes")
    points=reference["inputs"]
    bio.require(type(points) is list and len(points)==2 and
        all(type(row) is list and len(row)==16 and all(type(v) is int and 0<=v<=100 for v in row) for row in points)
        and sha256(bytes(v for row in points for v in row)).hexdigest()==reference["input_sha256"],
        "full_original_fit0_input_words")
    values={}
    for key,path,wanted in (("model",workspace/"codex-rs/hepta-neuron/fixtures/hcsn-pen-phase-v1.bin",MODEL_PIN),
                            ("heads",Path(HEAD_PATH),HEAD_PIN)):
        p,raw,meta=bio.read_file(path,deadline,wanted["bytes"],keep=True)
        bio.require(p==wanted,"fixed_actual_model_or_trained_HEADS")
        inputs_before[str(path)]=dict(pin=p,metadata=meta);values[key]=raw
    parity={k:reference[k] for k in ("input_sha256","heads_sha256","feature_words",
        "left_scores_f64_le","right_original_f32","output_classes")}
    parity["saved_reference_sha256"]=REF_PIN["sha256"]
    packet=dict(schema="hepta.pen-anchor48.input.v1",phase="anchor48",data_sha256=DATA_SHA,
        model=list(values["model"]),inputs=points,heads=list(values["heads"]),
        heads_sha256=HEAD_PIN["sha256"],checkpoint_root=str(output/"anchor48_parity"),
        deadline_ms=60000,tail_reserve_ms=1000,parity=parity)
    raw=(json.dumps(packet,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    bio.require(len(raw)<=262144,"fixed_actual_parity_stdin_bound")
