"""Execute the actual scheduling loop with synthetic calls, without model or labels."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from critic_inference import features, decide, FEATURES, ARITHMETIC
from online_contract import admit, order, choose, prompt, POLICIES, PRIMARY


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True)+"\n").encode()


def main():
    checks = []
    inputs = json.loads((HERE.parent/"new_cohort/generation_v1/INPUTS.json").read_text())
    inputs["packets"] = [p for p in inputs["packets"] if p["experimental_split"] == "sealed_test"]
    gate = {"schema":"hepta.ndu.online-conditional-moment-gate.v1", "family":PRIMARY, "method":"ndu",
            "variant":"known_projected", "eta":"1/256", "token_budget":128, "refinement_reservation":64,
            "log_moment_clips":{"stop":["-1","0"],"refine":["-1","64*eta"]},
            "tie_rule":"strict comparison; equality stops", "arithmetic_contract":ARITHMETIC,
            "arithmetic_source_sha256":sha((HERE.parent/"critic_inference.py").read_bytes()),
            "sealed_targets_read":False, "features":list(FEATURES), "critic_sha256":"a"*64,
            "critic_plan_sha256":"b"*64,
            "heads":{"stop":{"weights":[-0.4,0,0,0,0,0,0]},"refine":{"weights":[-0.45,0,0,0,0,0,0.1]}}}
    fixed = {"sealed_targets_read":False, "online_gate_sha256":sha(encoded(gate)), "critic_sha256":"a"*64,
             "critic_plan_sha256":"b"*64,"candidate_count":36,"selected_family_count":12}
    identities = {name:{"bytes":len(encoded(value)),"sha256":sha(encoded(value))} for name,value in
                  (("INPUTS.json",inputs),("ONLINE_GATE.json",gate),("CRITICS_FIXED_BEFORE_TEST_SCORING.json",fixed))}
    plan = {"policies":list(POLICIES), "frozen_artifacts":identities}
    assert len(admit(plan, inputs, gate, fixed, identities, gate["arithmetic_source_sha256"], ARITHMETIC)) == 32
    checks.append("valid target-free input and gate admission")
    for title, mutate in (
        ("changed rate", lambda x:x.update(eta="0")),
        ("nonfinite head", lambda x:x["heads"]["stop"].update(weights=[float("nan")]*7)),
        ("changed arithmetic", lambda x:x.update(arithmetic_source_sha256="c"*64)),
        ("test already scored", lambda x:x.update(sealed_targets_read=True)),
        ("changed budget", lambda x:x.update(token_budget=64))):
        changed = copy.deepcopy(gate); mutate(changed)
        try:
            admit(plan, inputs, changed, fixed, identities, gate["arithmetic_source_sha256"], ARITHMETIC)
        except ValueError:
            checks.append("reject " + title)
        else:
            raise AssertionError("accepted " + title)
    leaked = copy.deepcopy(inputs); leaked["packets"][0]["target_text"] = "synthetic"
    try:
        admit(plan, leaked, gate, fixed, identities, gate["arithmetic_source_sha256"], ARITHMETIC)
    except ValueError:
        checks.append("reject target-bearing packet keys")
    else:
        raise AssertionError("accepted target key")
    for index in range(64,96):
        assert set(order(index)) == set(POLICIES)
        assert order(index) == POLICIES[index%3:]+POLICIES[:index%3]
    checks.append("all 96 rotation slots match the predeclared order")
    old = ast.parse((HERE.parent/"new_cohort/generation_v1/run_cloud.py").read_text())
    assignment = next(n for n in ast.walk(old) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id == "prompt" for t in n.targets))
    append = next(n for n in ast.walk(old) if isinstance(n,ast.AugAssign) and isinstance(n.target,ast.Name) and n.target.id == "prompt")
    for previous in (None, "synthetic prior response", '"quote" and unicode é'):
        env = {"damaged":"t_k_ p_t", "previous":previous}
        exec(compile(ast.Module(body=[assignment]+([append] if previous is not None else []),type_ignores=[]),"frozen_prompt", "exec"),env)
        assert prompt(env["damaged"],previous) == env["prompt"]
    checks.append("online prompts byte-identical to frozen cohort actor")
    actor_try = next(n for n in ast.parse((HERE/"run_cloud.py").read_text()).body if isinstance(n,ast.Try))
    loop = next(n for n in actor_try.body if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id == "packet")
    loop_code = compile(ast.Module(body=[loop], type_ignores=[]),"actual_online_loop","exec")
    scenarios = []
    for scenario in ("mixed", "ties_stop"):
        active_gate = copy.deepcopy(gate)
        if scenario == "ties_stop":
            active_gate["heads"]["refine"]["weights"] = [-0.4,0,0,0,0,0,0]
        events, records, decisions, runs = [], [], [], []
        def write(name, value):
            if name == "DECISIONS.json":
                row = value["decisions"][-1]
                events.append(("decision",row["packet_index"],row["policy"],row["action"]))
        def generate_action(packet, policy, action, previous=None):
            index = packet["packet_index"]
            if action == "refine":
                assert ("decision",index,policy,"refine") in events
                assert previous == packet["damaged_text"].replace("_","a")
            else:
                assert previous is None
            events.append(("call",index,policy,action))
            text = packet["damaged_text"].replace("_","a")
            row = {"packet_index":index,"policy":policy,"action":action,"raw_text":text,"cleaned":text,
                   "known_projected":text,"raw_text_sha256":sha(text.encode()),"output_token_count":8+index%60,
                   "input_token_count":17,"generation_call_wall_seconds":0.125,"cuda_event_span_milliseconds":100}
            records.append(row)
            return row
        exec(loop_code,{"INPUTS":inputs,"GATE":active_gate,"time":time,"order":order,"choose":choose,
                        "features":features,"decide":decide,"generate_action":generate_action,"write":write,
                        "decisions":decisions,"policy_runs":runs,"sha":sha})
        assert len(decisions) == len(runs) == 96 and 128 <= len(records) <= 160
        assert len({(r["packet_index"],r["policy"],r["action"]) for r in records}) == len(records)
        assert sum(r["actual_model_calls"] for r in runs) == len(records)
        assert all(r["output_tokens"] <= 128 for r in runs)
        primary_refines = sum(d["action"] == "refine" for d in decisions if d["policy"] == PRIMARY)
        assert primary_refines == (20 if scenario == "mixed" else 0)
        scenarios.append({"scenario":scenario,"model_calls_simulated":len(records),"primary_refines":primary_refines})
    checks.append("actual loop: mixed/tied gates, fresh initials, decision-before-refine and complete costs")
    result = {"schema":"hepta.ndu.online-local-verification.v1","passed":True,"check_count":len(checks),"checks":checks,
              "scenarios":scenarios,"actual_model_calls":0,"real_targets_read":False,
              "source_sha256":{name:sha((HERE/name).read_bytes()) for name in ("online_contract.py","run_cloud.py","bundle.py","verify_online.py")}}
    (HERE/"LOCAL_VERIFICATION.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
