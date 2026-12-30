"""Cross-check retained public digests and output summaries, not a HIA verifier."""
from hashlib import sha256
import json
from make_hia import HERE, check
from prove import proof


def get(name):
    return json.loads((HERE/name).read_bytes())


def confirm():
    native, panels, symbolic = get("NATIVE.json"),get("CHECK.json"),get("PROOF.json")
    check(proof()==symbolic,"symbolic results")
    for key, values in panels["files"].items():
        check(sha256((HERE/(key+".json")).read_bytes()).hexdigest()==values,"source")
    for key,s in native["summaries"].items():
        for arm,rec in s["arms"].items():
            program=arm if key=="whole" else key+arm
            original=panels["files" if key=="whole" else "split_files"][program]
            check(original==rec["program"]==symbolic[program]["program"],"HIA source identity")
            for claim in ("core_admission","encoding_check"):
                check(rec["claims"][claim]["status"]=="proved","scope")
        if "evaluation" in s:
            ev=s["evaluation"]
            ref=panels["workloads"][key]
            check(ev["complete"] and not ev["adopted"],"evaluation scope")
            for k,arm in (("baseline","base"),("candidate","shared")):
                check(s["arms"][arm]["claims"]["lowering_refinement"]["status"]=="proved","native claim")
                z=ev[k]
                check(z["artifact"]==s["arms"][arm]["artifact"],"artifact")
                check(z["complete"] and z["n"]==ref["n"] and z["mismatch"]==0 and
                      z["zero_values"]==ref["refusals"] and z["output_digest"]==ref["output_digest"],
                      "measurement summary")
    check(panels["valid_events"]==86044 and len(symbolic)==18,"test inventory")
    return dict(native_eval_groups=sum("evaluation" in s for s in native["summaries"].values()),
                symbolic_programs=len(symbolic),negative_cases=sum(panels["rejected"].values()))


if __name__=="__main__":
    print(json.dumps(confirm()))
