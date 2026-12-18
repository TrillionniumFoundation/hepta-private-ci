"""Independent integer/Fraction readback, without calling any qualifier or binary."""

import copy
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path("/workspace/scratch/27970ba03330")
REPO = ROOT/"hepta-private-ci"
REL = "research/pft_boundary_solver_20261214/stats_only_import"
FROZEN = REPO/REL
PACKAGE = ROOT/"runtime-audit/native-sdd-conformance-20261214/attempt1"
X = PACKAGE/"extracted"
OUT = Path(__file__).resolve().parent
Q = 1 << 24


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def u(v, size=8):
    return v.to_bytes(size, "big")


def s(v, size=8):
    return v.to_bytes(size, "big", signed=True)


def frame(v):
    b = v.encode()
    return u(len(b))+b


def vec(v):
    return u(len(v))+b"".join(s(x) for x in v)


def head_id(p):
    return sha(b"hepta.neuron.cell-head.v1"+frame(p["cell_id"])+u(p["generation"])
               +bytes.fromhex(p["encoder_digest"])+u(p["input_width"])+u(p["action_width"])
               +s(p["abstain_threshold_q24"])+vec(p["weights_q24"])+vec(p["bias_q24"]))


def moment_id(contract, ids, g, b, domain):
    return sha(domain+bytes.fromhex(contract)+u(len(ids))
               +b"".join(bytes.fromhex(i) for i in sorted(ids))
               +b"".join(s(x,16) for x in g+b))


def margins(g):
    return [g[i*9+i]-sum(abs(g[i*9+j]) for j in range(9) if i!=j) for i in range(9)]


def gate(g, b, n):
    limits = [8*Q]*8+[Q]
    return (0<n<=65536 and len(g)==81 and len(b)==27
            and all(g[i*9+j]==g[j*9+i] for i in range(9) for j in range(9))
            and min(margins(g))>=0 and g[-1]==n*Q*Q
            and all(abs(g[i*9+j])<=n*limits[i]*limits[j] for i in range(9) for j in range(9))
            and all(abs(b[a*9+i])<=n*limits[i]*8*Q for a in range(3) for i in range(9))
            and all(g[i*9+8]%Q==0 for i in range(9))
            and all(b[a*9+8]%Q==0 for a in range(3)))


