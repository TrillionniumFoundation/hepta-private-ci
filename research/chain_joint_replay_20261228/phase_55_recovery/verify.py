"""Offline arithmetic for retained functional measurements. No environment changes."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parent

def need(condition, name):
    if not condition:
        raise ValueError(name)

def digest(s, n=64):
    return isinstance(s, str) and bool(re.fullmatch("[a-f0-9]{" + str(n) + "}", s))

def read(name):
    return json.loads((ROOT / name).read_bytes())

data = read("measurements.json")
need((data["open_groups"], data["p0"], data["model"], data["qualification"]) ==
     (12, 8, "NO_UPDATE", "HOLD_NO_GO") and data["production_activation"] is False, "hold")
refs = data["chain"]
need(len(refs) == 8 and all(digest(h,40) for r in refs for h in r), "public pins")
need(all(b[2] == a[0] for a,b in zip(refs, refs[1:])), "public parent")
personal = data["private_heads"]
need(len(personal) == 4 and all(digest(c,40) and digest(t,40) for c,t,_ in personal), "heads")
need(data["private_parents"] == [data["private_base"]] + [p[0] for p in personal[:-1]], "lineage")
need(data["private_chain_pin"] != refs[-1][0], "independent consumer")
summary = {}
need([x[1] for x in data["basis"]] == ["0","3"], "registry vs qualification")
one = data["pnh"]
two = data["sidecar"]
for t in (one, two):
    need((t["unknown_parameters"], t["open_obligations"], t["production_activation"]) == (18,13,False), "no new qualification")
need(one["transition"] == dict(prior=6, after=7, reopen=7, confirmed=[False,True], depth=[5,6]), "trace")
need(one["files_sha256"]["observed.json"] == two["source_report"], "trace parent")
for kind in ("pnh1","pgh2"):
    p = one["repeated_queries"][kind]
    lo,hi = p["separation_ns"]
    need(0 < lo <= hi and len(set(p["input_seconds"])) == 1 and p["equal"], kind)
    rows = two["results"][kind]
    need([(r["generation"],r["event_count_delta"]) for r in rows] == [([6,7],1),([7,7],0)], "events")
need(two["same_non_time_fields"] == two["paired_calls"] == 4 and two["byte_identical_stdout"] == 0, "sidecar")
summary["recovery_pairs"] = two["paired_calls"]
host = data["host"]
prefix = host["prefix"]
need(host["roster"] == data["all_features"][-1].split()[2], "roster digest")
need(data["all_features"][-1].split()[3:] == ["388","6290","108"], "inventory")
need([l.split()[1:3] for l in data["all_features"][:-1]] ==
     [[k,"0"] for k in ["fmt","check","lint","build","compile-tests"]], "build")
need(prefix["rows"] == prefix["zero_exit"] + prefix["nonzero_exit"] == 93, "partial roster")
need(prefix["passed_failed_ignored"] == [533,9,35], "partial counts")
bad = []
for name,code,counts,h,targets in host["files"]:
    need(code == 101 and len(targets) == counts[1] and digest(h), name)
    for t in targets:
        need(t["parent_marker"] in ("test_line","stdout_section"), "marker")
        bad.append((name,t["selector"]))
need(len(host["files"]) == 7 and len(bad) == len(set(bad)) == 9, "distinct registered failures")
need(host["pass_inferred"] == 0 and host["fixed_parent"] is False, "host gate")
summary["node_prefix_only"] = prefix["passed_failed_ignored"]
pq = {}
for key,stage in data["pq"].items():
    rows = stage["cases"]
    need(len({r[0] for r in rows}) == len(rows) == 22, key)
    for name,n,m,code,passed,failed,skipped,z,h in rows:
        need(n == passed+failed+skipped and m == skipped and z > 0 and digest(h), name)
        need((code == 0) == (failed == 0), "process exit")
    x = [sum(r[i] for r in rows) for i in [4,5,6]]
    need([len(rows), *x] == stage["summary"] and sum(x) == 127, key)
    pq[key] = x
need(pq == dict(s49pqgroup=[96,30,1], s50pqgroup=[125,1,1], s51pqgroup=[126,0,1]), "pq sequence")
summary["pq_runs_pass_fail_skip"] = pq
for job,r in data["hepta"].items():
    need(r["exit"] == 0 and r["cases"], job)
    for n,(code,t,z,h,tot,mark) in r["cases"].items():
        need(code == 0 and t > 0 and z > 0 and digest(h), n)
        if tot is not None:
            need(tot[0] == tot[1] > 0 and tot[2] >= 0, "nextest")
def test(job, name):
    return data["hepta"][job]["cases"][name][4]
need(test("s52snap","snap") == [4,4,210] and test("s52snap","bounded") == [19,19,195], "snapshot")
need(test("s51wait","whole-library")[:2] == [208,208], "earlier library")
need(test("s52snap","whole-library") == [212,212,2], "library")
need(data["whole"] == [208,212,2] and data["rust_scope"] == [6671,19], "scope")
for j in ["s51exit","s52exit"]:
    need(test(j,"exit1") == test(j,"exit2") == [1,1,3] and test(j,"default") == [3,3,1], j)
for j in ["s53obs","s54obs2"]:
    need(test(j,"ordinary") == [2,2,22] and test(j,"snap") == [212,212,2], j)
    for n in ["observe1","observe2"]:
        need(test(j,n) == [1,1,23], n)
        need(data["hepta"][j]["cases"][n][5] == "B04_OBSERVED live=2 generations=2 exact_inputs=2 terminals=2 distinct_witnesses=2 reopened=2 stop_absent=true learning_rows=0", "observer")
need(test("s54life","proposal") == test("s54life","lifetime") == [1,1,274], "same proposal")
summary["new_snapshot_cases"] = data["whole"][1]-data["whole"][0]
summary["learning_rows_from_observed_requests"] = 0
first = data["initial_disk"]
need(len(first) == 4 and all(len(x["starts"]) == 3 and not x["passed"] for x in first), "early starts")
starts = [l for x in first for l in x["starts"]]
need(sum("health_seen=true" in x for x in starts) == 6 and all("promoted=false" in x for x in starts), "health")
summary["initial_persistent_start"] = [0,len(starts)]
for k in ["paired","repeat"]:
    cases = data[k]
    need(len(cases) == 8 and [x[1] for x in cases] == [x[1] for x in cases][::-1], "reverse")
    need(Counter(x[1] for x in cases) == Counter(dc=2,dw=2,mc=2,mw=2), "balance")
    success = Counter()
    durations = {}
    for i,(idx,key,code,elapsed,z,h,lines) in enumerate(cases):
        need(idx == i and digest(h) and z > 0 and elapsed > 0 and len(lines)==1, key)
        fields = dict(term.split("=",1) for term in lines[0].split()[1:])
        need((fields["prepared"]=="true") == (key[1]=="w"), "setup")
        if code == 0:
            need(fields["promoted"] == fields["ready"] == "true", "ready")
            success[key] += 1
        durations.setdefault(key,[]).append(int(fields["setup_ms"])+int(fields["wait_ms"]))
    summary[k] = {"passes_out_of_two":{t:success[t] for t in durations},"setup_plus_wait_ms":durations}
need(summary["paired"]["passes_out_of_two"] == dict(dc=1,dw=2,mc=2,mw=2), "all arms")
for job,values in data["cache"].items():
    suite = {x[0]:x[-1] for x in values}
    need(all(x[1] == 0 and digest(x[3]) for x in values), "unit exit")
    need("fmt" in suite and "strict" in suite and suite["module"] == [11,0,0,973], "module")
    if job != "s53compose":
        need(suite["route"] == [4 if job=="s54route" else 5,0,2,0], "route")
r = data["rollback"]
a,b = r["phases"]
need(a["writer"] and not b["writer"] and r["distinct_processes"] and r["same_selection"], "actors")
need(r["revision"] == 3 and a["tcv1"] == b["tcv1"] and r["selected"] == b["tcv1"][0], "active")
need(a["score_sha256"] == b["score_sha256"] and len(set(a["score_sha256"])) == 2, "score digests")
need([b["current_calls"],b["history_calls"],b["blocked_current"]] == [1,1,1], "later reads")
need(r["scores"] == 3 * r["predictions"] == 1626 and r["changed"] == 103, "denominators")
need(not any(r[x] for x in ["global","power_loss","wan"]), "test scope")
summary["distinct_score_entries"] = r["scores"]
inv = data["inventory"]
need(inv["sha"] == refs[3][0] and inv["blobs"] == 41908 and inv["bytes"] == 3982280842, "data provenance")
need(inv["profiles"]["original_digests"] == 20 and inv["profiles"]["matched_documents"] == 0 and inv["db_shapes"] == 12, "inventory")
need(not any(inv[x] for x in ["db_business_rows","other_member_content","accepted"]), "scope")
need([(x[0],x[1],x[-1]) for x in data["pn5"]] == [("-B","0",24),("-BO","0",24)], "streams")
need(len(data["plans"]) == 10 and all("NO_READY_ACCOUNT True" in x for x in data["plans"]), "cloud")
summary["wan_accepted"] = inv["accepted"]
need([p[5:] for p in data["owners"]] == [[1,1,274],[8,8,267],[1,1,274],[275,275,0]], "owners")
need(all(x[1]==0 and digest(x[4]) for x in data["owners"]), "agent receipts")
need(len(data["extra_plans"])==4, "plans")
summary["agentd_default_passed"] = data["owners"][-1][-2]
summary["decision"] = data["qualification"]
print(json.dumps(summary, sort_keys=True, indent=2))
