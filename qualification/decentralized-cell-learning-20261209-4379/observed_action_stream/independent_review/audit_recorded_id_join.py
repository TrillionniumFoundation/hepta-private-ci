"""Review already-saved native artifacts and observations; no model/grader calls."""
from pathlib import Path
from hashlib import sha256
import json
import lzma
import sys
import tarfile


def need(ok, tag):
    if not ok:
        raise ValueError(tag)


def sha(raw):
    return sha256(raw).hexdigest()


def seal(obj):
    return sha(json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode())


def archive(path, pin):
    need(sha(path.read_bytes()) == pin, path.name)
    with tarfile.open(path, "r:xz") as tf:
        rows = {m.name: tf.extractfile(m).read() for m in tf if m.isfile()}
        need(len(rows) == len(tf.getmembers()), "unique regular files")
    return rows


def ids(rows):
    return [r["request_id"] for r in rows]


def main(root, native):
    src = root / "observed_action_stream"
    n_pin = "871b6c7792656909e67bacc7dd658227b33332269713043a5ff7cc5b195b8167"
    s_pin = "6fb4fb8cdd7172a3480e3625e15cdb9b35c358bee8092061a3e8a54a57126edb"
    n = archive(native, n_pin)
    study = archive(root / "action_edit/study_artifacts.tar.xz", s_pin)
    names = ("lp-native-v1", "slsqp-native-v1", "integer-optimal-v1", "robust-r32-v1")
    pins = {"native": n_pin, "study": s_pin}
    def raw(path):
        b = (root / path).read_bytes()
        pins[path] = sha(b)
        return b
    def record(name):
        return raw("observed_action_stream/" + name)
    digest = sha(n["inputs/dataset.json"])
    need(digest == "f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1", "dataset")
    d = json.loads(n["inputs/dataset.json"])
    rows = d["splits"]["router_fit"] + d["splits"]["router_select"]
    originals = {r["episode"]["episode_id"]: r for r in rows}
    order = list(originals)
    fit, test = order[:8], order[8:]
    need(len(originals) == len(rows) == 16 and d["expert_order"] == ["A","B"], "source IDs")
    obs = {k: r["original_encoding_cost"]["observation"] for k,r in originals.items()}
    need(len({seal(v) for v in obs.values()}) == 16, "unique observations")
    for k, o in obs.items():
        ex = originals[k]
        need(seal(o) == ex["observation_digest"] and len(ex["features_q24"]) == 3072, k)
        need(o["actions_used"] == 0 and o["actions_remaining"] == 6 and
             o["known_tool_controller"]["semantic_decision_actions"] == list("ABCD"), "controller")
        for i, item in enumerate(ex["observed_episode_records"]):
            need(item["episode"] == ex["episode"] and item["success"] == ex["success"][i]
                 and item["calls"] == ex["calls"][i], "expert provenance")
    def features(r):
        need(r["features_q24"] == originals[r["request_id"]]["features_q24"], "features")
    idx = json.loads(study["feedback_action_proposal_v1/CASE_INDEX.json"])
    bod = json.loads(study["feedback_action_proposal_v1/OBSERVATIONS_BODY.json"])["observations"]
    need(set(ids(idx)) == set(ids(bod)) == set(order) and len(idx) == len(bod) == 16, "case membership")
    for e in idx:
        row = originals[e["request_id"]]
        need(e["episode"] == row["episode"] and e["old_calls_by_expert"] == row["calls"]
             and e["old_success_by_expert"] == row["success"], "case identity")
    for r in bod:
        features(r)
    robust = {}
    totals = {}
    mapping = {}
    for name in names:
        def binary(file):
            return n[name + "/" + file]
        def item(file):
            return json.loads(binary(file + ".json"))
        req, replay, result = item("request"), item("replay"), item("RESULT")
        selected = req["guards"] + req["targets"]
        c = ids(selected)
        need(len(c)==16 and set(c)==set(order), "request coverage")
        mapping[name] = [order.index(k) for k in c]
        need(c[-1] == "router_select-sql_counts-01" and len(req["targets"]) == 1, "target")
        need(ids(result["comparisons"]) == ids(replay["outputs"]) == c, "circuit result order")
        need(binary("RESULT.json")==study["native/"+name+"/RESULT.json"], "study result copy")
        need(binary("candidate.json")==study["native/"+name+"/candidate.json"], "study candidate copy")
        for sequence in [selected,item("observations")["observations"]]:
            need(ids(sequence) == c, "observation rows")
            for r in sequence:
                features(r)
        need(item("candidate")["guard_outputs"] + item("candidate")["target_outputs"] == replay["outputs"],
             "cold replay identity")

        split = {}
        for side, label in [("parent","parent"),("edited","candidate")]:
            profile = item(side+".profile")
            need(ids(profile["cases"]) == c, "profile order")
            for r in profile["cases"]:
                features(r)
            pre = [json.loads(x) for x in binary(side+".native/prepare.jsonl").splitlines()]
            post = [json.loads(x) for x in binary(side+".native/resume.jsonl").splitlines()]
            need(ids(pre) == c and len(post) == 16, "phase order")
            by_id, positional = {}, {}
            for i, (k, a, b, e) in enumerate(zip(c,pre,post,result["comparisons"],strict=True)):
                q = e[label]
                branch = profile["branches"][q["route_index"]]
                need(a["case"] == b["case"] == i and a["request_id"] == q["request_id"] == k, "case ID")
                need(a["profile_digest"] == sha(binary(side+".profile.json")), "hash")
                need(a["decision_digest"] == b["decision_digest"] and b["recovered_exact_decision"], "resume")
                need(a["selected_edge"] == b["selected_edge"] == q["route_edge"] == branch["edge_id"], "route")
                need(b["child_head_digest"] == branch["head"]["expected_head_digest"] and
                     b["child_cell_id"] == branch["head"]["cell_id"], "child head")
                need(not b["child_abstain"] and b["child_evaluations"] == 1 and not b["task_success_claimed"], "child")
                logits = b["child_logits_q24"]
                need(len(logits)==4 and logits.count(max(logits))==1, "unique action")
                action = "ABCD"[logits.index(max(logits))]
                need(action == q["semantic_action"], "patch")
                if side=="edited":
                    need(replay["outputs"][i]["action_logits_q24"]==a["router_logits_q24"], "replay logits")
                    if name == names[-1]:
                        robust[k] = (a["decision_digest"],b["child_action_digest"],action,q["route_index"])
                route = q["route_index"]
                by_id[k] = originals[k]["success"][route]
                positional[k] = rows[i]["success"][route]
                need(by_id[k] == e["historical_"+label+"_outcome"], "outcome join")
            split[label] = {"fit": sum(by_id[k] for k in fit), "select": sum(by_id[k] for k in test),
                            "wrong_if_positional": [k for k in c if by_id[k]!=positional[k]],
                            "total_if_positional": sum(positional.values())}
            need(sum(by_id.values()) == result["historical_"+label+"_success"], "published total")
        totals[name] = split
    for file in ["prepare.jsonl","resume.jsonl"]:
        need(record(file)==n["robust-r32-v1/edited.native/"+file], "recorded traces")
    need(lzma.decompress(record("edited.profile.json.xz"))==n["robust-r32-v1/edited.profile.json"], "copy")
    center = record("center_checks.json")
    need(center == study["feedback_action_robust_r32_v1/ACTUAL_NATIVE_DOMAIN_VERIFIED.json"], "center copy")
    for check in json.loads(center)["center_checks"]:
        _,_,a,b = robust[check["request_id"]]
        need(check["route_index"]==b and "ABCD"[check["semantic_action_index"]]==a, "center")
    for old in ["semantic_circuit/evaluate.py","semantic_circuit/slots.py"]:
        raw(old)
    executions = {}
    for phase in ["OBSERVATION","ID_JOIN","LAST"]:
        p = record(phase+"_PROTOCOL.json")
        history = json.loads(record(phase+"_EXECUTION.json"))
        expected = json.loads(p)
        need(sha(p)==history["protocol_sha256"] and
             sha(record(expected["source"]))==expected["source_sha256"], "executed source")
        err = record(phase+"_STDERR.txt")
        packed = record(phase+"_RESULT.json.xz")
        result = lzma.decompress(packed)
        need(sha(err)==history["stderr_sha256"] and sha(packed)==history["stored_sha256"]
             and sha(result)==history["stdout_sha256"], "execution evidence")
        if phase == "OBSERVATION":
            need(history["exit"] != 0 and len(result)==0 and b"AssertionError" in err, "retained failure")
        else:
            need(history["exit"] == 0 and not err, "execution")
            executions[phase] = json.loads(result)
    arms = executions["ID_JOIN"]["arms"]
    public = {}
    existing = json.loads(raw("semantic_circuit/RESULT.json"))
    for k, row in zip(fit, existing["fit_records"], strict=True):
        need(seal(obs[k])==row["observation"], "public fit relation")
        for a, grades in row["offline_probes"].items():
            public[k,a] = grades
    for block in existing["results"].values():
        for k, row in zip(test, block["rows"], strict=True):
            need(seal(obs[k])==row["observation"], "public select relation")
            if row["choice"] is not None:
                public[k,row["choice"]] = row["offline_public_cases"]

    reports, firstpass, prior = {}, {}, {}
    def evidence(k, action, grades):
        need(len(grades) == len(obs[k]["public_tests"]) == 2 and all(type(x)==bool for x in grades), "tests")
        need(public.get((k,action),grades) == grades, "same observation and choice changed public grades")
        public[k,action] = grades
    for tag, arm in arms.items():
        charged = dict(admit=0,repaired_labels=0,fit_probes=0,fit_steps=0,select_attempts=0,
                       select_pass=0,select_agree=0,select_steps=0)
        max_used = 0
        prev = None
        for k, row in zip([] if tag=="native" else fit, arm["training_rows"], strict=True):
            dec, child, action, _ = robust[k]
            need((k,seal(obs[k]),dec,child,action,None) == tuple(row[f] for f in
                 ["task","state","decision","child_output","teacher_proposal","known_behavior_probability"]),
                 "training provenance")
            need(prev in (None,row["weights_before"]), "model sequence")
            steps = row["shadow_steps"]
            admit = row["admitted"]
            if tag=="proposal":
                need(not steps and not row["probes"] and admit==action, "proposal")
            else:
                trials = [a for a in steps if a in list("ABCD")]
                need(trials[0]==action and 1<=len(trials)<=1+(tag=="repair") and len(set(trials))==len(trials),
                     "trial policy")
                reconstructed = []
                good = None
                for a, grades in zip(trials,row["probes"],strict=True):
                    need(good is None, "continued after success")
                    evidence(k,a,grades)
                    reconstructed += [a,"E"]
                    if all(grades):
                        good = a
                        reconstructed.append("F")
                need(reconstructed == steps and good==admit, "fit action bill")
                firstpass[k] = all(row["probes"][0])
            need(len(steps)<=6 and (admit is not None or row["weights_before"]==row["weights_after"]), "admission")
            charged["admit"] += int(admit is not None)
            charged["repaired_labels"] += int(admit not in (None,action))
            charged["fit_probes"] += len(row["probes"])
            charged["fit_steps"] += len(steps)
            max_used = max(max_used,len(steps))
            prev = row["weights_after"]
        for k, row in zip(test,arm["select"],strict=True):
            a = row["choice"]
            action = robust[k][2]
            need(k == row["task"] and (tag!="native" or a==action), "select identity")
            if a is not None:
                evidence(k,a,row["public"])
                prior[k,a] = row["public"]
            ok = a is not None and all(row["public"])
            bill = [] if a is None else [a,"E"] + (["F"] if ok else [])
            need(row["shadow_steps"] == bill and ok==row["pass"] and (a==action)==row["match_native"], "select bill")
            charged["select_steps"] += len(bill)
            charged["select_agree"] += int(a==action)
            charged["select_pass"] += int(ok)
            charged["select_attempts"] += int(a is not None)
            max_used = max(max_used,len(bill))
            if tag=="native":
                firstpass[k] = ok
        need(all(v==arm[f] for f,v in charged.items()), "reported counts")
        reports[tag] = {**charged,"peak_per_episode_steps":max_used}
    need(seal({k:[item["choice"] for item in arm["select"]] for k,arm in arms.items()})
         == executions["ID_JOIN"]["choices_sha256"], "student selection seal")
    for k, v in firstpass.items():
        history = originals[k]["observed_episode_records"][robust[k][3]]
        need(v==(history["calls"]==3 and history["public_failures"]==0), "first-step consistency")

    last = executions["LAST"]
    add = []
    for k, row, earlier in zip(fit,last["extended"],arms["repair"]["training_rows"],strict=True):
        steps = row["steps"]
        previous = earlier["shadow_steps"]
        need(k==row["task"] and steps[:len(previous)]==previous and len(steps)<=6, "last action identity")
        need(row["submit_available_and_chosen"] == (steps[-1]=="F"), "submit count")
        if len(steps)>len(previous):
            need(len(steps)==6 and steps[-1]=="E" and steps[-2] in list("ABCD") and
                 steps[-2] not in previous, "no F after third trial")
            evidence(k,steps[-2],row["probes"][-1])
            add.append([k,steps[-2],all(row["probes"][-1])])
    need(len(add)==last["extra_fit_probes"] and last["extended_fit_steps"] ==
         sum(len(t["steps"]) for t in last["extended"])==last["prior_fit_steps"]+len(add)*2, "extra billing")
    for k,a,g in last["additional_select_probes"]:
        need((k,a) not in prior and k in test, "cache duplicate")
        evidence(k,a,g)
        prior[k,a] = g
    need(seal(last["decisions"])==last["decision_sha256"], "last choices sealed")
    for tag, choices in last["decisions"].items():
        scores = [all(prior[k,a]) for k,a in zip(test,choices,strict=True) if a is not None]
        need([len(scores),sum(scores),2*len(scores)+sum(scores)]==last["attempts_passed_steps"][tag], "cached score")
    results = {"schema":"hepta.ordered-request-review.v1","source":sha(Path(__file__).read_bytes()),
               "sources":pins,"dataset_sha256":digest,"dataset_order":order,
               "native_position_to_dataset_position":mapping,"case_index_order":ids(idx),
               "observation_body_order":ids(bod),"actual_native_results":totals,
               "prior_positional_call_failed_before_training":True,
               "native_resumed_decisions_checked":128,
               "verified_features_per_identity":3072,"identity_count":16,
               "recorded_first_pass":firstpass,"arms":reports,
               "last_probe":{"extra_fit":add,"prior_fit_steps":last["prior_fit_steps"],
                    "total_fit_steps":last["extended_fit_steps"],"new_select_probes":last["additional_select_probes"],
                    "select_metrics":last["attempts_passed_steps"]},
               "new_native_calls":0,"new_teacher_calls":0,"new_encoder_calls":0,"new_grades":0,
               "scope":"recorded observations, scores, counts and joins only; no behavioral propensity, training or real submission",
               "passed":True}
    print(json.dumps(results,ensure_ascii=False,sort_keys=True,indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
