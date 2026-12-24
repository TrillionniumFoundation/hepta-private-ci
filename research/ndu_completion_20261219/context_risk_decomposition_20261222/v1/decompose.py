"""Exact retained interval decomposition; no new models, derivatives or exp/log."""
import hashlib, json, os, stat, sys, time
from pathlib import Path
from fractions import Fraction
ROOT = Path(__file__).resolve().parent
START, CPU = time.monotonic(), time.process_time()
READ_BYTES, READS = 0, []

def need(ok, tag):
    if not ok:
        raise ValueError(tag)

def full(path, pin):
    global READ_BYTES
    need(time.monotonic()-START < 10 and type(pin["bytes"]) is int
         and 0 <= pin["bytes"] <= 131072 and READ_BYTES+pin["bytes"] <= 1048576, "read_budget")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as f:
        a=os.fstat(f.fileno()); raw=f.read(pin["bytes"]+1); b=os.fstat(f.fileno())
    digest=hashlib.sha256(raw).hexdigest()
    need(stat.S_ISREG(a.st_mode) and len(raw)==a.st_size==pin["bytes"]
         and digest==pin["sha256"]
         and (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns)==(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns),
         "complete_unchanged_identity")
    READ_BYTES += len(raw)
    READS.append(dict(path=str(path),bytes=len(raw),sha256=digest))
    return raw

def iv(x):
    need(set(x)=={"lo","hi","denominator_power"} and x["denominator_power"]==160
         and type(x["lo"]) is str and type(x["hi"]) is str, "interval_schema")
    lo,hi=int(x["lo"]),int(x["hi"])
    need(str(lo)==x["lo"] and str(hi)==x["hi"] and lo<=hi
         and max(abs(lo).bit_length(),abs(hi).bit_length())<=1024, "interval_values")
    return lo,hi

def rec(x):
    return dict(lo=str(x[0]),hi=str(x[1]),denominator_power=160)

def ratio(n,d):
    need(d>0,"positive_denominator"); v=Fraction(n,d)
    need(max(abs(v.numerator).bit_length(),v.denominator.bit_length())<=2048,"fraction_cap")
    return dict(numerator=str(v.numerator),denominator=str(v.denominator))

def main():
    need(len(sys.argv)==3,"manifest_pin_arguments")
    mp=dict(bytes=int(sys.argv[1]),sha256=sys.argv[2])
    mr=full(ROOT/"MANIFEST.json",mp); manifest=json.loads(mr)
    need(manifest["schema"]=="ndu.context-risk.source-manifest.v1","manifest_schema")
    sources={n:full(ROOT/n,p) for n,p in manifest["files"].items()}
    inp=json.loads(sources["INPUTS.json"])
    need(inp["gamma"]==5 and inp["context_rows"]==512,"fixed_preferences")
    plans=inp["summaries"]+inp["references"]
    raw=[full(p["path"],p) for p in plans]; results=[]
    for p,r in zip(inp["summaries"],raw[:3]):
        s=json.loads(r)
        need(s["schema"]=="hepta.root-law-bias.actual-acceptance.v1" and s["seed"]==p["seed"]
             and s["rows"]==512 and len(s["input_ids"])==len(set(s["input_ids"]))==512
             and s["context_law"]=="uniform over all 512 retained training IDs before revelation",
             "fixed_complete_context_summary")
        mean,root=iv(s["mean_conditional_net_CE_gain"]),iv(s["root_net_CE_gain"])
        before,after=iv(s["root_net_CE"]["baseline"]),iv(s["root_net_CE"]["candidate"])
        need(root==(after[0]-before[1],after[1]-before[0]) and mean[0]>0 and root[0]>0,
             "exact_root_subtraction_and_positive_gains")
        risk=(mean[0]-root[1],mean[1]-root[0])
        need(risk[0]>0,"strict_observed_risk_increase")
        results.append(dict(seed=p["seed"],slot=p["slot"],mean_conditional_CE_gain=rec(mean),
            global_CE_gain=rec(root),context_risk_penalty_change=rec(risk),
            context_KL_change=rec((5*risk[0],5*risk[1])),
            risk_charge_fraction=dict(lo=ratio(risk[0],mean[1]),hi=ratio(risk[1],mean[0])),
            global_gain_fraction=dict(lo=ratio(root[0],mean[1]),hi=ratio(root[1],mean[0])),
            original_negative_counts=s["negative_counts"],
            original_holdout_qualified=s["real_holdout_qualified"],
            original_production_adopted=s["production_adopted"]))
    for p,r in zip(plans,raw):
        need(full(p["path"],p)==r,"original_inputs_unchanged_after")
    for n,r in sources.items():
        need(full(ROOT/n,manifest["files"][n])==r,"source_unchanged_after")
    need(full(ROOT/"MANIFEST.json",mp)==mr,"manifest_unchanged_after")
    result=dict(schema="ndu.context-risk.result.v1",complete=True,gamma=5,results=results,
        identity="Pi=E_p[C]-J=KL(p||w)/gamma; w_i=p_i*exp(-gamma*C_i)/Z",
        scope="Retained saved-interval postprocessing; no new endpoint or deployment qualification",
        full_byte_reads=READS,total_bytes_read=READ_BYTES,source_and_inputs_unchanged=True,
        new_model_calls=0,new_reverse_calls=0,new_optimizer_calls=0,new_exp_log_calls=0,
        risk_tilt_used_as_physical_law=False,wall_seconds=time.monotonic()-START,
        cpu_seconds=time.process_time()-CPU)
    out=(json.dumps(result,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
    need(len(out)<=65536 and time.monotonic()-START<15,"final_output_budget")
    sys.stdout.buffer.write(out); sys.stdout.buffer.flush()

if __name__=="__main__":
    main()
