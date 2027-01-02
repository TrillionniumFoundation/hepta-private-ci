"""Read-only verification of the first saved original; no candidate import or solve."""
import hashlib
import io
import json
from decimal import Decimal, localcontext
from fractions import Fraction as F
from pathlib import Path
import zipfile

ROOT = Path("/home/agent/ndu-r399-root-v13")
ARCHIVE = ROOT / "Video_Continuous_NDU_Original_v1_retained.zip"
checks = []
def check(name, ok):
    checks.append({"name": name, "passed": bool(ok)})
    if not ok:
        raise AssertionError(name)
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def pair(x):
    return F(int(x[0]), int(x[1]))
def decode(x):
    if isinstance(x, dict):
        if set(x) == {"integer_hex"}:
            return int(x["integer_hex"], 16)
        if set(x) == {"numerator_hex", "denominator_hex"}:
            return F(int(x["numerator_hex"], 16), int(x["denominator_hex"], 16))
        return {k: decode(v) for k, v in x.items()}
    return [decode(v) for v in x] if isinstance(x, list) else x
def decimal(x):
    with localcontext() as ctx:
        ctx.prec = 45
        return str(Decimal(x.numerator) / Decimal(x.denominator))
def stored_pair(x):
    return [str(x.numerator), str(x.denominator)]
raw = ARCHIVE.read_bytes()
check("whole_archive", pin(raw) == {"bytes": 207727,
      "sha256": "363cc9d4c7da4afb7dd9db38e7eded2a07d7a4e3edeab8cdeb8e01be31e35994"})
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    check("unique_19_entries", len(z.namelist()) == len(set(z.namelist())) == 19)
    members = {name: z.read(name) for name in z.namelist()}
manifest = json.loads(members["MANIFEST.json"])
check("complete_manifest", {r["name"] for r in manifest} == set(members) - {"MANIFEST.json"})
for r in manifest:
    check("member:" + r["name"], pin(members[r["name"]]) == {k:r[k] for k in ("bytes","sha256")})
result = decode(json.loads(members["actual/RESULT.json"]))
finish = decode(json.loads(members["actual/FINISH.json"]))
stdout = decode(json.loads(members["outer/stdout.original.log"]))
check("original_owner_exit", json.loads(members["outer/ORIGINAL_EXIT.json"])["exit_code"] == 0)
check("original_outer_retention_failure_retained",
      json.loads(members["receipts/ORIGINAL_EXECUTOR.json"])["completion"]["exit_code"] == 87)
check("owner_pass", result["status"] == finish["status"] == "PASS" and stdout["accepted"] is True)
check("owner_no_error_or_signal", result["first_error"] is None and not result["secondary_errors"] and not result["signals"])
check("module_and_task_counts", tuple(result[k] for k in (
      "project_modules_entered","project_modules_returned","task_entered","task_returned")) == (4,4,1,1))
for name in ("START.json","RESULT.json"):
    expected = pin(members["actual/" + name])
    for label, record in (("finish",finish["outputs"][name]),("stdout",stdout["outputs"][name])):
        check(label + ":" + name, {k:record[k] for k in expected} == expected and record["status"] == "DURABLE_COMPLETE")
check("finish_stdout_pin", {k:stdout["outputs"]["FINISH.json"][k] for k in ("bytes","sha256")}
      == pin(members["actual/FINISH.json"]))
freeze = json.loads(members["frozen_source/RUN_FREEZE.json"])
for row in freeze["sources"]:
    check("frozen_source:" + row["name"], pin(members["frozen_source/"+row["name"]]) == row["pin"])
check("frozen_input", pin(members["frozen_source/VIDEO_INPUTS.json"]) == freeze["input"]["pin"])
check("8_owner_before_after", len(result["before"]) == len(result["after"]) == 8)
for label, before in result["before"].items():
    after = result["after"][label]
    check("owner_identity:" + label, before["status"] == after["status"] == "READ_RETURNED"
          and before["actual"] == after["actual"] and before["before"] == after["before"]
          and before["before"] == before["after_fd"] == before["after_path"]
          and after["before"] == after["after_fd"] == after["after_path"])
for name in ("video_quadratic_io","video_quadratic_coefficients","video_continuous_ndu_v2","qualify_saved_video"):
    check("use:" + name, result["use"][name]["actual"] == pin(members["frozen_source/"+name+".py"]))
work = result["work"]
check("one_reader_one_solve", tuple(work[k] for k in
      ("reader_calls","reader_returns","optimizer_calls","optimizer_returns")) == (1,1,1,1))
check("work_complete", work["status"] == "COMPLETE" and work["first_error"] is None and not work["secondary_errors"])
reader, journal, opt = work["reader_result"], work["optimizer_journal"], work["optimizer_result"]
counts = reader["counts"]
for key, expected in {"windows_completed":34,"fp32_words_validated":1671168,
        "fp32_dyadic_decodes":3342336,"pixel_tuples_reduced":417792,
        "tar_members_whole_checked":28,"zip_members_whole_read":31,
        "input_file_bytes_read":27236532,"model_calls":0,"torch_imports":0,"pickle_executions":0}.items():
    check("reader_count:"+key, counts[key] == expected)
