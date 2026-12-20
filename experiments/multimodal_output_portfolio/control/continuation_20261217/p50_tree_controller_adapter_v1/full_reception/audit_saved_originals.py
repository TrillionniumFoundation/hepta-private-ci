"""Read-only audit of completed T56 originals and original reception records.
Never imports archived source, a model, codec, evaluator, DP, LP, or exp/log code.
"""
import base64
import hashlib
import json
from collections import Counter
from fractions import Fraction
from pathlib import Path

BASE = Path("/workspace/scratch/722d298732ac/.audit_tmp/p50_tree_controller_adapter_v1")
ORIG = BASE / "actual_reception_complete"
AUDIT = BASE / "full_reception"
CHECKS = 0


def check(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def rat(x):
    check(isinstance(x, list) and len(x) == 2, "rational shape")
    n, d = int(x[0]), int(x[1])
    check(d > 0, "positive denominator")
    return Fraction(n, d)


def pair(x):
    return [str(x.numerator), str(x.denominator)]


def nearest_even(x):
    sign = -1 if x < 0 else 1
    n, d = abs(x.numerator), x.denominator
    q, r = divmod(n, d)
    return sign * (q + int(2 * r > d or (2 * r == d and q % 2 == 1)))


def main():
    spec = read_json(BASE / "reception_pack_preparation/INPUT.json")
    pins = spec["all_files"]
    names = {str(p.relative_to(ORIG)) for p in ORIG.rglob("*") if p.is_file()}
    check(names == set(pins) and len(names) == 56, "exact 56-original namespace")
    identities = {}
    for name in sorted(names):
        p = ORIG / name
        check(not p.is_symlink(), "no symlink original")
        b = p.read_bytes()
        check(len(b) == pins[name]["bytes"], "original size " + name)
        check(digest(b) == pins[name]["sha256"], "original SHA " + name)
        identities[name] = {"bytes": len(b), "sha256": digest(b), "git_blob": git(b)}
    check(sum(x["bytes"] for x in identities.values()) == 45965732, "56 total bytes")

    manifest = read_json(ORIG / "run_01/ARTIFACT_MANIFEST.json")
    mnames = set()
    for row in manifest["files"]:
        name = "run_01/" + row["name"]
        check(name not in mnames, "manifest unique")
        mnames.add(name)
        check(identities[name] == {k: row[k] for k in ("bytes", "sha256", "git_blob")}, "manifest identity")
    check(len(mnames) == 37 and manifest["complete"] is True, "37+self science manifest")
    check(mnames | {"run_01/ARTIFACT_MANIFEST.json"} == {x for x in names if x.startswith("run_01/")}, "science namespace")
    check(sum(identities[n]["bytes"] for n in mnames) == manifest["total_before_manifest"], "science before-manifest bytes")
    collection = read_json(ORIG / "carrier/COLLECTION.json")
    check(collection["complete"] is True and len(collection["files"]) == 38, "carrier collection complete")
    for name, p in collection["files"].items():
        ident = identities["run_01/" + name]
        check(p == {k: ident[k] for k in ("bytes", "sha256")}, "collection identity")
    carrier = read_json(ORIG / "carrier/RECEIPT.json")
    verify = read_json(ORIG / "run_01/verification.json")
    receipt = read_json(ORIG / "run_01/process_receipt.json")
    result = read_json(ORIG / "run_01/RESULT.json")
    terminal_bytes = (BASE / "NORMAL_SCIENCE_TERMINAL.json").read_bytes()
    terminal = json.loads(terminal_bytes)
    check(terminal["job_id"] == "1a291f7459b-774e-b5fc" and terminal["state"] == "succeeded" and terminal["exit_code"] == 0, "normal terminal")
    check(all(terminal[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed")), "durable complete terminal")
    check(all(terminal[k] is False for k in ("automatic_retry", "cancelled", "timed_out")), "no scientific retry/cancel/timeout")
    check(carrier["complete"] is True and carrier["process_exit_code"] == 0 and carrier["unit_stopped_observed"] is True, "carrier complete stopped")
    check(carrier["scientific_start_attempts"] == 1 and carrier["scientific_retries"] == 0 and carrier["unknown_lifecycle"] is False, "one known science lifecycle")
    check(carrier["outer_and_scientific_cgroups_are_distinct"] is True and carrier["aggregate_memory_claimed_as_1GiB"] is False, "distinct resource groups")
    check(verify["complete"] is True and verify["program_exit_code"] == 0 and receipt["complete"] is True and receipt["program_exit_code"] == 0, "science complete")
    check(result["status"] == "COMPLETE_FIXED_COLUMN_FORWARD_LAWS" and result["acceptance_or_deployment"] is False and result["deployment_accepted"] is False, "no acceptance")
    check(result["weights_updated"] is False and result["promise_values_installed"] is False, "no parameter or promise install")
    check(result["generator_checkpoint"] == verify["current_checkpoint"] == "677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8" and verify["floor_checkpoint"] == "95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2", "fixed677d current and original95899 floor")
    check(result["full_trees"] == 22 and result["actual_head_outputs"] == 1672 and result["generation_decodes"] == 1672, "recorded science schedule")
    check(result["reference_policy_calls"] == 198 and result["column_act_calls_for_enumeration"] == 990, "recorded policy calls")
    check(result["new_entropy_calls"] == result["new_exp_log_DP_LP_calls"] == result["general_recursive_evaluator_calls"] == 0, "recorded no new solver/recursive work")
    resources = read_json(ORIG / "run_01/runtime_resources.json")
    for key in ("cgroup_initial", "cgroup_final"):
        cg = resources[key]
        check(cg["memory_max_bytes"] == 1073741824 and cg["swap_max_bytes"] == 0 and cg["cpu_max"] == ["100000", "100000"], "recorded science cgroup")
    unit = dict(line.split("=", 1) for line in (ORIG / "carrier/unit_final.stdout").read_text().splitlines() if "=" in line)
    check(unit["MainPID"] == "0" and unit["ActiveState"] == "inactive" and unit["SubState"] == "dead", "final stopped unit observation")

    graph_summaries, representatives = [], {}
    modes = ("text", "image", "audio", "video")
    for pin in result["graphs"]:
        name = "run_01/" + pin["name"]
        check({k: pin[k] for k in ("bytes", "sha256", "git_blob")} == identities[name], "RESULT graph identity")
        g = read_json(ORIG / name)
        t = g["tree"]
        key = (g["domain"], g["policy_root_key_hex"])
        check(g["domain"] == pin["domain"] and g["policy_root_key_hex"] == pin["policy_root_key_hex"], "graph domain/root")
        check(t["controller"]["private_column_id"] == pin["private_column_id"], "private-column identity")
        nodes, payloads, leaves, branches = t["policy_nodes"], t["payloads"], t["leaves"], t["first_branches"]
        check((len(nodes), len(payloads), len(leaves), len(branches)) == (9, 76, 73, 8), "9/76/73/8 graph")
        check((len(t["controller_events"]), len(t["event_graph"]["decision_edges"]), len(t["event_graph"]["physical_edges"]), len(t["event_graph"]["terminal_leaf_links"])) == (127, 45, 81, 73), "saved event graph counts")
        check(t["integer_total"] == 1024 and t["failure_probability_count"] == 0, "recorded D1024 no failure")
        check(t["physical_elapsed_time_measured"] is None and t["controller"]["actual_source_cost"] is None, "unknown time/cost retained")
        check(t["promise_values_installed"] is False and t["rng_calls"] == 0, "fixed column scope")
        q = []
        for payload in payloads:
            raw = bytes.fromhex(payload["raw_hex"])
            check(len(raw) == payload["bytes"] and len(raw) <= 32768, "full payload size")
            check(digest(raw) == payload["sha256"], "full payload SHA")
            check(payload["mode"] in modes, "payload modality")
            v = rat(payload["quality"])
            check(0 <= v <= 1, "saved payload quality range")
            q.append(v)
        check(Counter(x["mode"] for x in payloads) == Counter({m: 19 for m in modes}), "19 occurrences per modality")
        for node in nodes:
            c = node["integer_counts"]
            check(node["legal_actions"] == [0, 1, 2, 3, 4] and len(c) == 5 and all(type(x) is int and x >= 1 for x in c) and sum(c) == 16, "saved D16 menu")
            check(max(c) <= 10 and all(2*c[i] + c[j] <= 22 for i in range(5) for j in range(5) if i != j), "saved count P membership")
            check([rat(x) for x in node["exact_action_probabilities"]] == [Fraction(x, 16) for x in c], "exact saved probabilities")
            check(node["private_column_id"] == pin["private_column_id"], "node column identity")
        if g["domain"] == "actor_feature":
            aliases = {}
            for node in nodes:
                k = node["actor_feature_key_hex"]
                if k in aliases:
                    check(aliases[k] == node["integer_counts"], "within-column same full actor feature")
                aliases[k] = node["integer_counts"]
        check(leaves[0]["path"] == ["STOP"] and leaves[0]["count"] == 64*nodes[0]["integer_counts"][4], "root STOP count")
        covered = {0}
        for branch in branches:
            i, a = branch["policy_node"], branch["first_action"]
            check(i in range(1, 9) and a == (i - 1)//2, "canonical branch correspondence")
            stop = branch["stop_leaf"]
            check(leaves[stop]["count"] == 2*nodes[0]["integer_counts"][a]*nodes[i]["integer_counts"][4], "child STOP count")
            covered.add(stop)
            for j, ll in enumerate(branch["refine_leaves"]):
                check(len(ll) == 2, "two saved innovation outcomes")
                for li in ll:
                    check(leaves[li]["count"] == nodes[0]["integer_counts"][a]*nodes[i]["integer_counts"][j], "depth2 count")
                    covered.add(li)
        check(covered == set(range(73)) and sum(x["count"] for x in leaves) == 1024, "full leaf law")
        for leaf in leaves:
            check(len(leaf["payload_ids"]) == 4 and [payloads[i]["mode"] for i in leaf["payload_ids"]] == list(modes), "leaf modality references")
            quality, fee, reward = rat(leaf["quality"]), rat(leaf["fee"]), rat(leaf["reward"])
            check(quality - fee == reward, "saved net reward/cost")
            check(nearest_even(reward*(1 << 32)) == leaf["reward_q32_raw"], "saved reward Q32 rounding")
        if key in representatives:
            old = representatives[key]
            check(old["payloads"] == payloads, "same root canonical raw payloads across columns")
            check([{k:v for k,v in x.items() if k not in ("count", "terminal_event")} for x in old["leaves"]] == [{k:v for k,v in x.items() if k not in ("count", "terminal_event")} for x in leaves], "same root saved terminal values across columns")
        else:
            representatives[key] = t
        means = [sum(Fraction(x["count"], 1024)*q[x["payload_ids"][m]] for x in leaves) for m in range(4)]
        graph_summaries.append({"name":name,"domain":g["domain"],"root_key":g["policy_root_key_hex"],"quality_from_saved_payload_scores":[pair(x) for x in means],"raw_payloads":76,"leaf_count":73})
    check(len(graph_summaries) == 22 and len(representatives) == 16, "22 columns /16 domain roots")
    root_rows = []
    for row in result["root_laws"]:
        key = (row["domain"], row["policy_root_key_hex"])
        t = representatives[key]
        for endpoint, rec in row["endpoints"].items():
            u = [rat(x) for x in rec["occupancy"]]
            check(len(u) == 45 and sum(u[:5]) == 1, "reported occupancy root")
            reach = [Fraction(1)] + [u[a]/2 for a in range(4) for _ in range(2)]
            for i in range(9):
                v = u[5*i:5*i+5]
                check(sum(v) == reach[i] and all(reach[i]/16 <= x <= 10*reach[i]/16 for x in v), "reported occupancy flow/count bounds")
                check(all(2*v[a] + v[b] <= 22*reach[i]/16 for a in range(5) for b in range(5) if a != b), "reported occupancy P facets")
            masses = [Fraction(0)]*73
            masses[0] = u[4]
            for branch in t["first_branches"]:
                i = branch["policy_node"]
                masses[branch["stop_leaf"]] = u[5*i+4]
                for a, ll in enumerate(branch["refine_leaves"]):
                    for li in ll:
                        masses[li] = u[5*i+a]/2
            check(sum(masses) == 1, "reported occupancy induced leaf mass")
            means = [sum(masses[k]*rat(t["payloads"][leaf["payload_ids"][m]]["quality"]) for k,leaf in enumerate(t["leaves"])) for m in range(4)]
            check(means == [rat(x) for x in rec["quality"]], "root quality from saved scores/occupancy")
            kappa = [rat(x) for x in row["original_kappa"]]
            check(all(x >= y for x,y in zip(means,kappa)), "original per-root four floors")
            ci = [rat(x) for x in rec["cost_interval"]]
            check(0 <= ci[0] <= ci[1], "saved cost interval ordered")
            root_rows.append({"domain":row["domain"],"root_key":row["policy_root_key_hex"],"endpoint":endpoint,"quality":[pair(x) for x in means]})
    check(len(root_rows) == 32 and rat(result["global_prior"]) == Fraction(1,8), "16 roots x2 endpoints, prior1/8")
    for domain, endpoints in result["global_cost_intervals"].items():
        rows = [x for x in result["root_laws"] if x["domain"] == domain]
        check(len(rows) == 8, "eight roots per domain")
        for ep, ci in endpoints.items():
            check([sum(rat(x["endpoints"][ep]["cost_interval"][j]) for x in rows)/8 for j in range(2)] == [rat(x) for x in ci], "saved global interval average")
    report = {"schema":"hepta.p50.real-tree.full-reception-saved-audit.v1","complete":True,"checks":CHECKS,"original_files":56,"original_bytes":45965732,"science_files":38,"carrier_files":18,"graphs":graph_summaries,"root_endpoint_saved_quality_checks":root_rows,"identities":identities,"normal_terminal":{"bytes":len(terminal_bytes),"sha256":digest(terminal_bytes),"git_blob":git(terminal_bytes)},"scope":{"new_model_codec_solver_or_exp_log_calls":0,"new_H_processes":0,"quality_recomputed_from_raw_media":False,"quality_reaggregated_from_saved_scores":True,"public_history_framing_recompiled":False,"authorization_or_deployment_verified":False,"source_reported_actual_calls_preserved":True,"collected_final_unit_default_properties_are_not_runtime_resource_limits":True,"original_unknown_pack_status_unchanged":True}}
    (AUDIT/"FULL56_SAVED_AUDIT.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"complete":True,"checks":CHECKS,"files":56,"graphs":22,"bytes":45965732}))


if __name__ == "__main__":
    main()
