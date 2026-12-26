"""Four fixed parser/evidence groups. No bank, original NPZ or model is opened."""
import io
import json
import struct
import zipfile
from nine_checkpoint_words import inspect_npz
from nine_normal_evidence import validate

# Independent fixture layout; no import of the parser's LAYOUT or seal helpers.
EXPECTED=(("stem_w",(4,4,768)),("stem_b",(4,4)),("fusion_w",(5,20)),("fusion_b",(5,)),
 ("head_w0",(16448,16)),("head_b0",(16448,)),("head_w1",(3072,16)),("head_b1",(3072,)),
 ("head_w2",(16000,16)),("head_b2",(16000,)),("head_w3",(12288,16)),("head_b3",(12288,)),
 ("body",(76,)),("adapter",(8,6)),("driver_raw",(2,5)),("actor_w",(15,3)),("actor_b",(3,)),
 ("kernel_weight",(15,2)),("kernel_bias",(2,)))
NAMES=("P01_original_NPY_words_and_signed_zero","R01_wrong_shape",
       "R02_nonfinite_original_word","R03_nonzero_original_exit")

def fixture(*,negative_zero=False,wrong_shape=False,nan=False):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",compression=zipfile.ZIP_STORED) as z:
        for name,shape in EXPECTED:
            count=1
            for n in shape:count*=n
            body=bytes(8*count)
            if name=="fusion_b":
                if negative_zero:body=bytes.fromhex("0000000000000080")+body[8:]
                if nan:body=bytes.fromhex("000000000000f87f")+body[8:]
            declared=(1,5) if wrong_shape and name=="fusion_b" else shape
            text=repr({"descr":"<f8","fortran_order":False,"shape":declared})
            padding=(-((10+len(text)+1)%64))%64
            header=(text+" "*padding+"\n").encode("latin1")
            raw=b"\x93NUMPY\x01\x00"+struct.pack("<H",len(header))+header+body
            info=zipfile.ZipInfo(name+".npy",(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_STORED;info.external_attr=0o600<<16
            z.writestr(info,raw)
    return out.getvalue()

def run(retain,handoff):
    rows=[];counts={"checkpoint_parser_calls":0,"normal_validator_calls":0,
                    "checkpoint_parser_returns":0,"expected_refusals":0,"groups":0}
    raw=fixture()
    retain("pure_parser_request",{"case":NAMES[0],"raw":raw})
    counts["checkpoint_parser_calls"]+=1
    first,first_arrays=inspect_npz(raw)
    counts["checkpoint_parser_returns"]+=1
    retain("pure_parser_return_before_assert",{"case":NAMES[0],"return":first,
        "fusion_b_original_hex":first_arrays["fusion_b"].hex()})
    raw=fixture(negative_zero=True)
    retain("pure_parser_request",{"case":NAMES[0],"raw":raw})
    counts["checkpoint_parser_calls"]+=1
    second,second_arrays=inspect_npz(raw)
    counts["checkpoint_parser_returns"]+=1
    retain("pure_parser_return_before_assert",{"case":NAMES[0],"return":second,
        "fusion_b_original_hex":second_arrays["fusion_b"].hex()})
    flags={"nineteen_arrays":set(first_arrays)=={n for n,_ in EXPECTED},
        "words":first["parameter_words"]==825327 and first["frozen_kernel_words"]==32,
        "positive_zero":first_arrays["fusion_b"]==bytes(40),
        "negative_zero":second_arrays["fusion_b"]==bytes.fromhex("0000000000000080")+bytes(32),
        "other_words_same":all(first_arrays[n]==second_arrays[n] for n,_ in EXPECTED if n!="fusion_b"),
        "owner_changes":first["owner_identity"]!=second["owner_identity"],
        "parameter_changes":first["parameter_identity"]!=second["parameter_identity"],
        "kernel_unchanged":first["kernel_source_id"]==second["kernel_source_id"]}
    row={"case":NAMES[0],"passed":all(flags.values()),"checks":flags}
    retain("pure_group_return_before_assert",row);rows.append(row)
    if not row["passed"]:raise AssertionError(NAMES[0])
    for name,options,phrase in ((NAMES[1],{"wrong_shape":True},"Exact little-endian"),
                                 (NAMES[2],{"nan":True},"Original finite")):
        raw=fixture(**options);retain("pure_parser_request",{"case":name,"raw":raw})
        counts["checkpoint_parser_calls"]+=1;error=None
        try:
            result=inspect_npz(raw)
            retain("unexpected_parser_return_before_assert",{"case":name,"return":result[0]})
        except ValueError as exc:error={"type":type(exc).__name__,"message":str(exc)}
        retain("pure_refusal_return_before_assert",{"case":name,"error":error})
        passed=error is not None and phrase in error["message"]
        row={"case":name,"passed":passed};retain("pure_group_return_before_assert",row);rows.append(row)
        if not passed:raise AssertionError(name)
        counts["expected_refusals"]+=1
    copied=json.loads(json.dumps(handoff))
    status=json.loads(copied["operator_status"]["content"][0]["text"])
    status["exit_code"]=1
    copied["operator_status"]["content"][0]["text"]=json.dumps(status)
    retain("pure_normal_request",{"case":NAMES[3],"value":copied})
    counts["normal_validator_calls"]+=1;error=None
    try:
        result=validate(copied,job=handoff["normal_job"],root=handoff["science_root"][:-8],
            commit=handoff["source_commit"],science=handoff["source_manifest"],
            executor=handoff["execution_manifest"])
        retain("unexpected_normal_return_before_assert",{"case":NAMES[3],"return":result})
    except ValueError as exc:error={"type":type(exc).__name__,"message":str(exc)}
    retain("pure_refusal_return_before_assert",{"case":NAMES[3],"error":error})
    passed=error is not None and "normal success" in error["message"]
    row={"case":NAMES[3],"passed":passed};retain("pure_group_return_before_assert",row);rows.append(row)
    if not passed:raise AssertionError(NAMES[3])
    counts["expected_refusals"]+=1;counts["groups"]=len(rows)
    result={"passed":True,"cases":tuple(rows),"actual_counts":counts,"models":0,
        "bank_reads":0,"original_checkpoint_reads":0,"selector_replays":0,
        "scope":"NPY decoding/domain and original completion refusal; real owner seals must still match the six original checkpoints/reports"}
    retain("pure_qualification_return_before_assert",result)
    return result
