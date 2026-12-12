"""Independent cross-artifact ID checks; recorded data only."""
from pathlib import Path
from hashlib import sha256
import tarfile
import json
import sys


def require(v, name):
    if not v:
        raise ValueError(name)


def sha(s):
    return sha256(s).hexdigest()


def unpack(p, expected):
    require(sha(p.read_bytes()) == expected, "archive changed")
    with tarfile.open(p) as tf:
        return {m.name:tf.extractfile(m).read() for m in tf if m.isfile()}


def audit(root):
    first = Path(__file__).with_name("JOIN_V1.json")
    require(sha(first.read_bytes()) == "ed42d6e190e96b6eb7d6aa802f5553ce5c70444e8503db58aeb0fa8fd4788969", "prior")
    prior = json.loads(first.read_text())
    pins = {"prior_join": sha(first.read_bytes()), "study": prior["sources"]["study"],
            "native": prior["sources"]["native"],
            "artifact": "eac423f145d8fbdd48780a39e005f1267575797ac90665749e8ce4fe1068e02e"}
    study = unpack(root/"action_edit/study_artifacts.tar.xz", pins["study"])
    native = unpack(root/"action_edit/native_materializer/NATIVE_EVIDENCE_V3.tar.xz", pins["native"])
    artifact = unpack(root/"episode_pipeline/actual_model/ACTUAL_EVIDENCE.tar.gz", pins["artifact"])
    indices = json.loads(study["feedback_action_proposal_v1/CASE_INDEX.json"])
    index = {row["request_id"]:row for row in indices}
    dataset = json.loads(native["inputs/dataset.json"])
    original = {r["episode"]["episode_id"]:r for rr in dataset["splits"].values() for r in rr}
    lp = json.loads(native["lp-native-v1/RESULT.json"])
    table = {r["request_id"]:r for r in lp["comparisons"]}
    for k,r in index.items():
        require(r["parent_logits_q24"]==table[k]["parent"]["router"]["action_logits_q24"] and
                r["parent_action"]==table[k]["parent"]["route_index"], "parent index")
    report = json.loads(artifact["RESULT.json"])
    require(report["source_native_result_sha256"]==sha(native["lp-native-v1/RESULT.json"]), "policy input")
    sequence = []
    for line in artifact["recorded-features.tsv"].decode().splitlines()[1:]:
        key, xs = line.split("\t")
        require(list(map(int, xs.split(","))) == original[key]["features_q24"], "recorded features")
        sequence.append(key)
    require(len(sequence)==len(set(sequence))==16 and set(sequence)==set(original), "feature coverage")
    for side in ["parent","candidate"]:
        lines = artifact[side+".replay.tsv"].decode().splitlines()
        header = lines[5].split("\t")
        rows = [dict(zip(header,line.split("\t"),strict=True)) for line in lines[6:]]
        require([r["request_id"] for r in rows]==sequence, "replay order")
        for r in rows:
            base = table[r["request_id"]][side]
            require(r["selected_action"]==base["route_edge"] and
                    list(map(int,r["logits_q24"].split(",")))==base["router"]["action_logits_q24"],
                    "policy route")
    references = {"feedback_action_proposal_v1/REQUEST.json":"lp-native-v1",
                  "feedback_action_paired_solvers_v1/HIGHS_REQUEST.json":"lp-native-v1",
                  "feedback_action_paired_solvers_v1/SLSQP_REQUEST.json":"slsqp-native-v1",
                  "feedback_action_robust_r32_v1/REQUEST.json":"robust-r32-v1"}
    for src, key in references.items():
        require(study[src]==native[key+"/request.json"], "solver request bytes")
    exact=(root/"action_edit/independent_review/OPTIMAL_REQUEST.json").read_bytes()
    pins["integer_request"]=sha(exact)
    require(exact==native["integer-optimal-v1/request.json"], "integer request")
    envelope_counts = {}
    for solver in ["lp","slsqp"]:
        tag=solver+"-native-v1"
        records=json.loads(native[tag+"/RESULT.json"])
        map_by_id={r["request_id"]:r["candidate"] for r in records["comparisons"]}
        for version in ["v1","v2"]:
            label = f"feedback_action_feature_envelopes_{solver}_{version}/RESULT.json"
            result = json.loads(study[label])
            ids = [r["request_id"] for r in result["rows"]]
            require(len(ids)==16 and set(ids)==set(original), "envelope membership")
            for r in result["rows"]:
                native_row=map_by_id[r["request_id"]]
                require(r["candidate_route_index"]==native_row["route_index"] and
                        "ABCD"[r["selected_child_semantic_index"]]==native_row["semantic_action"], "envelope center")
            envelope_counts[label]=len(ids)

    gradients=[]
    for trial in range(6):
        raw=study[f"feedback_action_gradient_v1/RUN_{trial:02d}.json"]
        for checkpoint in json.loads(raw)["checkpoints"]:
            r = checkpoint["assessment"]
            valid, failed = set(), {e["request_id"] for e in r["failures"]}
            for item in r["readouts"]:
                k = item["request_id"]
                require(k not in valid and k in original and item["role"]==index[k]["feedback_role"]+"s", "gradient role")
                valid.add(k)
                if item["role"]=="guards":
                    diff = max(abs(x-y) for x,y in zip(item["action_logits_q24"],index[k]["parent_logits_q24"],strict=True))
                    require(diff==item["maximum_logit_change_q24"], "guard score identity")
                else:
                    u,v = item["action_logits_q24"]
                    require(v-u==item["target_gap_q24"], "feedback gap")
            require(valid.union(failed)==set(original) and failed, "rejected gradient membership")
            gradients.append({"trial":trial,"step":checkpoint["step"],"readouts":len(valid),"failed":len(failed)})
    path=root/"state_value_diagnostic/RESULT.json"
    pins["state_value"]=sha(path.read_bytes())
    contrast=json.loads(path.read_bytes())
    successes={}
    for split,suffix in (("fit","router_fit"),("exposed_select","router_select")):
        ids=[r["episode"]["episode_id"] for r in dataset["splits"][suffix]]
        values=contrast["splits"][split]
        require(ids==values["episode_ids"],"state-value output order")
        successes[split]={}
        for model in ["constant","nearest_fit","ridge"]:
            score=sum(original[k]["success"]["AB".index(a)] for k,a in zip(ids,values[model]["choices"],strict=True))
            require(score==values[model]["success"],"state-value outcome")
            successes[split][model]=score
    print(json.dumps({"schema":"hepta.saved-policy.request-links.v1","inputs":pins,
        "source_sha256":sha(Path(__file__).read_bytes()),"saved_policy_rows":32,"full_feature_vectors":16,
        "identical_native_solver_inputs":5,"envelope_readouts":envelope_counts,
        "gradient_checkpoints":gradients,"state_success_by_id":successes,
        "model_calls":0,"teacher_calls":0,"public_test_evaluations":0,"solver_calls":0,
        "changed_published_outcomes":0,"passed":True},indent=2,sort_keys=True))


if __name__=="__main__":
    audit(Path(sys.argv[1]))