for name in ("archive_before","archive_after","binding_read","binding_after"):
    row = work["reader_journal"]["io"][name]
    check("reader_io:"+name, row["status"] == "COMPLETE" and row["bytes_read"] == row["expected_bytes"]
          and row["sha256"] == row["expected_sha256"] == row["prefix_sha256"])
check("reader_complete", work["reader_journal"]["status"] == "COMPLETE" and not work["reader_journal"]["secondary_errors"])
rows = reader["coefficient_rows"]
check("fixed_identities", opt["window_identities"] == [[i,i//17,i%17] for i in range(34)])
w0 = F(263664964253,2199023255552)
for i,row in enumerate(rows):
    a,b,c,d = (pair(row[k]) for k in ("a","b","c","delivered_mse"))
    denom = int(row["common_denominator"])
    check("coeff_integer_join:"+str(i), all(pair(row[k]) == F(int(row["coefficient_integer_numerators"][k]),denom)
          for k in ("a","b","c","delivered_mse")))
    check("fixed_polynomial:"+str(i), pair(row["w0_ideal_mse"]) == a*w0*w0+b*w0+c)
    check("delivered_delta:"+str(i), pair(row["delivered_minus_w0_ideal_mse"]) == d-pair(row["w0_ideal_mse"]))
    check("support_endpoints:"+str(i), 0<=a<=1 and 0<=c<=1 and 0<=a+b+c<=1 and 0<=d<=1)
    check("support_vertex:"+str(i), a==0 or not 0 < -b/(2*a) < 1 or c-b*b/(4*a)>=0)
check("max_pixel_residual", pair(reader["max_abs_pixel_error"]) == max(pair(r["max_abs_pixel_error"]) for r in rows))
strong = F(3,2)*sum((pair(r["a"]) for r in rows),F(0))/34
check("positive_strong", strong == pair(opt["strong_concavity"]) and strong>0)
history = opt["history"]
check("16_points_17_roots_13_midpoints", len(history)==len(journal["point_attempts"])==16
      and opt["budget"]["root_calls"]==len(journal["roots"]["entries"])==17 and opt["budget"]["midpoints"]==13)
check("all_prefixes_complete", journal["status"]=="COMPLETE" and journal["first_error"] is None
      and all(r["phase"]=="COMPLETE" for r in journal["point_attempts"])
      and all(r["phase"]=="COMPLETE" for r in journal["roots"]["entries"]))
def verify_value(label, record, values):
    mu = sum(values,F(0))/34
    var = sum((x*x for x in values),F(0))/34-mu*mu
    check(label+":moments", mu==pair(record["mean"]) and var==pair(record["variance"]) and var>=0)
    witness = record["root_witness"]
    q,k = 1+var,int(witness["k"])
    scaled = q.numerator << 128
    low,high = k*k*q.denominator,(k+1)*(k+1)*q.denominator
    check(label+":root_integer_witness", pair(witness["q"])==q and low<=scaled<high
          and int(witness["square_lower"])==low and int(witness["scaled_numerator"])==scaled
          and int(witness["square_strict_upper"])==high)
    rl,rh = F(k,1<<64),F(k if low==scaled else k+1,1<<64)
    check(label+":root_endpoints", pair(record["root_lo"])==rl and pair(record["root_hi"])==rh)
    check(label+":objective_band", pair(record["lower"])==mu-F(1,4)*(rh-1)
          and pair(record["upper"])==mu-F(1,4)*(rl-1))
    return mu,rl,rh
verify_value("delivered",opt["saved_delivered"],[-F(1,4)-pair(r["delivered_mse"]) for r in rows])
for i,record in enumerate(history):
    w = pair(record["weight"])
    values = [-F(1,4)-pair(r["a"])*w*w-pair(r["b"])*w-pair(r["c"]) for r in rows]
    slopes = [-2*pair(r["a"])*w-pair(r["b"]) for r in rows]
    mu,rl,rh = verify_value("point:"+str(i),record,values)
    s = sum(slopes,F(0))/34
    cov = sum((v*t for v,t in zip(values,slopes)),F(0))/34-mu*s
    gl,gh = sorted((s-F(1,4)*cov/rl,s-F(1,4)*cov/rh))
    fw = max(F(0),-w*gl,(1-w)*gh)
    dp,dm = min(1-w,max(F(0),gh/strong)),max(-w,min(F(0),gl/strong))
    sc = max(F(0),gh*dp-strong*dp*dp/2,gl*dm-strong*dm*dm/2)
    check("point:"+str(i)+":gradient", pair(record["mean_slope"])==s and pair(record["covariance"])==cov
          and pair(record["gradient_lo"])==gl and pair(record["gradient_hi"])==gh)
    check("point:"+str(i)+":bounds", pair(record["frank_wolfe_gap"])==fw
          and pair(record["strong_concavity_gap"])==sc and pair(record["ideal_point_regret_upper"])==min(fw,sc)
          and pair(record["global_value_upper"])==pair(record["upper"])+min(fw,sc))
    check("point:"+str(i)+":journal_join", journal["point_attempts"][i]["weight"]==w
          and journal["point_attempts"][i]["values"]==values and journal["point_attempts"][i]["slopes"]==slopes)
low = max(pair(r["lower"]) for r in history)
high = min(pair(r["global_value_upper"]) for r in history)
best = max(range(len(history)),key=lambda i:pair(history[i]["lower"]))
check("selection_and_global_interval", best==opt["best_index"] and low==pair(opt["global_optimum_lower"])
      and high==pair(opt["global_optimum_upper"]) and low<=high)
check("target_gap", opt["status"]=="TARGET_GAP_REACHED" and high-low<=F(1,1<<40)
      and pair(opt["selected_ideal_regret_upper"])==high-low)
lo,hi = F(0),F(1)
for i,r in enumerate(history):
    w = pair(r["weight"])
    if i>=3:
        check("midpoint:"+str(i),w==(lo+hi)/2)
    if pair(r["gradient_lo"])>0: lo=max(lo,w)
    if pair(r["gradient_hi"])<0: hi=min(hi,w)
check("retained_bracket", [lo,hi]==[pair(x) for x in opt["empirical_optimizer_bracket"]] and lo<=hi)
fixed,delivered = history[0],opt["saved_delivered"]
check("initial_schedule", [pair(r["weight"]) for r in history[:3]]==[w0,F(0),F(1)])
for label,record in (("fixed",fixed),("saved_delivered",delivered)):
    check("gap:"+label, pair(opt["ideal_optimum_minus_"+label+"_lower"])==low-pair(record["upper"])
          and pair(opt["ideal_optimum_minus_"+label+"_upper"])==high-pair(record["lower"]))
delivery = opt["delivery_contract"]
rpx = F(1,1<<23); eround = F(5,4)*(2*rpx+rpx*rpx)
check("observed_pixel_bound", pair(delivery["observed_max_abs_pixel_error"])==pair(reader["max_abs_pixel_error"])
      and pair(reader["max_abs_pixel_error"])<=rpx and delivery["pointwise_bound_holds"] is True)
check("conditional_delivery_gap", pair(delivery["ndu_error_upper"])==eround
      and pair(delivery["selected_delivered_regret_upper"])==high-low+2*eround
      and pair(delivery["delivered_optimum_minus_saved_upper"])==high+eround-pair(delivered["lower"]))
check("scope_kept", delivery["all_backend_equivalence_verified"] is False
      and delivery["conditional_on_uniform_ieee_sequence"] is True
      and all(opt["scope"][k] is False for k in ("new_holdout","cost_included"))
      and all(opt["scope"][k]==0 for k in ("model_calls","training_updates","policy_activations")))
selected = history[best]
metrics = {"old_weight":pair(opt["fixed_weight"]),"selected_weight":pair(selected["weight"]),
    "selected_mse":-pair(selected["mean"])-F(1,4),
    "saved_delivered_mse":-pair(delivered["mean"])-F(1,4),
    "fixed_ideal_mse":-pair(fixed["mean"])-F(1,4),
    "global_lower":low,"global_upper":high,"ideal_global_gap":high-low,
    "gain_over_fixed_lower":pair(opt["ideal_optimum_minus_fixed_lower"]),
    "gain_over_saved_lower":pair(opt["ideal_optimum_minus_saved_delivered_lower"]),
    "observed_max_pixel_error":pair(reader["max_abs_pixel_error"]),
    "conditional_delivered_gap":pair(delivery["selected_delivered_regret_upper"]),
    "strong_concavity":strong}
out = {"schema":"hepta.saved-video-original-review.v1","status":"PASS_SAVED_ORIGINAL_AND_EXACT_ALGEBRA",
       "checks":checks,"check_count":len(checks),"failed":0,"original_archive":pin(raw),
       "original_owner_exit":0,"original_outer_exit":87,"retention_only_recovery_exit":0,
       "candidate_calls":0,"isqrt_calls":0,"new_pixel_reductions":0,
       "metrics":{k:{"exact":stored_pair(v),"decimal":decimal(v)} for k,v in metrics.items()},
       "scope":opt["scope"],"backend":delivery["saved_backend_bridge_status"]}
with (ROOT/"VIDEO_CONTINUOUS_SAVED_ORIGINAL_REVIEW.json").open("x") as handle:
    json.dump(out,handle,indent=2,sort_keys=True);handle.write("\n")
print(json.dumps({k:v for k,v in out.items() if k!="checks"},sort_keys=True))