def main():
    manifest = read(PACKAGE/"validation_bundle_manifest.json")
    run = read(X/"RUN_MANIFEST.json")
    sources = read(X/"SOURCE_MANIFEST.json")
    stage = read(X/"SOURCE_STAGE_ATTESTATION.json")
    result = read(X/"conformance-results/results.json")
    actual = read(X/"conformance-results/baseline.stdout.json")
    request = read(FROZEN/"fixture/native_input.json")
    expected = read(FROZEN/"fixture/expected.json")
    old = read(FROZEN/"inputs/old_native_baseline.json")
    recorded_static = read(ROOT/"theory-audit/stats_import_20261214/CORE_STATIC_REVIEW_SOURCE.json")
    prior_shards = read(ROOT/"theory-audit/stats_import_20261214/SHARD_READBACK.first.json")
    checks = {}
    archive = (PACKAGE/"validation_bundle.zip").read_bytes()
    checks["original_archive_hash_bytes"] = sha(archive)==manifest["archive"]["sha256"] and len(archive)==manifest["archive"]["bytes"]
    member_checks = []
    with zipfile.ZipFile(PACKAGE/"validation_bundle.zip") as z:
        checks["archive_member_names_exact"] = sorted(z.namelist())==sorted(x["path"] for x in manifest["files"])
        for record in manifest["files"]:
            raw = z.read(record["path"])
            member_checks.append({"path":record["path"],"verified":len(raw)==record["bytes"] and sha(raw)==record["sha256"] and raw==(X/record["path"]).read_bytes()})
    checks["all_51_members_verified"] = len(member_checks)==51 and all(x["verified"] for x in member_checks)
    checks["commit_identity"] = sources["commit"]==run["commit"]==stage["commit"]=="25cd3427e015c2a751617d6f6501c55cc375f951"
    static_checks = {}
    for name, record in recorded_static["files"].items():
        raw = (X/"frozen-sources"/(name.replace("/","__")+".txt")).read_bytes()
        static_checks[name] = len(raw)==record["bytes"] and sha(raw)==record["sha256"] and sources["sources"][name]==record
    checks["compiled_core_equals_independently_reviewed_source"] = all(static_checks.values())
    checks["frozen_qualifier_protocol"] = sha((X/"frozen-sources/stats_conformance.py").read_bytes())==result["source_sha256"]=="1417afb5b8845cf8a9f58353ac7ad063531c71a4e48e060514d7523b9b5b59c2" and sha((X/"frozen-sources/STATS_PROTOCOL.zh-CN.md").read_bytes())=="62e6162e8f610d7716d6cb2939509ae522852f81dc3980dbedf4e6e856f93964"
    fixed_names = ["stats_conformance.py","STATS_PROTOCOL.zh-CN.md","INPUT_MANIFEST.json"]
    fixed_names += ["fixture/"+n for n in ["native_input.json","bad_asymmetric_input.json","bad_sdd_input.json","expected.json","preparation.json"]]
    fixed_names += ["inputs/"+n for n in ["common.json","rog_packet.json","colab_packet.json","actual_oracle.json","old_native_baseline.json"]]
    checks["all_fixed_local_source_fixture_bytes_match_run"] = all(sha((FROZEN/n).read_bytes())==sources["sources"][REL+"/"+n]["sha256"] and len((FROZEN/n).read_bytes())==sources["sources"][REL+"/"+n]["bytes"] for n in fixed_names)
    checks["reported_binary_identity_consistent"] = result["binary_sha256"]==run["conformance_binary_sha256"]==run["binary"]["sha256"]=="3a5d9d1f3d4b036ab7cfe0e0dc7874fbd589475a134ba7115f7e7799e6032399" and run["binary"]["bytes"]==16461792
    checks["all_actual_stages_success"] = run["failure"] is None and all(x["returncode"]==0 and not x["timed_out"] for x in run["stages"])
    checks["334_pass_zero_skipped_raw_log"] = "334 tests run: 334 passed, 0 skipped" in (X/"test.stderr.txt").read_text()
    checks["original_27_criteria_true"] = result["passed"] and result["failure"] is None and len(result["validation"]["checks"])==27 and all(result["validation"]["checks"].values())
    checks["no_threshold_change_or_postformat_retest"] = run["thresholds_or_fixture_changed"] is False and run["tests_repeated_after_fix_fmt"] is False and stage["tests_repeated_after_fix_fmt"] is False
    format_records = []
    for entry in stage["source_stages"]:
        file = entry["path"].replace("/","__")+".txt"
        pre = (X/"frozen-sources"/file).read_bytes()
        post = (X/"post-format-sources"/file).read_bytes()
        format_records.append({"path":entry["path"],"verified":sha(pre)==entry["pre_format_sha256"] and sha(post)==entry["post_format_sha256"] and len(post)==entry["post_format_bytes"],"pre_sha256":sha(pre),"post_sha256":sha(post)})
    checks["pre_post_format_stages_separate"] = all(x["verified"] for x in format_records)
    for name, filename in [("baseline","native_input.json"),("bad_asymmetric","bad_asymmetric_input.json"),("bad_sdd","bad_sdd_input.json")]:
        item = result["runs"][name]
        checks[name+"_input_stdout_stderr_hashes"] = (item["input_sha256"]==sha((FROZEN/"fixture"/filename).read_bytes())
            and item["stdout_sha256"]==sha((X/"conformance-results"/(name+".stdout.json")).read_bytes())
            and item["stderr_sha256"]==sha((X/"conformance-results"/(name+".stderr.txt")).read_bytes()))
    checks["baseline_zero_and_two_gate_rejections"] = result["runs"]["baseline"]["returncode"]==0 and result["runs"]["bad_asymmetric"]["returncode"]==1 and result["runs"]["bad_sdd"]["returncode"]==1 and "AsymmetricGram" in (X/"conformance-results/bad_asymmetric.stderr.txt").read_text() and "NotDiagonallyDominant" in (X/"conformance-results/bad_sdd.stderr.txt").read_text()
    changed = copy.deepcopy(request)
    changed["shards"][0]["gram_q48_decimal"][1] = str(int(changed["shards"][0]["gram_q48_decimal"][1])+1)
    sdd_bad = copy.deepcopy(request)
    sdd_bad["shards"][0]["gram_q48_decimal"][0] = "0"
    checks["controls_change_only_fixed_single_fields"] = changed==read(FROZEN/"fixture/bad_asymmetric_input.json") and sdd_bad==read(FROZEN/"fixture/bad_sdd_input.json")
    checks["strict_stats_only_request_shape"] = set(request)=={"profile","provenance","contract","prior","config","shards"} and len(request["shards"])==2 and all(set(shard)=={"sample_ids","gram_q48_decimal","rhs_q48_decimal"} for shard in request["shards"]) and set(request["prior"])=={"cell_id","head_digest","weights_q24","bias_q24","abstain_threshold_q24"} and set(request["contract"])=={"encoder_digest","feature_schema_digest","normalization_digest","target_units_digest","generation","feature_width","action_ids"} and set(request["config"])=={"regularization_q24","maximum_delta_squared_q48_decimal","maximum_per_action_error_q24"}
    checks["request_sha_and_provenance"] = actual["request_sha256"]==expected["request_sha256"]==sha((FROZEN/"fixture/native_input.json").read_bytes()) and actual["provenance"]==request["provenance"]==old["provenance"]
    head, prior, c = actual["candidate"], expected["head_prior"], request["contract"]
    objective = sha(b"hepta.head-ridge.mean-square.proximal.bias-regularized.v1\0"+u(request["config"]["regularization_q24"],4))
    raw = b"hepta.head-ridge.prior.q24.v1\0"+frame(prior["cell_id"])+bytes.fromhex(prior["encoder_digest"])+u(prior["generation"])+u(8)+u(3)
    for a in sorted(range(3),key=lambda j:c["action_ids"][j]):
        raw += frame(c["action_ids"][a])+b"".join(s(x) for x in prior["weights_q24"][8*a:8*(a+1)])+s(prior["bias_q24"][a])
    prior_hash = sha(raw+b"".join(s(x) for x in prior["weights_q24"][24:]+prior["bias_q24"][3:])+s(prior["abstain_threshold_q24"]))
    pins = [c[k] for k in ["encoder_digest","feature_schema_digest","normalization_digest","target_units_digest"]]+[objective,prior_hash]
    contract = sha(b"hepta.head-learning.q24.unit-weight.bias-one.v1\0"+b"".join(bytes.fromhex(x) for x in pins)+u(c["generation"])+u(c["feature_width"])+u(3)+b"".join(frame(x) for x in c["action_ids"]))
    checks["independent_contract_prior_objective_head_hashes"] = objective==actual["objective_digest"]==expected["objective_digest"] and prior_hash==actual["prior_digest"]==expected["prior_digest"] and contract==actual["contract_digest"]==expected["contract_digest"] and head_id(head)==head["head_digest"] and head_id(prior)==prior["head_digest"]==actual["source_head_digest"]
    gs, bs, ids, shard_outputs = [], [], [], []
    for role, shard in zip(["rog","colab"],request["shards"]):
        g,b = list(map(int,shard["gram_q48_decimal"])),list(map(int,shard["rhs_q48_decimal"]))
        declared_ids = shard["sample_ids"]
        reference = prior_shards["roles"][role]
        gr = [int(x) for row in reference["canonical_gram_q48"] for x in row]
        br = [int(reference["canonical_rhs_q48_feature_major"][i][a]) for a in range(3) for i in range(9)]
        checks[role+"_actual_canonical_entries_and_gate"] = g==gr and b==br and gate(g,b,len(declared_ids)) and len(declared_ids)==384
        shard_outputs.append({"sample_count":len(declared_ids),"moments_digest":moment_id(contract,declared_ids,g,b,b"hepta.head-moments.sdd-declared.q48.v1\0"),"minimum_diagonal_margin_q48_decimal":str(min(margins(g)))})
        gs.append(g);bs.append(b);ids.extend(declared_ids)
    g,b = [sum(row[i] for row in gs) for i in range(81)],[sum(row[i] for row in bs) for i in range(27)]
    checks["all_ids_distinct_and_exact_n"] = len(ids)==len(set(ids))==actual["sample_count"]==768
    checks["two_shard_new_domain_and_margin"] = shard_outputs==actual["shards"]==expected["shards"]
    new_id = moment_id(contract,ids,g,b,b"hepta.head-moments.sdd-declared.q48.v1\0")
    old_id = moment_id(contract,ids,g,b,b"hepta.head-learning.statistics.q48.v1\0")
    checks["merged_new_domain_exact_and_distinct"] = new_id==actual["statistics_digest"]==expected["statistics_digest"] and old_id==old["statistics_digest"]==expected["old_row_witness_statistics_digest"] and new_id!=old_id
    checks["merged_integer_moments_margin_gate"] = [str(x) for x in g]==actual["gram_q48_decimal"]==old["gram_q48_decimal"] and [str(x) for x in b]==actual["rhs_q48_decimal"]==old["rhs_q48_decimal"] and str(min(margins(g)))==actual["minimum_diagonal_margin_q48_decimal"]=="62505037015810048" and gate(g,b,len(ids))
    checks["complete_candidate_equals_actual_old_native"] = head==old["candidate"]==expected["expected_candidate"]
    checks["candidate_word_shape_range"] = len(head["weights_q24"])==40 and len(head["bias_q24"])==5 and all(abs(x)<=8*Q for x in head["weights_q24"]+head["bias_q24"])
    checks["identity_and_nonaction_preserved"] = all(head[k]==prior[k] for k in ["cell_id","generation","encoder_digest","input_width","action_width","abstain_threshold_q24"]) and head["weights_q24"][24:]==prior["weights_q24"][24:] and head["bias_q24"][3:]==prior["bias_q24"][3:]
    exact = [[F(x)*Q for x in row] for row in expected["exact_weights"]]
    d = 768*request["config"]["regularization_q24"]*Q
    errors,delta = [],0
    for a, name in enumerate(c["action_ids"]):
        p = head["weights_q24"][8*a:8*(a+1)]+[head["bias_q24"][a]]
        p0 = prior["weights_q24"][8*a:8*(a+1)]+[prior["bias_q24"][a]]
        normal = [sum(g[9*i+j]*exact[j][a] for j in range(9))+d*(exact[i][a]-p0[i])-Q*b[9*a+i] for i in range(9)]
        residual = [sum(g[9*i+j]*p[j] for j in range(9))+d*(p[i]-p0[i])-Q*b[9*a+i] for i in range(9)]
        maximum = max(map(abs,residual))
        bound = (9*maximum+d-1)//d
        err = sum((p[i]-exact[i][a])**2 for i in range(9))
        errors.append({"action":name,"normal_equations_zero":all(x==0 for x in normal),"residual_vector_q72":list(map(str,residual)),"max_residual_q72":str(maximum),"integer_error_upper_q24":bound,"exact_word_error_squared":str(err),"within_bound":err<=bound*bound,"strictly_below_one_word_squared":err<1})
        delta += sum((x-y)**2 for x,y in zip(p,p0))
    maxr = max(int(x["max_residual_q72"]) for x in errors)
    maxe = max(x["integer_error_upper_q24"] for x in errors)
    checks["exact_optimum_normal_equations"] = all(x["normal_equations_zero"] for x in errors) and d==48*Q*Q
    checks["exact_fraction_parameter_error_bound"] = all(x["within_bound"] for x in errors)
    checks["exact_integer_residual_bound_and_fixed_budget"] = str(maxr)==actual["maximum_normal_residual_q72_decimal"] and str(maxe)==actual["per_action_error_upper_q24_decimal"] and maxe<=request["config"]["maximum_per_action_error_q24"]==256
    checks["exact_delta_and_fixed_budget"] = str(delta)==actual["delta_squared_q48_decimal"] and delta<=int(request["config"]["maximum_delta_squared_q48_decimal"])==4*Q*Q
    checks["no_consumer_reexecution_installation_or_action"] = result["validation"]["consumer_executed_in_this_run"] is False and "synthetic_identity_probes" not in actual and actual["head_installed"] is False and actual["action_execution_allowed"] is False
    checks["result_profile"] = actual["profile"]=="hepta.head-sdd.import-result.research.v1"
    report = {"schema":"hepta.stats-only.independent-actual-readback.v1","passed":all(checks.values()),"check_count":len(checks),"checks":checks,"source_commit":sources["commit"],"archive_sha256":sha(archive),"results_sha256":sha((X/"conformance-results/results.json").read_bytes()),"baseline_sha256":sha((X/"conformance-results/baseline.stdout.json").read_bytes()),"reported_binary_sha256":result["binary_sha256"],"binary_bytes_returned":False,"member_checks":member_checks,"compiled_source_checks":static_checks,"source_stage_records":format_records,"shard_outputs":shard_outputs,"merged_statistics_digest":new_id,"old_row_witness_statistics_digest":old_id,"action_errors":errors,"error_upper_q24":maxe,"maximum_residual_q72":str(maxr),"delta_squared_q48":str(delta),"source_sha256":sha(Path(__file__).read_bytes()),"scope":"Read recorded native output and recompute exact integer/Fraction/hash relations. No binary, qualifier, fixture, row generator, solver, or consumer executed. Statistics-only numeric declaration; no source truth, owner, privacy, full-LLM or deployment claim."}
    with (OUT/"READBACK.first.json").open("x") as handle:
        json.dump(report,handle,ensure_ascii=False,indent=2);handle.write("\n")
    print(json.dumps({"passed":report["passed"],"checks":len(checks),"failed":[k for k,v in checks.items() if not v],"new_digest":new_id,"old_digest":old_id,"error_upper_q24":maxe,"delta_squared_q48":str(delta),"path":str(OUT/"READBACK.first.json")},ensure_ascii=False,indent=2))
    if not report["passed"]:
        raise SystemExit(1)


if __name__=="__main__":
    main()
