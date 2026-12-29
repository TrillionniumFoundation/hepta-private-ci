"""Read-only range-V2 review. Does not rewrite or supersede any release record."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

STAGES = ("just-test","just-fix","build-probe","scientific-qualification")
SEALED = {"FINAL_GATE_RECEIPT.json":"34017639c760954edc23f61da9d2fc91752e4978ff46780d6d5a2736c183c9e7",
          "qualification_v1/QUALIFICATION.json":"e607577e73d4dd4b6234fd8997e26a181134124cb719e10df649c1e1373da776",
          "qualification_v1/RANGE_QUALIFICATION.json":"743e09bbd5a05ca3fdf8eec608d8269eb12368c6c933a711fd53ec2b47880aa8",
          "qualification_v1/OLD_PROFILE_ADMISSION.json":"8aa552f2fe942b5880eca54f7f9a8c657354ee3a1b943bafd5183e79fa015c9d",
          "qualification_v1/INPUTS.json":"6e256d7df0c7bae0244971ee6c023dbcd82a19c2b6a443b63b03c7798aa657e0"}


def check(ok, name):
    if not ok:
        raise ValueError(name)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def identity(path):
    return dict(bytes=path.stat().st_size,sha256=digest(path))


def read(p):
    def pairs(entries):
        check(len(entries)==len(dict(entries)), "duplicate")
        return dict(entries)
    def refuse(_):
        raise ValueError("nonfinite")
    return json.loads(p.read_bytes(),object_pairs_hook=pairs,parse_constant=refuse)


def audit_stages(root):
    for name,h in SEALED.items():
        check(digest(root/name)==h,name)
    gate = read(root/"FINAL_GATE_RECEIPT.json")
    check(gate["schema"]=="hepta.bounded-rust-scientific-pipeline.v1" and gate["stage"]=="range"
          and gate["all_passed"] is False and gate["error_type"]=="AssertionError","history")
    check([s["name"] for s in gate["stages"]]==list(STAGES),"stages")
    frozen = None
    for s in gate["stages"]:
        name = s["name"]
        p = root/(name+".receipt.json")
        check(s["receipt"]==identity(p),"child receipt")
        a = read(p)
        check(a["name"]==name and a["sources_before"]==a["sources_after"] and
              a["source_changed"] is s["source_changed"] is False and a["timed_out"] is False
              and a["scientific_stage"] is (name==STAGES[-1]), "child")
        for status in (a["exit_code"],s["wrapper_exit_code"],s["child_exit_code"]):
            check(type(status) is int and status==0,"child status")
        for channel in ("stdout","stderr"):
            check(a[channel]==identity(root/(name+"."+channel+".log")),"log")
        if frozen is None:
            frozen = a["sources_before"]
        check(frozen and a["sources_before"]==frozen,"freeze drift")
    return len(frozen)


def check_typed(gate,scalar,old):
    check(gate["schema"]=="hepta.moment-ndu-range-v2-qualification.v1" and
          "all_passed" not in gate and gate["passed"] is True and scalar["passed"] is True,
          "range schema or verdict")
    check(len(old)==gate["old_profiles"]==gate["old_profiles_rejected"]==8,"admissions")
    for i,row in enumerate(old):
        check(row["profile_id"]==i and row["rejected"] is True and row["exit_code"]!=0
              and "InvalidProfile" in row["stderr"] and not row["stdout"],"old status")
    check(gate["training_steps"]==scalar["training_steps"]==0 and
          gate["all_roundoff_error_bound"] is scalar["all_roundoff_error_bound"] is None,"scope")
    check(scalar["base_cases"]==len(scalar["base_results"])==256 and scalar["rust_rows"]==832
          and scalar["derivative_checks"]==len(scalar["derivative_results"])==192,"grid")
    check(gate["numerical"]=={k:v for k,v in scalar.items()
          if k not in ("base_results","derivative_results")},"summary")
    base,deriv = scalar["base_results"],scalar["derivative_results"]
    check(all(r["base_id"]==i and r["reference"]["converged"] is True for i,r in enumerate(base)),
          "oracle")
    checks = {k:max(r[k] for r in base) for k in
              ("root_error","mean_error","variance_error","implicit_residual")}
    checks.update(derivative_error=max(r["derivative_error"] for r in deriv),
                  monotonicity_violation=max(0.,-min(r["monotonicity_margin"] for r in deriv)),
                  contraction_violation=max(0.,-min(r["contraction_slack"] for r in deriv)))
    check(checks==scalar["maxima"] and all(math.isfinite(x) and 0<=x<=
          (2e-7 if k=="derivative_error" else 2e-12) for k,x in checks.items()),"maxima")
    return sha256(json.dumps([base,deriv],sort_keys=True,separators=(",",":"),
                             allow_nan=False).encode()).hexdigest()


def analyze(history, current, secondary, external, controls):
    from range_diff import differences
    n = audit_stages(history)
    runs = []
    for folder in (history/"qualification_v1",current):
        full = folder/"QUALIFICATION.json"
        a,b,c = read(folder/"RANGE_QUALIFICATION.json"),read(full),read(folder/"OLD_PROFILE_ADMISSION.json")
        check(a["scalar_result_sha256"]==digest(full),"scalar digest")
        finger = check_typed(a,b,c)
        runs.append(dict(inputs=digest(folder/"INPUTS.json"),old=digest(folder/"OLD_PROFILE_ADMISSION.json"),
                         raw=digest(folder/"RUST_OUTPUT.tsv"),numbers=finger,scalar=digest(full),
                         numeric={k:v for k,v in a["numerical"].items() if k!="elapsed_seconds"}))
    check({k:v for k,v in runs[0].items() if k!="scalar"}==
          {k:v for k,v in runs[1].items() if k!="scalar"},"retained")
    other = read(secondary)
    check(other["new"]["passed"] is True and len(other["old"])==2
          and all(len(old["outcomes"])==8 and all(v["code"]!=0 and v["reason"]=="InvalidProfile"
          for v in old["outcomes"]) for old in other["old"]),"independent review")
    # Keep exact agreement for the independent default environments as a separate verdict.
    check(other["inputs"]==runs[0]["inputs"] and
          other["new"]["maxima"]==runs[0]["numeric"]["maxima"],"independent inputs and maxima")
    original = read(external/"QUALIFICATION.json")
    check(other["new"]=={k:v for k,v in original.items() if k not in ("base_results","derivative_results")},
          "independent report")
    flat = [original["base_results"],original["derivative_results"]]
    check(sha256(json.dumps(flat,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
          ==other["numbers"],"independent full rows")
    check(digest(external/"RUST_OUTPUT.tsv")==runs[0]["raw"],"Rust TSV changed")
    delta = differences(b,original)
    exact = other["numbers"]==runs[0]["numbers"]
    check(exact==(not delta),"field accounting")
    matrix = read(controls)
    check(set(matrix)=={"a","r"},"hosts")
    for host,obs in matrix.items():
        check(set(obs)=={"Haswell","natural"},"replicates")
        check(obs["natural"]["numbers"]==(other["numbers"] if host=="a" else runs[0]["numbers"]),
              "default replicate")
        for key,part in obs.items():
            expected = (other["new"] if host=="a" else runs[0]["numeric"])
            check(part["new"]["executable_sha256"]==expected["executable_sha256"] and
                  part["new"]["passed"] is True and part["inputs"]==other["inputs"] and
                  part["new"]["maxima"]==expected["maxima"] and
                  part["raw"]==runs[0]["raw"] and part["new"]["training_steps"]==0, "replicate")
            check(part["dispatch"]==({"a":"SkylakeX","r":"Cooperlake"}[host]
                  if key=="natural" else "Haswell"),"dispatch")
    fixed = matrix["a"]["Haswell"]["numbers"]==matrix["r"]["Haswell"]["numbers"]
    check(fixed,"controlled comparison")
    return dict(historical_pipeline=False,stages=list(STAGES),frozen_paths=n,
                range_science=True,retained_replay=True,independent_qualification=True,
                exact_default_replication=exact,changed_fields=delta,controls=digest(controls),
                exact_rust_tsv=True,exact_controlled_replication=fixed,
                history=SEALED,retained=runs,secondary=digest(secondary),training_steps=0,
                roundoff_bound=None,approval=False)


if __name__=="__main__":
    print(json.dumps(analyze(*map(Path,sys.argv[1:])),allow_nan=False,
                     sort_keys=True,separators=(",",":")))
