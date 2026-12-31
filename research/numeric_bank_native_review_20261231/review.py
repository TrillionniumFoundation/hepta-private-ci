"""Reaggregate captured native calls with independent admission and Fraction math."""
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import numpy as np
from research.native_review_20261231.review import D, Q, digest, oracle


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def admit(raw, profile):
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:
        arrays={n:z[n] for n in ("prior","transition","emission","readout")}
        meta=json.loads(z["metadata"].tobytes())
    h=hashlib.sha256(meta["schema"].encode())
    words=b""
    for name,a in arrays.items():
        assert a.dtype == np.dtype("<f4")
        h.update(name.encode()+str((a.shape,a.dtype.str)).encode()+a.tobytes())
        words+=a.tobytes()
    assert h.hexdigest() == meta["identity"] == profile["model_id"]
    assert digest(words) == profile["raw_f32_sha256"]
    prior=[F.from_float(float(x)) for x in arrays["prior"].ravel()]
    total,k=sum(prior),len(prior)//2
    normalized=[x/total for x in prior]
    quantized=[int(Q*x) for x in normalized]
    genesis=b"RQ30"+struct.pack("<II",k,0)+struct.pack("<"+"I"*(2*k),*quantized)
    assert genesis.hex() == profile["genesis_hex"]
    admission=profile["admission"]
    assert admission["prior_q30_words"] == quantized
    assert admission["normalized_prior_fractions"] == list(map(str,normalized))
    assert admission["initial_mass_deficit_units"] == Q-sum(quantized)
    assert admission["prior_floor_residual_units"] == [str(Q*x-q) for x,q in zip(normalized,quantized)]
    parameters=[]
    config=b"RQ16"+struct.pack("<II",k,0)
    for t,e in zip(arrays["transition"],arrays["emission"]):
        p,hazard=int(F.from_float(float(e[1,0]))*D),int(F.from_float(float(t[1,0]))*D)
        assert np.array_equal(t,np.array([[D-hazard,hazard],[hazard,D-hazard]])/D)
        assert np.array_equal(e,np.array([[D-p,p],[p,D-p]])/D)
        parameters.append((p,hazard)); config+=struct.pack("<II",p,hazard)
    assert config.hex() == profile["config_hex"]
    readout=np.zeros((2,2*k)); readout[0,::2],readout[1,1::2]=1,1
    assert np.array_equal(arrays["readout"],readout)
    denominator=math.lcm(*(x.denominator for x in prior))
    return config,genesis,[int(x*denominator) for x in prior],parameters,dict(k=k,f32_words=len(words)//4,genesis_mass_deficit=Q-sum(quantized))


def review(root):
    source=root/"evidence/numeric-bank-native-run01"
    read=lambda name:json.loads((source/name).read_text())
    protocol,calls,result,traces=[read(n) for n in ("PROTOCOL.json","NATIVE_CALLS.json","RESULT.json","TRACES.json")]
    assert digest((source/"PROTOCOL.json").read_bytes()) == result["protocol_sha256"]
    assert len(calls) == protocol["planned_forward_calls"] == 80
    assert protocol["planned_cold_calls"] == 1
    payloads,references={},0
    for name in ("MAIN_BUFFER_PAYLOADS.json","COLD_BUFFER_PAYLOADS.json"):
        record=read(name)
        assert record["references"] == 2*record["owned_calls"]
        references+=record["references"]
        for key,value in record["payloads"].items():
            raw=bytes.fromhex(value)
            assert digest(raw) == key and (key not in payloads or payloads[key] == raw)
            payloads[key]=raw
    returned_unique=len(payloads)
    exact_error,component,l1,readout_errors,deficits,outputs,admissions=0.,[],[],[],[],[],{}
    for name,profile in protocol["profiles"].items():
        raw=(source/name).read_bytes()
        assert digest(raw) == profile["npz_sha256"] == result["admitted_weights"][name]
        config,genesis,exact,parameters,admissions[name]=admit(raw,profile)
        payloads[digest(config)],payloads[digest(genesis)]=config,genesis
        before,k=genesis,len(parameters)
        assert len(traces[name]) == len(profile["observations"])
        for cursor,(observed,trace) in enumerate(zip(profile["observations"],traces[name]),1):
            actual=bytes.fromhex(trace["state_hex"])
            assert oracle(config,before,(observed+1)//2) == (0,actual)
            assert trace["cursor"] == cursor and trace["observation"] == observed
            next_exact=[]
            for j,(p,hazard) in enumerate(parameters):
                a,b=exact[2*j:2*j+2]
                ta,tb=(a,b) if cursor == 1 else ((D-hazard)*a+hazard*b,hazard*a+(D-hazard)*b)
                next_exact.extend((ta*(p if observed == 1 else D-p),tb*(D-p if observed == 1 else p)))
            exact=next_exact
            denominator=sum(exact)
            floating=trace["f64_joint"]
            exact_error=max(exact_error,max(abs(float(F(x,denominator))-y) for x,y in zip(exact,floating)))
            integer=struct.unpack_from("<"+"I"*(2*k),actual,12)
            errors=[abs(x/Q-y) for x,y in zip(integer,floating)]
            values=[sum(integer[s::2])/Q for s in (0,1)]
            assert max(abs(math.fsum(floating[s::2])-trace["f64_readout"][s]) for s in (0,1)) <= 2e-15
            err=max(abs(x-y) for x,y in zip(values,trace["f64_readout"]))
            assert values == trace["raw_readout"] and max(errors) == trace["max_f64_abs_error"]
            assert math.fsum(errors) == trace["f64_l1_error"] and err == trace["readout_max_abs_error"]
            assert Q-sum(integer) == trace["mass_deficit_units"]
            assert trace["sign_equal"] and ((values[0]>values[1]) == (trace["f64_readout"][0]>trace["f64_readout"][1]))
            deficits.append(Q-sum(integer)); component.append(max(errors)); l1.append(math.fsum(errors)); readout_errors.append(err)
            outputs.append(digest(actual)); before=actual
        assert read(name+".state.json")["payload_hex"] == before.hex()
    assert sorted(outputs) == sorted(call["after"]["sha256"] for call in calls)
    for call in calls:
        config,before,after=[payloads[call[k]["sha256"]] for k in ("config","before","after")]
        assert oracle(config,before,call["observation"]) == (call["status"],after)
        receipt=call["native_receipt"]
        assert receipt["status"] == "returned" and receipt["termination_confirmed"] is True
        assert receipt["values"] == [0] and receipt["artifact"]["sha256"] == result["native_image"]["sha256"]
        for item,payload in zip(receipt["buffers"],(config,after)):
            assert item["sha256"] == digest(payload) and item["byte_length"] == len(payload)
    cold=read("COLD_RESULT.json")
    config,before,after=[payloads[cold[k]] for k in ("config_id","before_state_sha256","after_state_sha256")]
    assert oracle(config,before,1) == (0,after)
    checkpoint=(source/"cold.final.state.json").read_bytes()
    assert digest(checkpoint) == cold["checkpoint_sha256"] and json.loads(checkpoint)["payload_hex"] == after.hex()
    assert cold["owned_native_calls"] == 1 and cold["native_receipt"]["termination_confirmed"]
    assert cold["native_receipt"]["artifact"]["sha256"] == result["native_image"]["sha256"]
    runtime=read("RUNTIME.json")
    assert digest(canonical(runtime["record"])) == runtime["runtime_id"] == cold["runtime_id"] == result["runtime_id"]
    for directory in ("native_main","native_cold"):
        assert digest((source/directory/"regime_q30_step.so").read_bytes()) == result["native_image"]["sha256"]
        assert digest((source/directory/"regime_q30_step.hepta").read_bytes()) == result["native_source"]["sha256"]
        closure=read(directory+"/closed.json")
        assert closure["closed"] is True and closure["active"] == closure["blocked"] == []
    for name,expected in protocol["previous_qualification_manifest"].items():
        assert digest((root/name).read_bytes()) == expected
    for name,expected in result["sources"].items():
        assert digest((root/"tools/hcsn/numeric_bank_native_20261231"/name).read_bytes()) == expected
    assert max(component) == result["max_f64_abs_error"] <= protocol["component_abs_error_gate"]
    assert max(l1) == result["max_f64_l1_error"] <= protocol["l1_error_gate"]
    assert max(readout_errors) == result["max_readout_abs_error"] <= protocol["readout_abs_error_gate"]
    assert max(deficits) == result["max_mass_deficit_units"] < 128 and exact_error <= 2e-14
    return dict(schema="hepta.numeric-bank-native-independent-review.v1",status="passed",
        original_result_sha256=digest((source/"RESULT.json").read_bytes()),
        captured_main_calls_checked=80,captured_cold_calls_checked=1,
        verified_buffer_references=references,distinct_returned_payloads=returned_unique,
        fraction_integer_mismatches=0,independent_full_F32_admissions=admissions,
        independent_exact_filter_max_error_from_saved_f64=exact_error,
        max_f64_abs_error=max(component),max_f64_l1_error=max(l1),max_readout_abs_error=max(readout_errors),
        max_mass_deficit_units=max(deficits),previous_106_call_sources_and_records_unchanged=True,
        both_native_images_and_source_verified=True,both_owners_closed=True,
        new_native_calls=0,new_scientific_samples=0,reviewer_source_sha256=digest(Path(__file__).read_bytes()),
        reused_fraction_oracle_sha256=digest((root/"research/native_review_20261231/review.py").read_bytes()))


if __name__ == "__main__":
    root=Path(__file__).resolve().parents[2]
    result=review(root)
    (root/"evidence/numeric-bank-native-independent-review.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
    print(json.dumps(result,sort_keys=True))
