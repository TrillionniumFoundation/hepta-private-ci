"""Pure-stdlib terminal pixel scoring of already committed actual outputs."""
import math
from pathlib import Path
import struct

from shared_capture_joint_v1.prepare_capture_inputs import float32_table
from .bank_io import decoded,digest,identity,read_exact
from .return_contract import (FEATURE_SPEC,SCORE_SPEC,validate_scored_row)
from .policy_inputs import ROW_KEYS

EXPECTED=[("image",3,(1,28,28),3136),("video",4,(1,3,32,32),12288),
    ("video",5,(1,3,32,32),12288),("video",6,(1,3,32,32),12288),
    ("video",7,(1,3,32,32),12288)]

def mse(actual,target):
    if len(actual)!=len(target) or not actual:raise ValueError("equal nonempty element counts")
    if any(not math.isfinite(v) or not 0<=v<=1 for v in (*actual,*target)):
        raise ValueError("actual float32 output and lifted target must be finite unit interval")
    value=math.fsum((p-y)*(p-y) for p,y in zip(actual,target))/len(actual)
    if not math.isfinite(value) or not 0<=value<=1:raise ValueError("bounded terminal MSE")
    return value

def unpack_output(raw,entry):
    if len(raw)!=entry["bytes"] or identity(raw)["sha256"]!=entry["sha256"]:
        raise ValueError("exact emitted segment")
    return struct.unpack("<"+"f"*(len(raw)//4),raw)

def target_values(raw,kind,table):
    values=raw if kind=="image" else bytes(raw[3*(y*32+x)+c] for c in range(3) for y in range(32) for x in range(32))
    return tuple(struct.unpack("<f",table[n])[0] for n in values)

def score_capture(root,summary,terminal,model_generation,observed):
    raw=read_exact(root/summary["directory"]/"CAPTURE_RESULT.json",summary["capture_result"],observed=observed)
    result=decoded(raw);row=terminal.request(summary["request_id"])
    if (result["schema"]!="hepta.shared-conditional-capture-trace.v1" or result["passed"] is not True
            or result["complete"] is not True or result["request"]!={k:row[k] for k in ROW_KEYS}
            or result["model_family_generation"]!=model_generation
            or result["execution_bindings_sha256"]!=digest(result["execution_bindings"])
            or result["execution_bindings_sha256"]!=summary["execution_bindings_sha256"]
            or result["future_target_values_read"] is not False
            or result["output"]!=summary["output"] or result["trace"]!=summary["trace"]):
        raise ValueError("same-capture completed actual result and request binding")
    trace=read_exact(root/summary["directory"]/"TRACE.jsonl",
        {k:summary["trace"][k] for k in ("bytes","sha256")},observed=observed)
    lines=trace.splitlines()
    if (len(lines)!=summary["trace"]["rows"] or not trace.endswith(b"\n")
            or decoded(lines[0])["phase"]!="registered" or decoded(lines[-1])["phase"]!="closed"):
        raise ValueError("complete actual trace endpoints")
    output=read_exact(root/summary["directory"]/"EMISSIONS.f32",
        {k:summary["output"][k] for k in ("bytes","sha256")},observed=observed)
    entries=summary["output"]["entries"]
    if type(entries) is not list or len(entries)!=5 or len(output)!=52288:
        raise ValueError("complete five actual emissions")
    # This is the first target value access. No target reader is used by the collector.
    targets=terminal.targets(summary["request_id"]);table=float32_table()
    scores=[];cursor=0
    for entry,(kind,frame,shape,width) in zip(entries,EXPECTED):
        if (set(entry)!={"kind","frame","offset","shape","encoding","bytes","sha256"}
                or (entry["kind"],entry["frame"],tuple(entry["shape"]),entry["bytes"])!=(kind,frame,shape,width)
                or entry["offset"]!=cursor or entry["encoding"]!="float32-little-endian-C"):
            raise ValueError("exact order, layout and target time of each real output")
        actual=unpack_output(output[cursor:cursor+width],entry);cursor+=width
        target_raw=targets["IMAGE"] if kind=="image" else targets["FUTURE"][(frame-4)*3072:(frame-3)*3072]
        target=target_values(target_raw,kind,table)
        scores.append(mse(actual,target))
    scored=dict(schema="hepta.shared-capture-scored-row.v1",capture_id=row["capture_id"],
        split=row["split"],window_start=0,past_rgb_sha256=row["past_sha256"],
        future_rgb_sha256=row["future_sha256"],model_family_generation=model_generation,
        execution_bindings_sha256=result["execution_bindings_sha256"],feature_schema_digest=digest(FEATURE_SPEC),
        score_rule_digest=digest(SCORE_SPEC),features=row["features"],
        loss_bits=dict(image_mse=struct.pack(">d",scores[0]).hex(),
            video_frame_mse=[struct.pack(">d",v).hex() for v in scores[1:]]),
        output_sha256=dict(image=entries[0]["sha256"],video=[x["sha256"] for x in entries[1:]]),
        trace_sha256=summary["trace"]["sha256"],complete=True)
    return validate_scored_row(scored)
