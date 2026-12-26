"""Read two fixed public native qualification archives. No archived code is executed."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import sqlite3
import sys
import tarfile
from tempfile import TemporaryDirectory

from dispatch_policy import Policy, wire
from head_profile import Head, evaluate_checked, sha, shared
from prefix import require

PINS = {
    "NATIVE_INFERENCE_PORT_V1.tar.xz":
        ("7d3baece3f1e1726c0d3884af8563ec1353d47cb60b04aa1cb4a4487ed9f88f2", 6),
    "SEMANTIC_ROUTER_DEVELOPMENT_V1.tar.xz":
        ("5a11a7adb965efaa9478e6569d61d288cd2cc4c0e60118d505f5bb7539a49dac", 96),
}


def parse(raw):
    p = json.loads(raw)
    require(p["profile"] == "hepta.native.cell-circuit.v2" and
            "encoder_identity" not in p and 1 <= len(p["cases"]) <= 256, "v2")
    encoder = bytes.fromhex(p["encoder_digest"])
    def head(r):
        h = Head(r["cell_id"], p["generation"], encoder, r["input_width"],
                 r["action_width"], tuple(r["weights_q24"]), tuple(r["bias_q24"]),
                 r["abstain_threshold_q24"]).sealed()
        require(h.key.hex() == r["expected_head_digest"], "archived head")
        return h
    edges = tuple((r["edge_id"], head(r["head"])) for r in p["branches"])
    margin = p["minimum_margin_q24"]
    require((p.get("selection_rule") == "first_maximum" and margin == 0) or
            ("selection_rule" not in p and margin > 0), "selection")
    policy = Policy(head(p["router"]), edges, p["abstain_edge"],
                    sha(p["input_schema"].encode()), sha(p["output_schema"].encode()), margin)
    require(len({r["request_id"] for r in p["cases"]}) == len(p["cases"]), "requests")
    return p["cases"], policy


def native_receipt(policy, name, batch):
    # The qualification driver stores the route decision outside the numerical receipt.
    shadow = policy.decide(name, batch)
    values, (_, receipt) = evaluate_checked(policy.router, batch)
    decision = shadow["model_receipt_digest"]
    inner = dict(shadow, model_receipt_digest=receipt.hex(), propensity_micros=1_000_000)
    return decision, inner, values[:-2]


def choose(scores, abstain):
    winners = [i for i, score in enumerate(scores) if score == max(scores)]
    return winners[0] if not abstain and len(winners) == 1 else None


def database(files, base):
    db, = [n for n in files if n.startswith(base+"native/") and n.endswith("automation_1.sqlite3")]
    with TemporaryDirectory() as temp:
        path = Path(temp)/"copy.db"
        path.write_bytes(files[db])
        if db+"-wal" in files:
            Path(str(path)+"-wal").write_bytes(files[db+"-wal"])
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as cx:
            cx.execute("PRAGMA trusted_schema=OFF")
            cx.execute("PRAGMA query_only=ON")
            require(cx.execute("PRAGMA quick_check").fetchall() == [("ok",)], "readback")
            definitions = {}
            for key, digest, raw in cx.execute(
                    "SELECT circuit_id,definition_digest,definition_json FROM circuit_v2_definitions"):
                data = json.loads(raw)
                require(data.pop("definition_digest") == digest == sha(wire(
                        dict(schema_version=2, **data))).hex(), "canonical definition")
                require(not data["capability_set"] and
                        all(n["role"] != "effect" for n in data["nodes"]), "inert only")
                definitions[key] = (digest, data)
            runs = {}
            for k, c, h, s in cx.execute(
                    "SELECT run_id,circuit_id,definition_digest,state FROM circuit_v2_runs"):
                require(definitions[c][0] == h, "run version")
                runs[k] = s
            rows = {}
            for run, node, state, inputs, completion in cx.execute(
                    "SELECT run_id,node_id,state,input_digest,completion_json "
                    "FROM circuit_v2_activations"):
                require((run, node) not in rows and run in runs, "activation")
                rows[run, node] = (state, inputs, json.loads(completion) if completion else None)
            return definitions, runs, rows


def check_one(files, base):
    result = json.loads(files[base+"CALL_RESULT.json"])
    raw = files[base+"profile.json"]
    old = json.loads(files[str(PurePosixPath(base).parent/"PORT_FREEZE.json")])
    actions = old["actions"]
    require(len(actions) == len(set(actions)) and old["production_authority_claimed"] is False
            and result["production_authority_claimed"] is False, "port scope")
    profile = json.loads(raw)
    profile["cases"] = []
    require(profile == old["profile"], "parent profile")
    cases, policy = parse(raw)
    require(all(h.actions == len(actions) for _, h in policy.edges), "action width")
    case, = cases
    name = case["request_id"]
    x = tuple(case["features_q24"])
    batch = shared(policy.router.epoch, policy.router.encoder, policy.cells, x, x)
    decision, inner, router = native_receipt(policy, name, batch)
    edge = inner["selected_edge_id"]
    prepared = json.loads(files[base+"native/prepare.jsonl"])
    require(sha(raw).hex() == prepared["profile_digest"] == result["profile_sha256"]
            and prepared["policy_digest"] == policy.key.hex()
            and prepared["request_id"] == name and prepared["decision_digest"] == decision
            and prepared["selected_edge"] == edge and prepared["child_evaluations"] == 0
            and prepared["router_logits_q24"] == list(router), "prepare")
    defs, runs, rows = database(files, base)
    parent = defs["qual-cell-route"][1]
    require(parent["route_policy_digest"] == policy.key.hex() and
            parent["parameter_bundle_digest"] == policy.candidates.hex() and
            len(defs) == 1+len(policy.edges), "parent")
    for i, (_, child) in enumerate(policy.edges):
        definition = defs["qual-child-"+str(i)][1]
        require(definition["parameter_bundle_digest"] == child.key.hex() ==
                definition["route_policy_digest"], "child definition")
    state, inputs, complete = rows["case-0", "router"]
    require(state == "completed" and inputs == complete["output_digest"] == batch.emitted.hex()
            and complete["receipt_digest"] == decision and complete["decision_receipt"] == inner
            and complete["selected_edge_id"] == edge, "persisted decision")
    exits = [c["exit"] for c in result["processes"]]
    resumed = files[base+"native/resume.jsonl"].strip()
    if result["status"] == "failed":
        require(exits == [0, 1] and not resumed and not result.get("native") and
                set(runs.values()) == {"running"} and len(runs) == 2, "failed child")
        try:
            evaluate_checked(dict(policy.edges)[edge], batch)
        except ValueError as err:
            require(str(err) in {"result range", "value or uncertainty"}, "numerical refusal")
            return "numerical_refusal", len(defs), len(rows)
        raise ValueError("missing refusal")
    log = json.loads(resumed)
    require(exits == [0, 0] and result["status"] == "completed" and log == result["native"]
            and log["recovered_exact_decision"] is True and log["selected_edge"] == edge
            and result["production_authority_claimed"] is False
            and log["circuit_state"] == runs["case-0"],
            "process recovery")
    if edge == policy.defer:
        require("task_success_claimed" not in log and log["child_evaluations"] == 0 and runs == {"case-0": "abstained"} and
                result["semantic_abstain"] is True and len(rows) == 2, "route abstention")
        return "router_stop", len(defs), len(rows)
    i, = [i for i, (k, _) in enumerate(policy.edges) if k == edge]
    h = policy.edges[i][1]
    scores, (stop, receipt) = evaluate_checked(h, batch)
    action = choose(scores[:-2], stop)
    require(result["action"] == (None if action is None else actions[action]), "action label")
    run = "case-0-child-"+str(i)
    require(log["task_success_claimed"] is False and log["decision_digest"] == decision
            and log["child_evaluations"] == 1 and
            log["child_logits_q24"] == result["logits_q24"] == list(scores[:-2])
            and log["child_head_digest"] == h.key.hex() and log["child_cell_id"] == h.cell
            and log["child_action_digest"] == receipt.hex() and log["child_abstain"] is stop
            and result["semantic_abstain"] is (action is None) and result["selected_index"] == i,
            "child action")
    require(len(rows) == 5 and len(runs) == 2 and runs[run] == runs["case-0"] == "succeeded"
            and rows["case-0", "child-"+str(i)][2]["child_run_id"] == run
            and rows[run, "evaluate"][1] == batch.emitted.hex(), "child link")
    for k, (state, _, body) in rows.items():
        if k[1] != "router":
            require(state == "completed" and
                    body["output_digest"] == body["receipt_digest"] == receipt.hex(), "return")
    return ("child_stop" if stop else "tie" if action is None else "suggestion"), len(defs), len(rows)


def audit(path):
    expected, count = PINS[path.name]
    require(sha256(path.read_bytes()).hexdigest() == expected, "archive pin")
    with tarfile.open(path, "r:xz") as tar:
        selected = [m for m in tar if m.isfile() and m.name.endswith(
            ("profile.json", "CALL_RESULT.json", "PORT_FREEZE.json", "prepare.jsonl", "resume.jsonl",
             "automation_1.sqlite3", "automation_1.sqlite3-wal"))]
        require(sum(m.size for m in selected) < 64*1024**2, "archive bound")
        data = {m.name: tar.extractfile(m).read() for m in selected}
        require(len(data) == len(selected), "archive members")
    roots = sorted(k.removesuffix("CALL_RESULT.json") for k in data if k.endswith("CALL_RESULT.json"))
    require(len(roots) == count, "coverage")
    evidence = [check_one(data, root) for root in roots]
    return dict(sha256=expected, calls=count, outcomes=Counter(x for x, _, _ in evidence),
                definitions=sum(n for _, n, _ in evidence), activations=sum(n for _, _, n in evidence))


if __name__ == "__main__":
    print(json.dumps({k: audit(Path(sys.argv[1])/k) for k in PINS}, sort_keys=True, indent=2))
