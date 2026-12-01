"""One independent post-seal draw and complete six-head own-law comparison."""
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sys
import time
import traceback

import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def run(original, candidates, output):
    output.mkdir(exist_ok=False)
    start_cpu, start_wall = time.process_time(), time.monotonic()
    protocol = json.loads((Path(__file__).parent / "PROTOCOL.json").read_text())
    reference = original / "authenticated_v1/044/outer/source/reference"
    sys.path.insert(0, str(reference))
    import data_contract as dc
    import own_context
    import public_sampling
    import value_graph as vg
    seal_raw = (candidates / "CANDIDATE_SEAL.json").read_bytes()
    seal = json.loads(seal_raw)
    assert seal["status"] == "CANDIDATES_FROZEN"
    arms = protocol["arms"]
    models, heads, pins = {}, {}, {}
    for arm in arms:
        raw = (candidates / f"{arm}.MODEL.json.gz").read_bytes()
        if arm.startswith("REPAIR_"):
            assert {"bytes":len(raw), "sha256":digest(raw)} == seal["results"][arm]["model_gzip"]
        models[arm] = json.loads(gzip.decompress(raw))
        heads[arm] = dc.head(models[arm])
        pins[arm] = {"model":digest(raw), "head":digest(heads[arm].tobytes())}
        assert heads[arm][3].tobytes() == heads["KEEP"][3].tobytes()
        protected = json.loads(dc.canonical(models[arm]))
        protected["network"]["w2"] = models["KEEP"]["network"]["w2"]
        protected["network"]["b2"] = models["KEEP"]["network"]["b2"]
        assert protected == models["KEEP"] and dc.exact_radius(heads["KEEP"], heads[arm])["within_shared_ball"]
    source = original / "authenticated_v1/044/outer/source/semantic"
    source_pins = {name:dc.pin(source/(name+".py")) for name in
        ("checked_replay", "legacy_task", "joint_task", "joint_deploy", "run_head_edit", "planning")}
    ctx = own_context.load(source_pins)
    # New RNG material is generated once only after candidates and sources are sealed.
    seeds = os.urandom(128*32)
    (output / "SEEDS.private.bin").write_bytes(seeds)
    (output / "INPUT_SEAL.json").write_bytes(canonical({"candidate_seal_sha256":digest(seal_raw),
        "head_and_model_pins":pins, "sources":source_pins, "seeds_sha256":digest(seeds),
        "numpy":np.__version__, "entropy_calls":1, "protocol_sha256":digest((Path(__file__).parent/"PROTOCOL.json").read_bytes())})+b"\n")
    supports = {
        "IID":dict(durations=(.25,.5),drives=(-1,0,1),reliabilities=(.65,.85),prices=(.03,.12),delays=(1,2),latency_price=.025,repair_price=.03,failure_probability=.08),
        "OOD":dict(durations=(.25,.75,1.5),drives=(-1,0,1),reliabilities=(.55,.95),prices=(.01,.18),delays=(1,2),latency_price=.04,repair_price=.05,failure_probability=.16)}
    observations, seen = [], set()

    def budget():
        if time.process_time()-start_cpu > 1800 or time.monotonic()-start_wall > 2400:
            raise TimeoutError("confirmation resource bound")

    try:
        for domain_index, domain in enumerate(("IID","OOD")):
            for index in range(64):
                budget()
                ordinal = domain_index*64+index
                seed = seeds[ordinal*32:(ordinal+1)*32]
                rng = np.random.Generator(np.random.PCG64(int.from_bytes(seed,"little")))
                public = public_sampling.public_world(rng, supports[domain], (.125,.375,.75),
                    f"hepta-q147-advantage-repair-20261201-3fa9/{domain}/{index}")
                schedule = dict(public)
                del schedule["id"]
                fingerprint = digest(canonical(schedule))
                duplicate = fingerprint in seen
                seen.add(fingerprint)
                graph = vg.build(ctx, public, models["KEEP"], 20000, budget)
                physical = ctx.NumpyPolicy(models["KEEP"])
                x, cache = vg.semantic_inputs(ctx, public, physical, graph["states"], budget)
                hidden = vg.strict_hidden(models["KEEP"], x)
                original_graph = dc.serializable(graph)
                graph_raw = canonical(original_graph)
                item_path = output/f"world_{ordinal:03}"
                item_path.mkdir()
                (item_path/"graph.private.json.gz").write_bytes(gzip.compress(graph_raw,mtime=0))
                arrays = {"hidden": hidden}
                reports = {}
                for arm in arms:
                    budget()
                    scores, belief, logits = vg.strict_scores(heads[arm], hidden)
                    report, raw_arrays = vg.evaluate(graph, scores)
                    reports[arm] = report
                    for key, value in raw_arrays.items(): arrays[arm+"_"+key] = value
                    arrays[arm+"_belief"] = belief
                    arrays[arm+"_logits"] = logits
                np.savez_compressed(item_path/"arrays.private.npz", **arrays)
                differences = {a:reports[a]["utility"]-reports["KEEP"]["utility"] for a in arms}
                bound = protocol["uniform_difference_bounds"][domain]
                assert all(math.isfinite(d) and abs(d) <= bound for d in differences.values())
                row = {"ordinal":ordinal,"domain":domain,"index":index,"states":len(hidden),
                    "seed_sha256":digest(seed),"schedule_sha256":fingerprint,"duplicate_within_new_draw":duplicate,
                    "graph_sha256":digest(graph_raw),"hidden_sha256":digest(hidden.tobytes()),
                    "reports":reports,"differences":differences,"cache":cache,
                    "elapsed_cpu":time.process_time()-start_cpu}
                (item_path/"RESULT.json").write_bytes(canonical(row)+b"\n")
                observations.append(row)
                with (output/"OBSERVATIONS.jsonl").open("ab") as f:
                    f.write(canonical(row)+b"\n");f.flush();os.fsync(f.fileno())
                if (ordinal+1)%16==0: print(json.dumps({"completed":ordinal+1,"cpu":time.process_time()-start_cpu}),flush=True)
        stats = {}
        for domain in ("IID","OOD"):
            rows = [r for r in observations if r["domain"]==domain]
            bound = protocol["uniform_difference_bounds"][domain]
            stats[domain] = {}
            for arm in arms:
                differences = [r["differences"][arm] for r in rows]
                mean = math.fsum(differences)/len(differences)
                lower = mean-bound*math.sqrt(2*math.log(1/.005)/len(differences))
                stats[domain][arm] = {"n":len(rows),"mean":mean,"minimum":min(differences),"maximum":max(differences),
                    "wins":sum(d>0 for d in differences),"ties":sum(d==0 for d in differences),"losses":sum(d<0 for d in differences),
                    "hoeffding_lower":lower,"observed_declines_over_005":sum(d<-.05 for d in differences),
                    "eligible":lower>0 and not any(d<-.05 for d in differences)}
        result = {"status":"COMPLETE","worlds":len(observations),"statistics":stats,
            "duplicates_within_new_draw":sum(r["duplicate_within_new_draw"] for r in observations),
            "head_pins":pins,"work":vg.WORK,"cpu_seconds":time.process_time()-start_cpu,
            "wall_seconds":time.monotonic()-start_wall,"new_neural_backward_passes":0,"new_adoption":False,
            "scope":protocol["scope"],"conditional_on_fixed_own_law":True,"confirmation_used_for_selection":False}
    except BaseException:
        result = {"status":"FAILED","completed_worlds":len(observations),"error":traceback.format_exc(),
            "work":vg.WORK,"cpu_seconds":time.process_time()-start_cpu,"wall_seconds":time.monotonic()-start_wall}
    (output/"RESULT.json").write_bytes(canonical(result)+b"\n")
    print(json.dumps({"status":result["status"],"completed":len(observations),"cpu":result["cpu_seconds"]}),flush=True)
    return result["status"] == "COMPLETE"


if __name__ == "__main__":
    raise SystemExit(0 if run(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3])) else 1)
