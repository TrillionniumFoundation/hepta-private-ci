"""Replay frozen COOL-MC WSP networks with original forwards and Storm 1.12.

This driver performs no LLM requests, policy fitting, or neural gradients.
The upstream text is an external, hash-checked input; it is not vendored here.
"""
import ast
import collections
import contextlib
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback
import types
import urllib.request
import zipfile

os.environ.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
                  MKL_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="")
if hasattr(os, "sched_getaffinity"):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})

UPSTREAM_COMMIT = "4788369830edb55a2bed65ca9126dab53d3b4139"
WHEELS = {
    (3, 13): ("stormpy-1.12.0-cp313-cp313-manylinux_2_34_x86_64.whl",
              "9b5a0f924a3efb6a9febbad21309fd0135118d02b223c5b851ea6a9407a2b9aa"),
    (3, 12): ("stormpy-1.12.0-cp312-cp312-manylinux_2_34_x86_64.whl",
              "33895e6c9657af7626138c19b03584623bc6d09c9a15871ff066a60261cc36e8"),
}
START_CPU, START_WALL = time.process_time(), time.monotonic()
COUNTS = collections.Counter()
RECORD = {"schema": "hepta-coolmc-author-network-replay-v1", "completed": False,
          "upstream_commit": UPSTREAM_COMMIT, "fresh_LLM_calls": 0,
          "gradient_steps": 0, "Hepta_checkpoint_reads": 0,
          "scope": "retained author weights; original forward AST; independent Storm verification driver"}
WORK = Path.cwd()


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dump(name, value):
    temporary = WORK / (name+".writing")
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    os.replace(temporary, WORK/name)


def install_storm():
    before = time.monotonic()
    filename, digest = WHEELS[sys.version_info[:2]]
    pins = [
        ("stormpy", "1.12.0", filename, digest),
        ("Deprecated", "1.2.18", "Deprecated-1.2.18-py2.py3-none-any.whl",
         "bd5011788200372a32418f888e326a09ff80d0214bd961147cfed01b5c018eec"),
        ("wrapt", "1.17.3", "wrapt-1.17.3-py3-none-any.whl",
         "7171ae35d2c33d326ac19dd8facb1e82e5fd04ef8c6c0e394d7af55a55051c22"),
    ]
    downloads, target = WORK / "dependency_download", WORK / "dependency_site"
    downloads.mkdir(exist_ok=False)
    target.mkdir(exist_ok=False)
    wheels, installed = [], []
    for package, version, filename, digest in pins:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/{version}/json", timeout=30) as r:
            meta = json.load(r)
        match = [x for x in meta["urls"] if x["filename"] == filename]
        assert len(match) == 1 and match[0]["digests"]["sha256"] == digest
        item = match[0]
        assert item["url"].startswith("https://files.pythonhosted.org/")
        assert 0 < item["size"] < 60 * (1 << 20)
        wheel = downloads / filename
        with urllib.request.urlopen(item["url"], timeout=45) as r, wheel.open("xb") as out:
            total = 0
            while data := r.read(1 << 20):
                total += len(data)
                assert total <= item["size"]
                out.write(data)
        assert wheel.stat().st_size == item["size"] and sha(wheel.read_bytes()) == digest
        wheels.append(str(wheel))
        installed.append({"package": package, "version": version, "wheel": filename,
                          "wheel_sha256": digest, "wheel_bytes": total})
    with (WORK / "dependency_install.log").open("w") as log:
        p = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--no-index",
                            "--disable-pip-version-check", "--target", str(target), *wheels],
                           stdout=log, stderr=subprocess.STDOUT, timeout=150, check=False)
    assert p.returncode == 0
    sys.path.insert(0, str(target))
    # Use pip's existing requirement parser; do not resolve or upgrade anything.
    from pip._vendor.packaging.requirements import Requirement
    expected = {name.lower(): version for name, version, _, _ in pins}
    closure = []
    for package, version, _, _ in pins:
        distribution = importlib.metadata.distribution(package)
        assert distribution.version == version
        assert Path(distribution.locate_file("")).resolve() == target.resolve()
        for text in distribution.requires or []:
            requirement = Requirement(text)
            if requirement.marker is not None and not requirement.marker.evaluate({"extra": ""}):
                continue
            assert requirement.name.lower() in expected, (package, text)
            assert requirement.specifier.contains(expected[requirement.name.lower()], prereleases=True)
            closure.append({"package": package, "requires": text, "satisfied": True})
    RECORD["dependency"] = {"preinstalled": False, "packages": installed,
        "base_requirement_closure": closure, "wall_seconds": time.monotonic() - before,
        "installation_scope": "this task working directory only",
        "dependency_resolver_used": False, "wrapt_implementation": "official pure Python wheel"}


