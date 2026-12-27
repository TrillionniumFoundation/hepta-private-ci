"""Recompute archived V2/V3 actual output metrics; never load or run a model."""
import argparse, hashlib, json, math, time
from pathlib import Path
import numpy as np
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def array_sha(x):
    return hashlib.sha256(np.ascontiguousarray(x).tobytes()).hexdigest()

def logs(x):
    v = np.asarray(x, dtype=np.float64)
    v = v - v.max(axis=1, keepdims=True)
    return v - logsumexp(v, axis=1, keepdims=True)

def check_one(item, inputs):
    path = Path(item["local_candidate"])
    expected = item["expected"]
    checks = {}
    def ck(name, value):
        checks[name] = bool(value)
    ck("full_original_archive_hash", sha(path) == item["candidate_sha256"])
    with np.load(path, allow_pickle=False) as archive:
        a = {k: archive[k].copy() for k in archive.files}
    u, tokens, targets = a["update"], a["writable"], a["targets"]
    n, q = len(targets), len(tokens)
    ck("dimensions", u.shape == (128, q) and a["hidden"].shape == (n, 128)
       and a["protection_hidden"].shape == (16, 128))
    ck("all_finite", all(np.isfinite(v).all() for v in a.values()))
    ck("writable_targets", np.array_equal(tokens, np.unique(targets)))
    ck("registered_target_sequence", np.array_equal(targets, inputs[item["case"] + "_target"]))
    ck("parent_installed_dtypes", a["parent_rows"].dtype == a["installed_rows"].dtype == np.float32)
    installed = (a["parent_rows"].astype(np.float64) + u.T).astype(np.float32)
    ck("all_installed_F32_words", np.array_equal(installed.view(np.uint32), a["installed_rows"].view(np.uint32)))
    ck("fresh_teacher_feature_words", np.array_equal(a["fresh_parent_teacher_hidden"].view(np.uint32),
                                                    a["candidate_teacher_hidden"].view(np.uint32)))
    energy = float(np.sum(u*u)/2)
    ck("proposal_energy", abs(energy-expected["proposal_energy"]) <= 1e-12*max(1, energy))
    protected = float(np.max(np.abs(a["protection_hidden"].astype(np.float64) @ u)))
    ck("original_design_protection", abs(protected-expected["design_PU"]) <= 1e-10)
    old, new = a["parent_teacher_logits"], a["candidate_teacher_logits"]
    ck("teacher_logits_dimensions", old.shape == new.shape == (n, 50304))
    lp = logs(new)[np.arange(n), targets]
    logp = float(lp.sum()); probability = math.exp(logp)
    ck("teacher_raw_logits_hash", array_sha(new) == expected["teacher_logits_sha256"])
    ck("teacher_each_log_probability", np.max(np.abs(lp - np.asarray(expected["teacher_logps"]))) <= 1e-11)
    ck("teacher_path_log_probability", abs(logp-expected["teacher_logp"]) <= 1e-11)
    ck("teacher_path_probability", abs(probability-expected["teacher_probability"]) <= 1e-11)
    strict = logp >= math.log(.95) and probability >= .95
    ck("same_strict_probability_decision", strict == expected["strict_path_passed"])
    frozen = np.ones(50304, dtype=bool); frozen[tokens] = False
    ck("unchanged_nonwritable_teacher_words", np.array_equal(old[:,frozen].view(np.uint32),
                                                             new[:,frozen].view(np.uint32)))
    op, cp = a["parent_protection_logits"], a["candidate_protection_logits"]
    ck("protection_dimensions", op.shape == cp.shape == (16, 50304))
    labels = inputs["protection_labels"]
    lo, lc = logs(op), logs(cp)
    delta = (lo-lc)[np.arange(16), labels]
    drift = float(np.max(np.abs(cp.astype(np.float64)-op.astype(np.float64))))
    top = int(np.count_nonzero(op.argmax(1) != cp.argmax(1)))
    kl = np.sum(np.exp(lo)*(lo-lc), axis=1)
    ck("same_protection_logits_hash", array_sha(cp) == expected["protection_logits_sha256"])
    ck("same_protection_NLL_rows", np.max(np.abs(delta-np.asarray(expected["protection_nll_changes"]))) <= 1e-11)
    ck("same_protection_drift", drift == expected["protection_max_drift"])
    ck("same_protection_top1_changes", top == expected["protection_top1_changes"])
    ck("same_protection_KL_rows", np.max(np.abs(kl-np.asarray(expected["protection_kl"]))) <= 1e-11)
    protection_pass = drift <= 1e-5 and float(np.max(np.abs(delta))) <= 2e-5 and top == 0
    ck("same_protection_acceptance", protection_pass == expected["protection_passed"])
    ck("unchanged_nonwritable_protection_words", np.array_equal(op[:,frozen].view(np.uint32),
                                                                cp[:,frozen].view(np.uint32)))
    return {"version": item["version"], "case": item["case"], "passed": all(checks.values()),
        "checks": checks, "archive_sha256": sha(path), "original_results_blob": item["results_blob"],
        "recomputed": {"probability": probability, "log_probability": logp, "strict_probability": strict,
          "proposal_energy": energy, "original_design_PU": protected, "protection_drift": drift,
          "protection_max_NLL_change": float(np.max(np.abs(delta))), "protection_top1_changes": top,
          "protection_passed": protection_pass},
        "scope": "Saved actual teacher/protection array verification; no new model or greedy execution. Old64 observation logits were not saved in these NPZs, so no raw-array observation-quality reconstruction is claimed."}

def main():
    parser=argparse.ArgumentParser(); parser.add_argument("--manifest",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True); args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False); started=time.monotonic()
    manifest=json.loads(args.manifest.read_text())
    source=Path(__file__).resolve()
    with np.load(manifest["old_inputs"],allow_pickle=False) as archive:
        inputs={k:archive[k].copy() for k in archive.files}
    if sha(Path(manifest["old_inputs"])) != "012631f1a37f171431ae43dfaab762442f7b61552b0e3a255baa19e063360ff6":
        raise ValueError("original input archive differs")
    rows=[]
    with threadpool_limits(limits=1):
        for item in manifest["cases"]:
            try:
                result=check_one(item,inputs)
            except Exception as error:
                result={"version":item["version"],"case":item["case"],"passed":False,"error":repr(error)}
            with (args.output/(item["version"]+"_"+item["case"]+".json")).open("x") as s:
                json.dump(result,s,indent=2,allow_nan=False);s.write("\n")
            rows.append(result)
    result={"schema":"pft.actual-archive.root-offline-review.v1","passed":all(x["passed"] for x in rows),
      "source_sha256":sha(source),"manifest_sha256":sha(args.manifest),"cases":rows,
      "case_count":len(rows),"check_count":sum(len(x.get("checks",{})) for x in rows),
      "model_calls":0,"new_solver_calls":0,"wall_seconds":time.monotonic()-started}
    with (args.output/"RESULTS.json").open("x") as s:
        json.dump(result,s,indent=2,allow_nan=False);s.write("\n")
    print(json.dumps({k:v for k,v in result.items() if k!="cases"}))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
