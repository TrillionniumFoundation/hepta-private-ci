"""Post-run stored-evidence audit. No imports from the study, solver or model."""
import time
START = time.monotonic()
import collections
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import struct

ROOT = Path("/home/qian-qi/hepta-hcsn-signed-certificate-dcd208d0bfcd")
DATA = ROOT / "attempt-01"
SOURCE = ROOT / "source-v2"
REVIEW = ROOT / "postrun-review-01"
TABLE_PATH = Path("/home/qian-qi/hepta-hcsn-interval-gain-dcd208d0bfcd/export-attempt-01/TABLES.json")
SOURCE_COMMIT = "91bff90361a0d3cc2815d2d41a4ea88befb0469f"
checks = collections.Counter()
failures = []

def check(condition, category, detail):
    checks[category] += 1
    if not condition:
        failures.append({"category": category, "detail": detail})

def read(path):
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ValueError("not a private regular original: " + str(path))
    return path.read_bytes()

def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha": hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()}

def pairs(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError("duplicate JSON key: " + key)
        out[key] = value
    return out

def parse(data):
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def rat(value):
    return Fraction(int(value["numerator"]), int(value["denominator"]))

def lines(name):
    return [parse(line) for line in read(DATA / name).splitlines() if line]

def floats(item):
    raw = bytes.fromhex(item["hex"])
    return [Fraction(x) for x in struct.unpack("<" + str(len(raw)//4) + "f", raw)]

originals = {p.name: read(p) for p in sorted(DATA.iterdir()) if p.is_file()}
outer = parse(read(ROOT / "attempt-01-outer" / "OUTER_EXECUTION.json"))
run = parse(originals["OUTER_EXECUTION.json"])
seal = parse(originals["PROPOSAL_SEAL.json"])
proposal = parse(originals["PROPOSALS.json"])
verification = parse(originals["VERIFICATION.json"])
points, geometries, search = lines("POINT_CHECKS.jsonl"), lines("GEOMETRY_CHECKS.jsonl"), lines("SEARCH.jsonl")
table_raw = read(TABLE_PATH)
tables = parse(table_raw)
source_manifest = parse(read(SOURCE / "SOURCE_MANIFEST.json"))
check(identity(table_raw)["sha256"] == "536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79", "input", "TABLES pin")
check(identity(read(SOURCE / "SOURCE_MANIFEST.json"))["git_blob_sha"] == "aeef9b56f6c32c6e1045009bd6ff7e224fa64f27", "input", "source manifest pin")
for name, expected in source_manifest["files"].items():
    check(identity(read(SOURCE / name)) == expected, "source_identity", name)
for name, expected in run["files_before_this_receipt"].items():
    check(identity(originals[name]) == expected, "result_identity", name)
check(set(originals) == set(run["files_before_this_receipt"]) | {"OUTER_EXECUTION.json"}, "result_identity", "no omitted or added study file")
check(identity(originals["PROPOSALS.json"]) == seal["proposal"], "seal", "proposal exact")
check(identity(originals["SEARCH.jsonl"]) == seal["search_log"], "seal", "search exact")
check(verification["proposals_sha256"] == seal["proposal"]["sha256"], "seal", "verifier exact proposal")
check(run["source_commit"] == seal["source_commit"] == outer["source_commit"] == SOURCE_COMMIT, "seal", "source commit")
check(run["complete"] is True and run["complete_is_not_a_certificate_pass"] is True, "execution", "complete flag")
check(outer["study_exit_code"] == 0 and outer["failure"] is None and not outer["outer_timeout"], "execution", "outer exit")
for stage in run["stages"]:
    check(stage["exit_code"] == 0 and not stage["outer_timeout"], "execution", stage["name"])
    for key in ("stdout", "stderr"):
        check(identity(originals[stage["name"]+"."+key]) == stage[key], "execution_log", stage["name"]+"."+key)

seeds = [65201,65203,65209,65311,65317,65323]
paths = [list(range(28)), [27,26] + list(range(26))]
expected_ids = [str(seed)+"_cell"+str(cell)+"_path"+str(path)
                for seed in seeds for cell in range(8) for path in range(2)]
check([x["id"] for x in proposal["candidates"]] == expected_ids, "candidate_set", "proposal order")
check([x["id"] for x in verification["candidate_results"]] == expected_ids, "candidate_set", "verification order")
check(proposal["paths"] == paths and len(points) == 96, "candidate_set", "path and point counts")
check(proposal["parents"] == verification["parents"], "parents", "dedup identity")
for index, seed in enumerate(seeds):
    a, b = tables["parents"][2*index:2*index+2]
    check(a["artifact"] == str(seed)+"_frozen.npz" and b["artifact"] == str(seed)+"_program16_11.npz", "parents", str(seed)+" names")
    check(a["recurrent32"] == b["recurrent32"], "parents", str(seed)+" shared recurrent bytes")
    check(hashlib.sha256(bytes.fromhex(a["recurrent32"]["hex"])).hexdigest() == proposal["parents"][index]["recurrence_sha256"], "parents", str(seed)+" recurrent digest")

q = Fraction(2**24-1, 2**24)
check(rat(proposal["cert_q"]) == rat(verification["cert_q"]) == q, "threshold", "fixed q")
reset = floats(tables["reset32"])
feature = floats(tables["features32"])
check(sum(reset) == 1 and all(x >= 0 for x in reset), "exact_age_witness", "reset probability")
check(feature[26*3:27*3] == feature[27*3:28*3], "exact_age_witness", "age feature equality")
# Independently use only A e_age0=reset and A e_age1=e_age0.
# Equal age features eliminate the rank-one feedback term for this difference.
image = reset + [Fraction(-1), Fraction(0)]
age_ratios = []
for order in paths:
    cumulative = Fraction(0)
    numerator = Fraction(0)
    for state in order[:-1]:
        cumulative += image[state]
        numerator += abs(cumulative)
    age_ratios.append(numerator)
check(age_ratios == [Fraction(19), Fraction(8)], "exact_age_witness", "two uniform ratios")

for candidate, result, point in zip(proposal["candidates"], verification["candidate_results"], points):
    name, path = candidate["id"], candidate["path_index"]
    check(candidate["source"] == result["candidate_source"] == "uniform_fallback", "candidate", name+" fallback")
    check(candidate["weight_numerators"] == result["weight_numerators"] == [2**20]*27 and candidate["weight_denominator"] == result["weight_denominator"] == 2**20, "candidate", name+" weights")
    check(result["status"] == "FAIL" and result["attempted"] and result["point_checks"] == 1 and result["visited_boxes"] == 0 and result["passed_leaves"] == [], "candidate", name+" status")
    check(result["witness"] == point and point["candidate"] == name, "point_link", name)
    check(rat(point["lower"]) == rat(point["upper"]) == age_ratios[path] > q and point["strict_lower_exceeds_target"], "exact_age_witness", name+" strict norm")
    check(rat(point["u"]) == -30 and point["column"] == [26,0][path], "point_link", name+" age column")
    check(point["vertex"] == candidate["witnesses"][0]["vertex"] and point["column"] == candidate["witnesses"][0]["column"], "point_link", name+" sealed witness")
    check(rat(result["norm_TV_condition_bound"]) == 27, "candidate", name+" norm conditioning")
check(verification["candidate_counts"] == dict(collections.Counter(x["status"] for x in verification["candidate_results"])), "aggregate", "candidate counts")
check(verification["cell_counts"] == {"FAIL":48} and len(verification["cell_results"]) == 48, "aggregate", "cell counts")
for result in verification["cell_results"]:
    pair = [x for x in verification["candidate_results"] if x["cell_id"] == result["cell_id"]]
    check(len(pair)==2 and all(x["status"]=="FAIL" for x in pair) and result["candidate_ids"] == [x["id"] for x in pair] and result["claim"]=="finite_predeclared_candidates_only", "aggregate", result["cell_id"])
check(originals["BOX_CHECKS.jsonl"] == b"", "coverage", "no box coverage represented")

calls = [x for x in search if "call_index" in x]
caps = [x for x in search if x.get("event") == "search_wall_cap"]
check(len(calls) == proposal["lp_calls"] == 177 and [x["call_index"] for x in calls] == list(range(1,178)), "search", "actual calls")
check(len(caps)==61 and len(search)==238, "search", "cap log count")
for call in calls:
    check(call["status"]==2 and call["success"] is False and call["raw_weights"] is None and call["variables"]==27 and call["constraints"]==6804, "search_call", str(call["call_index"]))
by_id = collections.defaultdict(list)
for call in calls:
    by_id[call["cell"]+"_path"+str(call["path"])].append(call["q_bits"])
for name in expected_ids:
    check(by_id[name] == [4,8,12,16,20][:len(by_id[name])], "search_order", name)
search_partition = {"all_five_q_calls": sum(len(by_id[x])==5 for x in expected_ids),
                    "partial_q_calls": sum(0<len(by_id[x])<5 for x in expected_ids),
                    "no_lp_call": sum(len(by_id[x])==0 for x in expected_ids)}
check(search_partition == {"all_five_q_calls":35,"partial_q_calls":1,"no_lp_call":60}, "search", "coverage partition")

S=2**192
check(int(verification["interval_denominator"])==S and len(geometries)==9, "geometry", "denominator and count")
for i, geometry in enumerate(geometries):
    u=Fraction(-30)+Fraction(15,2)*i
    check(rat(geometry["left"])==rat(geometry["right"])==u, "geometry", str(i)+" anchor")
    check(len(geometry["positive_pivot_intervals"])==26, "geometry", str(i)+" pivots")
    for lo,hi in geometry["positive_pivot_intervals"]:
        check(0<int(lo)<=int(hi), "pivot", str(i))
    check(Fraction(int(geometry["g"][0]),S)<=1-(u/30)**2<=Fraction(int(geometry["g"][1]),S), "geometry", str(i)+" g enclosure")
moments=parse(originals["MOMENT_ENCLOSURES.json"])
check(int(moments["denominator"])==S and len(moments["entries"])==verification["counts"]["moment_endpoints"]==937, "moment", "stored endpoint count")
for item in moments["entries"]:
    check(0<=item["doublings"]<=16, "moment", "doubling bound")
    for key in ("exp","I0","I1"):
        lo,hi=map(int,item[key])
        check(0<lo<=hi, "moment_interval", key)
check(verification["fatal_error"] is None and verification["counts"]["exact_kernel_guards"]==64, "execution", "verifier guards")
for doc in (proposal,verification,outer):
    check(doc["fits"]==doc["network_forwards"]==doc["fresh_episodes"]==0, "scope", "zero training and data")

usage=resource.getrusage(resource.RUSAGE_SELF)
result={"schema":"hepta.hcsn.signed-self-stored-audit.v1","source_commit":SOURCE_COMMIT,
        "checks":dict(checks),"total_checks":sum(checks.values()),"failures":failures,"passed":not failures,
        "proposal_sha256":identity(originals["PROPOSALS.json"])["sha256"],
        "verification_sha256":identity(originals["VERIFICATION.json"])["sha256"],
        "candidate_counts":verification["candidate_counts"],"cell_counts":verification["cell_counts"],
        "search_partition":search_partition,"lp_calls":len(calls),"numeric_infeasible_calls":len(calls),
        "search_wall_cap_records":len(caps),"uniform_age_ratios":[str(x) for x in age_ratios],
        "reported_costs":{"outer":outer,"study":run["wall_seconds_from_outer_module_start"],
                          "proposal":proposal["wall_seconds_including_numeric_imports"],
                          "verification":verification["wall_seconds"],
                          "sum_lp_wrapper_wall_seconds":sum(x["wall_seconds"] for x in calls),
                          "max_lp_wrapper_wall_seconds":max(x["wall_seconds"] for x in calls)},
        "limits":["Post-run audit of stored files; no new solver, geometry, network, fit or fresh execution.",
                  "Checks identity/counts and independent exact age-direction witnesses, not a second complete interval-kernel implementation.",
                  "Numerical LP infeasible is not a mathematical infeasibility certificate.",
                  "Only the 96 actual uniform candidates are strictly refuted; no claim about other weights or nonlinear instability."],
        "audit_wall_seconds_before_final_write":time.monotonic()-START,
        "audit_cpu_user_seconds":usage.ru_utime,"audit_cpu_system_seconds":usage.ru_stime}
with (REVIEW/"AUDIT.json").open("x") as f:
    json.dump(result,f,sort_keys=True,indent=2,allow_nan=False)
    f.write("\n");f.flush();os.fsync(f.fileno())
fd=os.open(REVIEW,os.O_RDONLY|os.O_DIRECTORY)
try: os.fsync(fd)
finally: os.close(fd)
print(json.dumps({"passed":not failures,"total_checks":sum(checks.values()),"failures":failures,"search_partition":search_partition},sort_keys=True))
if failures: raise SystemExit(1)