def source_method(path, class_name, method, namespace):
    tree = ast.parse(path.read_text())
    cls = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == class_name)
    fn = next(x for x in cls.body if isinstance(x, ast.FunctionDef) and x.name == method)
    fn.decorator_list = []
    code = ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[]))
    scope = dict(namespace)
    exec(compile(code, str(path), "exec"), scope)
    RECORD.setdefault("original_AST_components", []).append({"file": str(path.relative_to(ROOT)),
        "sha256": sha(path.read_bytes()), "class": class_name, "method": method,
        "body_changed": False, "decorators_removed_for_standalone_call": True})
    return scope[method]


class Quiet:
    def __enter__(self):
        sys.stdout.flush()
        sys.stderr.flush()
        self.saved = os.dup(1), os.dup(2)
        self.log = os.open(str(WORK / "storm_engine.log"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        os.dup2(self.log, 1)
        os.dup2(self.log, 2)
        return self

    def __exit__(self, *args):
        sys.stdout.flush()
        sys.stderr.flush()
        for new, old in zip((1, 2), self.saved):
            os.dup2(old, new)
            os.close(old)
        os.close(self.log)
        return False


def original_network(path):
    obj = json.loads(path.read_text())
    arrays = [(np.asarray(x["W"], dtype=np.float32), np.asarray(x["b"], dtype=np.float32))
              for x in obj["layers"]]
    word_hash = hashlib.sha256()
    layers = []
    for w, b in arrays:
        assert w.ndim == 2 and b.shape == (w.shape[0],)
        assert np.isfinite(w).all() and np.isfinite(b).all()
        word_hash.update(w.tobytes())
        word_hash.update(b.tobytes())
        # No random initialization or optimizer is needed for retained weights.
        layer = torch.nn.Linear(w.shape[1], w.shape[0], device="meta")
        layer.weight = torch.nn.Parameter(torch.from_numpy(w.copy()), requires_grad=False)
        layer.bias = torch.nn.Parameter(torch.from_numpy(b.copy()), requires_grad=False)
        layers.append(layer)
    obj_network = types.SimpleNamespace(layers=torch.nn.Sequential(*layers))
    obj_network.forward = types.MethodType(ORIGINAL_FORWARD, obj_network)
    agent = types.SimpleNamespace(network=obj_network, _group_labels=ORIGINAL_GROUP)
    agent._accuracy = types.MethodType(ORIGINAL_ACCURACY, agent)
    return agent, arrays, word_hash.hexdigest()


ENVIRONMENTS = {}
ACTION_CACHE = {}


def environment(name, constants, prop):
    key = ("transporter" if name.startswith("transporter") else name), constants, prop
    if key in ENVIRONMENTS:
        return ENVIRONMENTS[key]
    before = time.process_time()
    path = ROOT / "prism_files" / (("transporter" if name.startswith("transporter") else name) + ".prism")
    with Quiet():
        program = stormpy.parse_prism_program(str(path))
        program = stormpy.preprocess_symbolic_input(program, [], constants)[0].as_prism_program()
        assert all(c.is_labeled for m in program.modules for c in m.commands)
        actions = sorted({c.action_name for m in program.modules for c in m.commands})
        simulator = stormpy.simulator.create_simulator(program)
        features = list(json.loads(str(simulator.restart()[0])))
        props = stormpy.parse_properties_for_prism_program(prop, program)
        options = stormpy.BuilderOptions([p.raw_formula for p in props])
        options.set_build_state_valuations()
        options.set_build_choice_labels(True)
        model = stormpy.build_sparse_model_with_options(program, options)
        optimum = stormpy.model_checking(model, props[0])
    COUNTS["full_MDP_builds"] += 1
    COUNTS["full_MDP_model_checks"] += 1
    vals = [json.loads(str(model.state_valuations.get_json(i))) for i in range(model.nr_states)]
    states = np.asarray([[int(v[f]) for f in features] for v in vals], dtype=np.float32)
    matrix = model.transition_matrix
    rows, choices = {}, []
    label_x, label_y = [], []
    for s in model.states:
        mapping = {}
        for a in range(model.get_nr_available_actions(s.id)):
            r = model.get_choice_index(s, a)
            row = [(e.column, float(e.value())) for e in matrix.get_row(r)]
            assert all(p >= 0 for _, p in row) and abs(sum(p for _, p in row) - 1) < 1e-12
            rows[r] = row
            labels = list(model.choice_labeling.get_labels_of_choice(r))
            assert len(labels) <= 1
            name_a = labels[0] if labels else None
            if name_a is not None:
                assert name_a in actions and name_a not in mapping
                mapping[name_a] = r
                q = sum(p * float(optimum.at(j)) for j, p in row)
                if math.isfinite(q) and abs(q - float(optimum.at(s.id))) < 1e-6:
                    label_x.append(states[s.id])
                    label_y.append(actions.index(name_a))
        choices.append(mapping)
    actual_name = name
    target = np.zeros(model.nr_states, dtype=bool)
    bad = np.zeros_like(target)
    for i, v in enumerate(vals):
        if name == "frozen_lake":
            target[i] = v["pos"] == 15
        elif name == "stock_market":
            target[i] = v["capital"] == 50
        else:
            max_jobs = int(dict(x.split("=") for x in constants.split(","))["MAX_JOBS"])
            target[i] = v["jobs_done"] == max_jobs
            if "fuel<4" in prop:
                bad[i] = bool(v["passenger"]) and v["fuel"] < 4 and not target[i]
            elif "fuel<5" in prop:
                bad[i] = bool(v["passenger"]) and v["fuel"] < 5 and not target[i]
    value = dict(program=program, prop=props[0], model=model, rows=rows, choices=choices,
        features=features, states=states, valuations=vals, actions=actions,
        target=target, bad=bad, optimum=float(optimum.at(model.initial_states[0])),
        label_X=np.asarray(label_x, dtype=np.float32), label_y=np.asarray(label_y, dtype=np.int64),
        metadata=dict(name=actual_name, constants=constants, property=prop, features=features,
            actions=actions, full_states=int(model.nr_states), full_choices=int(model.nr_choices),
            optimum=float(optimum.at(model.initial_states[0])),
            unique_labeled_states=len({tuple(x) for x in label_x}),
            all_optimal_state_action_pairs=len(label_y), CPU_seconds=time.process_time()-before))
    value["state_word_sha256"] = sha(states.tobytes())
    ENVIRONMENTS[key] = value
    return value


def predict(agent, arrays, weight_sha, env):
    key = weight_sha, env["state_word_sha256"]
    if key in ACTION_CACHE:
        COUNTS["exact_tensor_and_state_cache_reuses"] += 1
        return ACTION_CACHE[key]
    out = np.empty(len(env["states"]), dtype=np.int64)
    mismatch = 0
    max_logit_error = 0.0
    with torch.no_grad():
        for i, state in enumerate(env["states"]):
            t = agent.network.forward(state).detach().cpu().numpy()
            out[i] = int(np.argmax(t))
            COUNTS["original_Torch_single_state_forwards"] += 1
            # Fixed prefix, not chosen after observing discrepancies.
            if i < 128:
                n = ORIGINAL_NUMPY(arrays, state)
                COUNTS["original_NumPy_single_state_forwards"] += 1
                mismatch += int(np.argmax(n) != out[i])
                max_logit_error = max(max_logit_error, float(np.max(np.abs(t.astype(float)-n.astype(float)))))
    record = out, {"tested_prefix":min(128,len(out)), "NumPy_Torch_argmax_mismatches":mismatch,
        "max_absolute_logit_difference":max_logit_error, "all_model_checks_use_original_Torch":True}
    ACTION_CACHE[key] = record
    return record


def graph_check(env, selected_rows):
    n, initial = len(selected_rows), int(env["model"].initial_states[0])
    adjacency, reverse = [], [[] for _ in range(n)]
    for i, row_id in enumerate(selected_rows):
        outgoing = [] if env["target"][i] or env["bad"][i] else [j for j,p in env["rows"][row_id] if p>0]
        adjacency.append(outgoing)
        for j in outgoing:
            reverse[j].append(i)
    can = set(np.flatnonzero(env["target"]).tolist())
    todo = list(can)
    while todo:
        for j in reverse[todo.pop()]:
            if j not in can:
                can.add(j)
                todo.append(j)
    parent = {initial:None}
    todo = collections.deque([initial])
    while todo:
        i = todo.popleft()
        for j in adjacency[i]:
            if j not in parent:
                parent[j] = i
                todo.append(j)
    doomed = sorted(set(parent)-can)
    classification = "one" if not doomed else ("zero" if initial not in can else "between_zero_and_one")
    record = {"finite_positive_edge_classification":classification,
        "reachable_until_boundary_states":len(parent), "reachable_states_without_goal_path":len(doomed)}
    if doomed:
        end = doomed[0]
        prefix = []
        while end is not None:
            prefix.append(end)
            end = parent[end]
        prefix.reverse()
        cursor = prefix[-1]
        seen, suffix = {}, []
        while cursor not in seen and len(suffix) <= n:
            seen[cursor] = len(suffix)
            suffix.append(cursor)
            if not adjacency[cursor]:
                break
            cursor = min(adjacency[cursor])
        record["failure_witness"] = {
            "prefix": [env["valuations"][i] for i in prefix[:100]],
            "suffix": [env["valuations"][i] for i in suffix[:100]],
            "prefix_state_count":len(prefix), "suffix_state_count":len(suffix),
            "cycle_start":seen.get(cursor) if adjacency[suffix[-1]] else None,
            "witness_rows_truncated":len(prefix)>100 or len(suffix)>100}
    return record


def check(agent, arrays, weight_sha, env, label):
    started = time.process_time()
    raw, numerical = predict(agent, arrays, weight_sha, env)
    model = env["model"]
    selected, fallback, dummy = [], 0, 0
    for i, mapping in enumerate(env["choices"]):
        name = env["actions"][int(raw[i])]
        if not mapping:
            row = model.transition_matrix.get_row_group_start(i)
            dummy += 1
        else:
            if name not in mapping:
                name = min(mapping)
                fallback += 1
            row = mapping[name]
        selected.append(row)
    builder = stormpy.SparseMatrixBuilder(rows=int(model.nr_states), columns=int(model.nr_states),
        entries=sum(len(env["rows"][r]) for r in selected), force_dimensions=True)
    for i, row in enumerate(selected):
        for j, p in env["rows"][row]:
            builder.add_next_value(i,j,p)
    components = stormpy.SparseModelComponents(transition_matrix=builder.build())
    components.state_labeling = model.labeling
    dtmc = stormpy.storage.SparseDtmc(components)
    with Quiet():
        result = stormpy.model_checking(dtmc, env["prop"])
    q = float(result.at(model.initial_states[0]))
    assert math.isfinite(q) and -1e-10 <= q <= 1+1e-10
    graph = graph_check(env, selected)
    if graph["finite_positive_edge_classification"] == "one":
        assert abs(q-1) < 1e-6
    elif graph["finite_positive_edge_classification"] == "zero":
        assert abs(q) < 1e-6
    COUNTS["induced_DTMCS_built"] += 1
    COUNTS["induced_DTMCS_model_checked"] += 1
    np.savez_compressed(WORK/"action_records"/(label+".npz"), raw=raw,
        selected_rows=np.asarray(selected,dtype=np.int64))
    return {"label":label,"q":q,"parameter_words_sha256":weight_sha,
        "parameter_count":sum(w.size+b.size for w,b in arrays),
        "state_words_sha256":env["state_word_sha256"],"induced_rows":len(selected),
        "disabled_action_fallback_rows":fallback,"dummy_absorbing_rows":dummy,
        "raw_action_sha256":sha(raw.tobytes()),"numerical_comparison":numerical,
        "graph":graph,"CPU_seconds":time.process_time()-started}


def author_table():
    records = {}
    for line in (ROOT/"wsp_results.txt").read_text().splitlines():
        parts = [x.strip() for x in line.split("|")]
        if len(parts)>11 and parts[1].startswith(("rq1_", "rq3_")):
            records[parts[1]] = {"accuracy":[None if parts[i]=="-" else float(parts[i]) for i in [3,5,7]],
                "q":[float(parts[i]) for i in [4,6,8]]}
    assert len(records)==24
    return records


def main():
    global ROOT, np, torch, stormpy, ORIGINAL_FORWARD, ORIGINAL_NUMPY, ORIGINAL_GROUP, ORIGINAL_ACCURACY
    ROOT = Path(sys.argv[1]).resolve()
    manifest = json.loads((ROOT/"SOURCE_MANIFEST.json").read_text())
    for f in manifest["files"]:
        p = ROOT/f["path"]
        raw = p.read_bytes()
        assert len(raw)==f["bytes"] and sha(raw)==f["sha256"]
    RECORD["input_manifest_sha256"] = sha((ROOT/"SOURCE_MANIFEST.json").read_bytes())
    RECORD["input_text_files"] = len(manifest["files"])
    RECORD["input_checked_before"] = True
    dump("INTENT.json", RECORD)
    install_storm()
    import numpy as np
    import torch
    import stormpy
    import stormpy.simulator
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    assert importlib.metadata.version("stormpy") == "1.12.0"
    RECORD["environment"] = {"python":sys.version,"numpy":np.__version__,"torch":torch.__version__,
        "stormpy":importlib.metadata.version("stormpy"),"CPU_affinity":sorted(os.sched_getaffinity(0)),
        "CUDA_used":False}
    network_source = ROOT/"common/agents/bc_nn_agent.py"
    agent_source = ROOT/"common/agents/weight_space_programming_agent.py"
    ORIGINAL_FORWARD = source_method(network_source,"BCNetwork","forward",
        {"np":np,"torch":torch,"F":torch.nn.functional,"DEVICE":torch.device("cpu")})
    ORIGINAL_NUMPY = source_method(agent_source,"WeightSpaceProgrammingAgent","_forward_np",{"np":np})
    ORIGINAL_GROUP = source_method(agent_source,"WeightSpaceProgrammingAgent","_group_labels",{"np":np})
    ORIGINAL_ACCURACY = source_method(agent_source,"WeightSpaceProgrammingAgent","_accuracy",{"np":np,"torch":torch})
    (WORK/"action_records").mkdir(exist_ok=True)
    runs = []
    expected = author_table()
    for p in (ROOT/"wsp_experiments/runs").glob("*/run.json"):
        r = json.loads(p.read_text())
        r.update(id=p.parent.name, directory=p.parent)
        assert (p.parent/"DONE").exists()
        runs.append(r)
    runs.sort(key=lambda r:(r["rq"],r["order"],r["model"],r["seed"]))
    assert len(runs)==24
    records = []
    for run in runs:
        env = environment(run["env"],run["constants"],run["prop"])
        assert env["model"].nr_states == run["states"]
        assert abs(env["optimum"]-run["optimum"])<1e-7
        stages = []
        for j, stage in enumerate(("step1","step2","best")):
            path = run["directory"]/("wsp_"+stage+".json")
            agent, arrays, tensor_sha = original_network(path)
            item = check(agent,arrays,tensor_sha,env,run["id"]+"_"+stage)
            COUNTS["original_Torch_accuracy_batches"] += 1
            COUNTS["original_Torch_accuracy_rows"] += len({tuple(x) for x in env["label_X"]})
            accuracy, states, labels, pred, correct = agent._accuracy(env["label_X"],env["label_y"])
            item["dataset_accuracy_percent"] = accuracy
            item["dataset_unique_states"] = len(states)
            item["author_rounded_q"] = expected[run["id"]]["q"][j]
            item["author_rounded_accuracy"] = expected[run["id"]]["accuracy"][j]
            item["q_matches_author_rounded"] = abs(item["q"]-item["author_rounded_q"])<=5.01e-5
            if item["author_rounded_accuracy"] is not None:
                item["accuracy_matches_author_rounded"] = abs(accuracy-item["author_rounded_accuracy"])<=0.00501
            export = json.loads(path.read_text())
            if "result" in export:
                item["author_export_result"] = export["result"]
                item["q_matches_exact_export_tolerance_1e-7"] = abs(item["q"]-export["result"])<1e-7
            if "accuracy" in export:
                item["author_export_accuracy"] = export["accuracy"]
                item["accuracy_matches_export_tolerance_1e-9"] = abs(accuracy-export["accuracy"])<1e-9
            stages.append(item)
        records.append({"run":run["id"],"rq":run["rq"],"environment":run["env"],"model":run["model"],
            "seed":run["seed"],"stages":stages})
        RECORD["run_results"] = records
        RECORD["counts"] = dict(COUNTS)
        RECORD["completed_runs_CPU_seconds"] = time.process_time()-START_CPU
        dump("PARTIAL_RESULT.json",RECORD)
        print(json.dumps({"completed_retained_runs":len(records),"total":24}),flush=True)
    extra = []
    for run in runs:
        if run["env"] not in ("transporter", "transporter_safety"):
            continue
        agent, arrays, tensor_sha = original_network(run["directory"]/"wsp_best.json")
        if run["rq"]=="rq1":
            specs=[("three_jobs","MAX_JOBS=3,MAX_FUEL=10","Pmax=? [ F jobs_done=3 ]"),
                ("safety4","MAX_JOBS=2,MAX_FUEL=10","Pmax=? [ !(passenger & fuel<4) U jobs_done=2 ]")]
        else:
            specs=[("safety5","MAX_JOBS=2,MAX_FUEL=10","Pmax=? [ !(passenger & fuel<5) U jobs_done=2 ]")]
        for name,constants,prop in specs:
            env=environment("transporter",constants,prop)
            item=check(agent,arrays,tensor_sha,env,run["id"]+"_"+name)
            item.update(test=name,run=run["id"],MDP_optimum=env["optimum"])
            extra.append(item)
    for f in manifest["files"]:
        raw=(ROOT/f["path"]).read_bytes()
        assert len(raw)==f["bytes"] and sha(raw)==f["sha256"]
    all_stages=[s for r in records for s in r["stages"]]
    RECORD.update(completed=True,additional_property_checks=extra,
        environments=[x["metadata"] for x in ENVIRONMENTS.values()],input_checked_after=True,
        counts=dict(COUNTS),CPU_seconds=time.process_time()-START_CPU,
        wall_seconds=time.monotonic()-START_WALL,
        dependency_children_CPU_seconds=resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+
            resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
        peak_RSS_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        mismatches={"rounded_q":sum(not s["q_matches_author_rounded"] for s in all_stages),
            "rounded_accuracy":sum(s.get("accuracy_matches_author_rounded") is False for s in all_stages),
            "exact_export_q":sum(s.get("q_matches_exact_export_tolerance_1e-7") is False for s in all_stages),
            "export_accuracy":sum(s.get("accuracy_matches_export_tolerance_1e-9") is False for s in all_stages)})
    dump("RESULT.json",RECORD)
    summary={k:RECORD[k] for k in ("schema","completed","upstream_commit","scope","environment",
        "counts","CPU_seconds","wall_seconds","dependency_children_CPU_seconds","peak_RSS_KiB","mismatches")}
    summary.update(fresh_LLM_calls=0,gradient_steps=0,retained_runs=24,
        retained_stage_checks=len(all_stages),additional_property_checks=len(extra),
        result_sha256=sha((WORK/"RESULT.json").read_bytes()))
    dump("SUMMARY.json",summary)


if __name__=="__main__":
    try:
        main()
    except BaseException as exc:
        RECORD.update(completed=False,error_type=type(exc).__name__,error=str(exc),
            traceback=traceback.format_exc(),counts=dict(COUNTS),CPU_seconds=time.process_time()-START_CPU,
            wall_seconds=time.monotonic()-START_WALL)
        dump("FAILURE.json",RECORD)
        dump("SUMMARY.json",{k:RECORD[k] for k in ("schema","completed","error_type","error","counts",
                                                     "CPU_seconds","wall_seconds")})
        raise
    finally:
        with zipfile.ZipFile(WORK/"REPLAY_EVIDENCE.zip","w",compression=zipfile.ZIP_DEFLATED) as z:
            for name in ("INTENT.json","RESULT.json","FAILURE.json","PARTIAL_RESULT.json",
                         "SUMMARY.json","dependency_install.log","storm_engine.log"):
                p=WORK/name
                if p.exists():
                    z.write(p,name)
            for p in sorted((WORK/"action_records").glob("*.npz")):
                z.write(p,"action_records/"+p.name)
