"""Frozen exact-adapter qualification; no native/model/provider execution."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import traceback
from dataclasses import replace
from fractions import Fraction as F

ROOT = Path(__file__).resolve().parent
MAX = (1 << 64) - 1


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def retain(path, obj):
    raw = (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    if len(raw) > 4 << 20:
        raise ValueError("complete retained output too large")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(raw)


def expired(signum, frame):
    raise TimeoutError("fixed adapter qualification time cap")


def main():
    if len(sys.argv) != 2 or not (sys.flags.isolated and sys.flags.no_site and sys.flags.dont_write_bytecode):
        raise ValueError("isolated frozen invocation required")
    for kind, limits in ((resource.RLIMIT_CPU,(10,15)),(resource.RLIMIT_AS,(256<<20,256<<20)),
                         (resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))):
        resource.setrlimit(kind,limits)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    os.nice(max(0,15-os.getpriority(os.PRIO_PROCESS,0)))
    signal.signal(signal.SIGALRM,expired)
    signal.alarm(30)
    raw = (ROOT/"RUN_FREEZE.json").read_bytes()
    if pin(raw)["sha256"] != sys.argv[1]:
        raise ValueError("freeze changed")
    freeze = json.loads(raw)
    before = {name:pin((ROOT/name).read_bytes()) for name in freeze["files"]}
    if before != freeze["files"]:
        raise ValueError("source changed")
    executable = Path(sys.executable).resolve()
    if str(executable) != freeze["interpreter"]["path"] or pin(executable.read_bytes()) != freeze["interpreter"]["pin"]:
        raise ValueError("interpreter changed")
    retain(ROOT/"START.json",{"freeze":pin(raw),"sources_before":before,"operation_key":freeze["operation_key"]})
    report = {"schema":"hepta.ndu.exact-gate-adapter.fixed37.v1","status":"STARTED","rows":[],
              "native_calls":0,"model_calls":0,"provider_calls":0,"H_calls":0,"sources_before":before,"first_error":None}
    packets = []
    try:
        sys.path.insert(0,str(ROOT))
        from exact_fee_gate_adapter import GateInputs,pack,workload_json,check_return_value
        def values(L=F(3),U=F(1),C=F(1),S=F(1),M=F(0),phase="OUTPUT_UTILITY_SURPLUS"):
            return GateInputs(L,U,C,S,M,"frozen-ndu-utility",phase)
        normal = [
            ("P01",values(),(3,1,1),True),
            ("P02",values(L=F(2)),(2,1,1),False),
            ("P03",values(L=F(0),C=F(0)),(0,1,0),False),
            ("P04",values(L=F(MAX),U=F(0),C=F(MAX-1)),(MAX,0,MAX-1),True),
            ("P05",values(L=F(MAX),U=F(MAX-1)),(MAX,MAX-1,1),False),
            ("P06",values(L=F(MAX),U=F(MAX),C=F(MAX)),(MAX,MAX,MAX),False),
            ("P07",values(F(-1,4),F(-1,2),F(1,8),F(8),F(1)),(6,4,1),True),
            ("P08",values(F(-1,4),F(-1,2),F(1,4),F(8),F(1)),(6,4,2),False),
            ("P09",values(F(299,100),F(1,100),F(1,100)),(2,1,1),False),
            ("P10",values(F(3),F(0),F(0)),(3,0,0),True),
            ("P11",values(F(2**53+1),F(2**53),F(0)),(2**53+1,2**53,0),True),
            ("P12",values(F(10),F(1),F(1),F(1,3)),(3,1,1),True),
            ("P13",values(F(15,256),F(0),F(1,16),F(256),phase="BEFORE_COMMON_LOGCOSH_SETUP_H"),(15,0,16),False),
            ("P14",values(F(15,256),F(0),F(1,32),F(256),phase="BEFORE_COMMON_LOGCOSH_SETUP_H"),(15,0,8),True),
            ("P15",values(F(1,256),F(1,512),F(1,1024),F(1024)),(4,2,1),True),
            ("P16",values(F(-3,8),F(-1,2),F(1,16),F(16),F(1)),(10,8,1),True),
        ]
        for label, inputs, expected_words, expected in normal:
            packet = pack(inputs)
            assert packet.arguments == expected_words and packet.expected() is expected
            margin = inputs.candidate_lower-inputs.baseline_upper-inputs.extra_fee_upper
            encoded = expected_words[0]-expected_words[1]-expected_words[2]
            assert F(encoded)+sum(packet.outward_errors,F(0)) == inputs.scale*margin
            assert not expected or margin > 0
            assert inputs.scale*margin < 3 or expected
            assert all(F(0) <= e < 1 for e in packet.outward_errors)
            joined = check_return_value(packet,{"status":"returned","values":[expected]})
            assert joined["matches_exact_integer_reference"]
            packets.append(packet)
            report["rows"].append({"id":label,"status":"PASS","record":packet.record()})
        sharp = normal[8][1]
        assert sharp.candidate_lower-sharp.baseline_upper-sharp.extra_fee_upper == F(297,100)
        serialized = workload_json(tuple(packets))
        decoded = json.loads(serialized,parse_int=int)
        assert [tuple(c["arguments"]) for c in decoded["cases"]] == [p.arguments for p in packets]
        assert '"arguments":[9007199254740993,9007199254740992,0]' in serialized
        report["workload"] = {"text":serialized,**pin(serialized.encode())}
        base = values()
        refused = [
            ("R01",replace(base,candidate_lower=3),"candidate_lower: exact Fraction required"),
            ("R02",replace(base,scale=True),"scale: exact Fraction required"),
            ("R03",replace(base,extra_fee_upper=F(-1)),"fee must be nonnegative"),
            ("R04",replace(base,scale=F(0)),"scale must be positive"),
            ("R05",replace(base,common_shift=F(-4)),"scaled exact value outside u64 range"),
            ("R06",replace(base,candidate_lower=F(MAX+1)),"scaled exact value outside u64 range"),
            ("R07",replace(base,baseline_upper=F(2*MAX+1,2)),"scaled exact value outside u64 range"),
            ("R08",replace(base,extra_fee_upper=F(2*MAX+1,2)),"scaled exact value outside u64 range"),
            ("R09",replace(base,unit_id=""),"bounded explicit unit identity required"),
            ("R10",replace(base,payment_phase="UNKNOWN"),"explicit supported payment phase required"),
            ("R11",replace(base,candidate_lower=F(1,1<<512)),"candidate_lower: input bit limit"),
            ("R12",{},"exact GateInputs required"),
        ]
        def refuse(label, call, message):
            try:
                call()
            except ValueError as error:
                assert str(error) == message,(label,str(error))
                report["rows"].append({"id":label,"status":"EXPECTED_REFUSAL","class":"ValueError","message":str(error)})
            else:
                raise AssertionError(label+": not refused")
        for label, inputs, message in refused:
            refuse(label,lambda inputs=inputs:pack(inputs),message)
        bad = [
            ("Q01",lambda:workload_json((replace(packets[0],arguments=(False,1,1)),)),"three exact u64 words required"),
            ("Q02",lambda:workload_json((replace(packets[0],arguments=(3,1,2)),)),"gate packet does not match its exact inputs"),
            ("Q03",lambda:workload_json((replace(packets[0],outward_errors=(F(0),F(0),F(1))),)),"gate packet does not match its exact inputs"),
            ("Q04",lambda:check_return_value(packets[0],{"status":"returned","values":[1]}),"one actual Boolean result required"),
            ("Q05",lambda:check_return_value(packets[0],{"status":"returned","values":[False]}),"native return disagrees with exact gate"),
            ("Q06",lambda:check_return_value(packets[0],{"status":"timeout","values":[True]}),"returned result required"),
            ("Q07",lambda:workload_json((replace(packets[10],arguments=(float(2**53+1),float(2**53),0)),)),"three exact u64 words required"),
            ("Q08",lambda:workload_json((packets[5],)*512),"HIA workload byte limit"),
            ("Q09",lambda:workload_json((packets[0],)*513),"bounded tuple of gate packets required"),
        ]
        for label, call, message in bad:
            refuse(label,call,message)
        assert len(report["rows"]) == 37
        report.update(status="PASS",normal_cases=16,expected_refusals=21,
                      observed_true=sum(p.expected() for p in packets),observed_false=sum(not p.expected() for p in packets))
    except BaseException as error:
        report.update(status="FAILED",first_error={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()})
    finally:
        after = {name:pin((ROOT/name).read_bytes()) for name in freeze["files"]}
        report["sources_after"] = after
        if after != before or pin(executable.read_bytes()) != freeze["interpreter"]["pin"]:
            report.update(status="FAILED",source_or_interpreter_changed=True)
        result = retain(ROOT/"RESULT.json",report)
        signal.alarm(0)
        print(json.dumps({"status":report["status"],"rows":len(report["rows"]),"result":result,"first_error":report["first_error"]}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
