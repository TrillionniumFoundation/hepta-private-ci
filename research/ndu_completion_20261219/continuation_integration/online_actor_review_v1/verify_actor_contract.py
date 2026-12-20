"""Independent local contract review; never import the cloud actor or a model."""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import time
import types

HERE = Path(__file__).resolve().parent
CONTROL = HERE.parents[1]/"generative_controller"
ONLINE = CONTROL/"online_v1"
BASELINE = CONTROL/"new_cohort/generation_v1"
EXPECTED_ACTOR = "c26f37b00a423a82d83bca821d01e151f02e547e923b9473cff9f82cf8137a19"
EXPECTED_BUNDLE = "02ab09e45fd80a384a30e456102179c78d181aa90378668fa5e3618a224d4902"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def function(tree, name):
    return next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == name)


def main():
    source = (ONLINE/"run_cloud.py").read_text()
    baseline = (BASELINE/"run_cloud.py").read_text()
    assert sha(source.encode()) == EXPECTED_ACTOR
    assert sha(baseline.encode()) == "43d18b965d7cb180de8d669e22bbb6e9c1c47bdc558b8fa2a0c16ca48a939503"
    tree, old_tree = ast.parse(source), ast.parse(baseline)
    plan = json.loads((ONLINE/"PLAN_TEMPLATE.json").read_text())
    old_plan = json.loads((BASELINE/"PLAN.json").read_text())
    comparisons = {}
    for key in ("model", "libraries", "transport"):
        assert plan[key] == old_plan[key]
        comparisons[key] = True
    generation_keys = ("do_sample", "enable_thinking", "initial_seed_base", "refinement_seed_base",
                       "max_new_tokens", "temperature", "top_k", "top_p")
    assert all(plan["generation"][key] == old_plan["generation"][key] for key in generation_keys)
    start = baseline.index("    pins =")
    loader = baseline[start:baseline.index("    for packet in INPUTS", start)]
    start = source.index("    pins =")
    assert loader == source[start:source.index("    def generate_action", start)]
    for name in ("clean", "observable_and_project", "download_verified_bytes", "write"):
        assert ast.dump(function(tree, name)) == ast.dump(function(old_tree, name))
    contract, inference = {}, {}
    exec(compile((ONLINE/"online_contract.py").read_text(), "reviewed_contract", "exec"), contract)
    exec(compile((CONTROL/"critic_inference.py").read_text(), "reviewed_inference", "exec"), inference)
    inputs = json.loads((BASELINE/"INPUTS.json").read_text())
    initial_prompt = next(n for n in ast.walk(old_tree) if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "prompt" for t in n.targets))
    refinement_prompt = next(n for n in ast.walk(old_tree) if isinstance(n, ast.AugAssign)
                             and isinstance(n.target, ast.Name) and n.target.id == "prompt")
    for packet in inputs["packets"]:
        for previous in (None, "synthetic previous response", '"quote" and unicode é'):
            env = {"damaged": packet["damaged_text"], "previous": previous}
            nodes = [initial_prompt] + ([refinement_prompt] if previous is not None else [])
            exec(compile(ast.Module(body=nodes, type_ignores=[]), "old_prompt_only", "exec"), env)
            assert contract["prompt"](packet["damaged_text"], previous) == env["prompt"]
    bundled = ONLINE/"frozen_bundle_v2"
    bundle_raw = (bundled/"cloud_task.py").read_bytes()
    assert sha(bundle_raw) == EXPECTED_BUNDLE
    embedded = {}
    modules = []
    for node in ast.parse(bundle_raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if isinstance(node.value, ast.Constant):
                embedded[name] = node.value.value
                if name == "_code":
                    modules.append(node.value.value)
            elif isinstance(node.value, ast.Call) and ast.unparse(node.value.func) == "json.loads":
                embedded[name] = json.loads(ast.literal_eval(node.value.args[0]))
    assert embedded["SOURCE"] == source and embedded["SOURCE_SHA256"] == EXPECTED_ACTOR
    assert modules == [(CONTROL/"critic_inference.py").read_text(), (ONLINE/"online_contract.py").read_text()]
    assert embedded["INFERENCE_SHA256"] == sha(modules[0].encode())
    for name, raw_name in (("INPUTS", "INPUTS_RAW"), ("GATE", "GATE_RAW"), ("CRITIC_FIXED", "CRITIC_FIXED_RAW")):
        assert json.loads(embedded[raw_name]) == embedded[name]
    assert embedded["INPUTS"]["packets"] == [p for p in inputs["packets"] if p["experimental_split"] == "sealed_test"]
    identities = {name: {"bytes": len((bundled/name).read_bytes()), "sha256": sha((bundled/name).read_bytes())}
                  for name in ("INPUTS.json", "ONLINE_GATE.json", "CRITICS_FIXED_BEFORE_TEST_SCORING.json")}
    packets = contract["admit"](embedded["PLAN"], embedded["INPUTS"], embedded["GATE"],
                                embedded["CRITIC_FIXED"], identities, embedded["INFERENCE_SHA256"], inference["ARITHMETIC"])
    for packet in packets:
        index = packet["packet_index"]
        assert contract["order"](index) == contract["POLICIES"][index%3:] + contract["POLICIES"][:index%3]
    assert not any(token in (ONLINE/"bundle.py").read_text()+source
                   for token in ("scoring_only", "TARGETS.json", "NUMERIC_QUALITIES.json"))
    code = compile(ast.Module(body=[function(tree, "generate_action")], type_ignores=[]), "actual_generate_action_only", "exec")
    failure_checks = []
    for fail_write in (False, True):
        attempts, records, saved, simulated = [], [], [], []
        class Tokens(dict):
            def to(self, device):
                return self
        class Tokenizer:
            def apply_chat_template(self, messages, **kwargs):
                return messages[0]["content"]
            def __call__(self, text, **kwargs):
                return Tokens(input_ids=types.SimpleNamespace(shape=(1, 17)))
            def decode(self, ids, **kwargs):
                return "take pot"
        class Generated:
            def __getitem__(self, key):
                return self
            def tolist(self):
                return [1, 2]
        class Model:
            def generate(self, **kwargs):
                simulated.append(True)
                return Generated()
        class Event:
            def __init__(self, **kwargs):
                pass
            def record(self):
                pass
            def elapsed_time(self, other):
                return 0.01
        def write(name, value):
            assert name == "OUTPUTS.json" and records == [] and attempts[0]["output_retained"] is False
            if fail_write:
                raise OSError("injected OUTPUTS write failure")
            saved.append(json.loads(json.dumps(value)))
        noop = lambda *args, **kwargs: None
        torch = types.SimpleNamespace(manual_seed=noop, inference_mode=contextlib.nullcontext,
                  cuda=types.SimpleNamespace(manual_seed_all=noop, synchronize=noop, Event=Event))
        env = {"generation": plan["generation"], "prompt": contract["prompt"], "torch": torch,
               "time": time, "tokenizer": Tokenizer(), "model": Model(), "settings": {},
               "attempts": attempts, "records": records, "checkpoint": noop, "sha": sha,
               "eos_ids": {2}, "write": write, "json": json}
        for name in ("clean", "observable_and_project"):
            exec(compile(ast.Module(body=[function(tree, name)], type_ignores=[]), name, "exec"), env)
        exec(code, env)
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                env["generate_action"](packets[0], contract["PRIMARY"], "initial")
        except OSError:
            assert fail_write
        else:
            assert not fail_write
        assert len(simulated) == len(attempts) == 1 and attempts[0]["synchronized_completed"] is True
        assert len(saved) == len(records) == sum(a["output_retained"] for a in attempts) == int(not fail_write)
        failure_checks.append({"output_write_fails": fail_write, "simulated_dispatches": 1,
                               "synchronized_completed": 1, "retained_calls": len(records)})
    local = json.loads((ONLINE/"LOCAL_VERIFICATION.json").read_text())
    assert local["passed"] and local["check_count"] == 10
    assert all(sha((ONLINE/name).read_bytes()) == identity for name, identity in local["source_sha256"].items())
    result = {"schema": "hepta.ndu.independent-online-actor-review.v1", "passed": True,
              "actor_sha256": EXPECTED_ACTOR, "bundle_sha256": EXPECTED_BUNDLE,
              "configuration_sections_equal": comparisons, "generation_keys_equal": list(generation_keys),
              "byte_identical_loader": {"bytes": len(loader.encode()), "sha256": sha(loader.encode())},
              "prompt_comparisons": 288, "sealed_actor_input_packets": len(packets),
              "bundle_modules_equal_reviewed_sources": True, "gate_admission_passed": True,
              "root_local_verification_bound": True, "failure_injection": failure_checks,
              "actual_model_calls": 0, "remote_jobs_submitted": 0, "reference_labels_read": False,
              "scope": "Source and synthetic failure-path verification; no online outcome or crash-durability claim."}
    (HERE/"REVIEW_RESULT.json").write_text(json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
