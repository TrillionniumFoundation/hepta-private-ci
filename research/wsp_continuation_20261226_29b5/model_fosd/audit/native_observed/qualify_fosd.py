"""Qualify the local-FOSD guard by actual HIA calls and an IEEE-value oracle."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import time
from native_fosd import NativeLocalFOSD, lower_bound_word
CORE_SHA="bbbbfe839da7b85812c8a2269173f68681d3d766573c63a45c05f9010a20380c"
WORKLOAD_SHA="73b50bc6abadc055cfa708ecf67e62225df460c99f14e6f5460f5f7286a24715"
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def value(word): return struct.unpack("<d",struct.pack("<Q",word))[0]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native",type=Path,required=True)
    parser.add_argument("--expected-native-sha256",required=True)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args(); root=Path(__file__).resolve().parent
    start,cpu=time.monotonic(),time.process_time()
    assert sha(root/"LOCAL_FOSD.core.json")==CORE_SHA and sha(root/"WORKLOAD.json")==WORKLOAD_SHA
    cases=json.loads((root/"WORKLOAD.json").read_bytes())["cases"]
    assert len(cases)==309
    exacts=[Fraction(0),Fraction(1),Fraction(-1),Fraction(1,10**500),Fraction(-1,10**500),
            Fraction(1,2**1074),Fraction(-1,2**1074),Fraction(1,10),Fraction(-1,10)]
    rng=random.Random(202612270231)
    exacts += [Fraction(rng.randint(-10**60,10**60),10**rng.randint(1,500)) for _ in range(256)]
    for exact in exacts: assert Fraction.from_float(value(lower_bound_word(exact)))<=exact
    assert lower_bound_word(Fraction(-1,10**500))==(1<<63)+1
    assert lower_bound_word(Fraction(1,10**500))==0
    for lossy in (0.0,-0.0,0.1):
        try: lower_bound_word(lossy)
        except TypeError: pass
        else: raise AssertionError("rounded float accepted as exact bound")
    observations=[]; selected=0
    with NativeLocalFOSD(args.native,args.expected_native_sha256) as gate:
        for index,case in enumerate(cases):
            parent,candidate,cdf_word,mean_word,scope=case["arguments"]
            cdf,mean=value(cdf_word),value(mean_word)
            allow=(parent in (1,2,3) and candidate in (0,4,5) and math.isfinite(cdf)
                   and cdf>=0 and math.isfinite(mean) and mean>0 and scope==1)
            oracle=candidate if allow else parent
            assert case["expected"]["values"]==[oracle]
            actual=gate.select_words(parent,candidate,cdf_word,mean_word,scope)
            assert actual==oracle,("native mismatch",index)
            # Parent-first routing preserves the parent prediction if both action IDs coincide.
            assert (actual!=parent)==allow
            selected+=allow
            observations.append({"index":index,"argument_hex":[f"{x:016x}" for x in case["arguments"]],
                                 "expected_action_decimal":str(oracle),"native_action_decimal":str(actual),"uses_candidate":actual!=parent})
        assert gate.calls==309
    assert sha(args.native)==args.expected_native_sha256
    result={"schema":"hepta.wsp.local-fosd-native-qualification.v1","passed":True,
        "native_execution":True,"native_calls":309,"native_candidate_selections":selected,
        "symbol":"wsp_local_fosd_select","params":["u64"]*5,"returns":["u64"],
        "argument_order":["parent_action","candidate_action","cdf_margin_lower_bits","mean_gain_lower_bits","model_proof_scope"],
        "native_artifact_sha256":args.expected_native_sha256,"core_file_sha256":CORE_SHA,"workload_sha256":WORKLOAD_SHA,
        "source_pins":{n:sha(root/n) for n in ("native_fosd.py","qualify_fosd.py")},
        "action_domain_cases":64,"bound_word_cross_product_cases":196,"scope_action_cases":45,
        "directed_underflow_cases":4,"exact_rational_codec_cases":len(exacts),"rounded_float_inputs_rejected":3,
        "negative_underflow_cannot_pass_as_negative_zero":True,"parent_first_routing_checked":True,
        "observations":observations,"model_pmf_proof_constructed_here":False,"independent_world_law_verified":False,
        "statistical_or_global_authority_granted":False,"production_adoption":False,"checkpoint_writes":0,
        "timing_scope":"qualification body including codec and native calls; process startup excluded",
        "cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-start}
    raw=json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
    args.output.write_bytes(raw)
    print(json.dumps({"path":str(args.output),"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
                      "native_calls":309,"passed":True,"native_candidate_selections":selected,
                      "source_pins":result["source_pins"]},sort_keys=True))
if __name__=="__main__": main()
