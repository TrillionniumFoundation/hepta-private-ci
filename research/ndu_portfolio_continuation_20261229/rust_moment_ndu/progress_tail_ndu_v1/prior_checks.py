"""Pinned old observations and fixed rejection fixtures; no old native rerun."""
import hashlib
import json
import math
from pathlib import Path
from tail_codec import encode, integer, number, words


def identity(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def load_priors(root, manifest_path):
    declaration = json.loads(Path(manifest_path).read_text())
    paths = declaration["files"]
    for relative, expected in paths.items():
        if identity((root/relative).read_bytes()) != expected:
            raise ValueError("prior identity changed: "+relative)
    graphs = {}
    for budget in (1_000_000, 1_300_000, 1_610_000):
        rel = f"results/b{budget}-native_ndu/GRAPH.json"
        graph = json.loads((root/rel).read_text())
        if graph["profile_words"] != words([1.0,.02,.005,.1,4.0,.02]):
            raise ValueError("old graph exact profile differs")
        graphs[budget] = (graph, paths[rel])
    return declaration, graphs


def compare_prior(root, case, result, native_receipt):
    base = root/f"results/b{case['prior_budget']}-native_ndu"
    raw = (base/"native_plan/stdout.tsv").read_bytes()
    input_raw = (base/"native_plan/input.tsv").read_bytes()
    receipt = json.loads((base/"native_plan/NATIVE_RECEIPT.json").read_text())
    if (receipt["returncode"] != 0 or receipt["external_timeout"] or not receipt["numerical_gate_passed"]
            or receipt["stdin_sha256"] != identity(input_raw)["sha256"]
            or receipt["stdout_sha256"] != identity(raw)["sha256"]
            or receipt["executable_sha256"] != "ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321"):
        raise ValueError("old observation binding")
    rows = raw.decode("ascii").splitlines()
    graph = json.loads((base/"GRAPH.json").read_text())
    bindings = [graph["bindings"][k] for k in ("objective_digest","model_generation","cost_schema_digest","state_map_digest")]
    if (rows[0] != "HEPTA_FINITE_NDU_DAG_RESULT_V1" or rows[1].split("\t") != ["BIND",*bindings]
            or rows[2].split("\t") != ["INPUT",identity(input_raw)["sha256"]]
            or rows[3].split("\t") != ["PROFILE",*graph["profile_words"]]
            or rows[4].split("\t") != ["COUNTS",str(graph["layer_count"]),str(len(graph["nodes"])),str(len(graph["actions"]))]):
        raise ValueError("old root belongs to another graph")
    row = rows[5].split("\t")
    if len(row) != 8 or row[:2] != ["ROOT",str(graph["initial_state_id"])] or rows[6] != "AUTHORITY\tDENY_ALL":
        raise ValueError("old root shape")
    old_optimal, old_policy = list(map(number,row[2:4])), list(map(number,row[4:6]))
    old_gap, old_work = number(row[6]), integer(row[7])
    if old_work != receipt["completed_operations"] or not 0 <= old_gap <= 1e-8:
        raise ValueError("old gap/work differs from original receipt")
    overlap = [max(old_optimal[0],result["optimal"][0]), min(old_optimal[1],result["optimal"][1])]
    if overlap[0] > overlap[1]:
        raise ValueError("same generation target intervals do not overlap")
    return dict(old_optimal=old_optimal, old_policy=old_policy, old_gap=old_gap,
        new_optimal=result["optimal"], new_policy=result["policy"], same_target_overlap=overlap,
        old_work=old_work, new_work=result["work"], declared_meter_ratio=result["work"]/old_work,
        old_observed_wall_seconds=receipt["wall_seconds"], new_observed_wall_seconds=native_receipt["wall_seconds"],
        observed_single_run_wall_ratio=native_receipt["wall_seconds"]/receipt["wall_seconds"],
        old_setup_fee_ticks=10_000_000+old_work, new_setup_fee_ticks=10_000_000+result["work"],
        old_state_count=len(graph["nodes"]), new_state_counts=case["counts"],
        different_counter_arithmetic_is_not_cpu_acceleration=True,
        setup_fee_is_declared_preference_not_measured_cpu_cost=True,
        repeated_benchmark_or_full_setup_optimality_claim=False, old_native_reruns=0)


def malformed(base_case, boundary_case):
    base = encode(base_case).decode()
    def replace(old, new):
        if old not in base:
            raise ValueError("bad fixture mutation anchor")
        return base.replace(old,new,1).encode()
    def profile(index, value):
        old = "PROFILE\t"+"\t".join(words(base_case["profile"]))
        p = list(base_case["profile"]); p[index] = value
        return replace(old,"PROFILE\t"+"\t".join(words(p)))
    first_binding = "BIND\t"+base_case["bindings"][0]
    cases = [
        ("bad_version", replace("HEPTA_PROGRESS_TAIL_NDU_V1","HEPTA_PROGRESS_TAIL_NDU_V9")),
        ("missing_final_lf", base[:-1].encode()), ("space", replace("NODE\t0","NODE 0")),
        ("uppercase_binding", replace(first_binding,"BIND\t"+"A"*64)),
        ("delta_two", profile(0,2.0)), ("lambda_equals_rho", profile(2,base_case["profile"][1])),
        ("beta_m_exceeds_one", profile(3,.5)), ("bound_above_four", profile(4,8.0)),
        ("nan_rho", profile(1,float("nan"))), ("leading_zero", replace("GRAPH\t3","GRAPH\t03")),
        ("wrong_scale", replace("10000000000\nNODE","10000000001\nNODE")),
        ("duplicate_node_id", replace("NODE\t1\t1","NODE\t0\t1")),
        ("layer_outside", replace("NODE\t1\t1","NODE\t1\t40")),
        ("sixteen_services", replace("NODE\t0\t0\t2","NODE\t0\t0\t16")),
        ("wrong_tail_id", replace("TAIL\t0\t","TAIL\t1\t")),
        ("positive_terminal", replace("TAIL\t0\t-12000000000","TAIL\t0\t12000000000")),
        ("negative_zero", replace("TAIL\t0\t-12000000000","TAIL\t0\t-0")),
        ("terminal_outside", replace("TAIL\t0\t-12000000000","TAIL\t0\t-40000000001")),
        ("fee_outside", replace("TAIL\t0\t-12000000000\t100000000","TAIL\t0\t-12000000000\t2500000001")),
        ("self_edge", replace("ACTION\t0\t0\t300000000\t1","ACTION\t0\t0\t300000000\t0")),
        ("skip_layer", replace("ACTION\t0\t0\t300000000\t1","ACTION\t0\t0\t300000000\t3")),
        ("wrong_edge_count", replace("GRAPH\t3\t6\t8","GRAPH\t3\t6\t7")),
        ("extra_record", (base+"JUNK\n").encode()),
    ]
    raw = encode(boundary_case).decode()
    old = "PROFILE\t"+"\t".join(words(boundary_case["profile"]))
    p = list(boundary_case["profile"]); p[5] = math.nextafter(.25,0.0)
    cases.append(("exact_dyadic_reward_reject",raw.replace(old,"PROFILE\t"+"\t".join(words(p)),1).encode()))
    assert len(cases) == len({x[0] for x in cases}) == len({x[1] for x in cases}) == 24
    return cases
