"""New recovery source. This is not the lost 5c368b... experiment source.

Recover fixed public WeightCode artifacts and the previously recorded comparison.
No model/hyperparameter is selected using evaluation outcomes. A discrepancy is
retained as a discrepancy; this program contains no adaptation or retry loop.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import platform
import resource
import sys
import time
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "official_source_snapshot/downloads/hf/weights/instances/ncc5c260f"
INPUTS = ROOT / "recovery_inputs"
OUT = ROOT / "recovery_actual_v1"
CHECKPOINTS = (10, 30, 100, 300)
RATES = (0.001, 0.01)
STATS = {"forward_calls": 0, "forward_rows": 0, "forward_chunk_calls": 0,
         "head_calls": 0, "head_rows": 0, "tensor_parameter_words_loaded": 0,
         "training_gradient_evaluations": 0, "optimizer_steps": 0,
         "finite_difference_loss_calls": 0, "training_loss_calls": 0,
         "f32_parity_words_checked": 0, "test_opens_before_commit": 0}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def blob(path: Path) -> dict:
    b = path.read_bytes()
    return {"path": str(path), "bytes": len(b), "sha256": sha(b)}


def canonical(arrays: dict) -> str:
    h = hashlib.sha256()
    for k in sorted(arrays):
        a = np.asarray(arrays[k])
        h.update(k.encode()); h.update(b"\0")
        h.update(a.dtype.str.encode()); h.update(b"\0")
        h.update(",".join(map(str, a.shape)).encode()); h.update(b"\0")
        h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest()


def load_npz(path: Path) -> dict:
    with np.load(path, allow_pickle=False) as f:
        return {k: np.ascontiguousarray(f[k]) for k in f.files}


def save_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2,
                               allow_nan=False) + "\n", encoding="utf-8")


def elapsed(start) -> dict:
    return {"cpu_seconds": time.process_time() - start[0],
            "wall_seconds": time.monotonic() - start[1]}


def clock():
    return time.process_time(), time.monotonic()


def decode(x: np.ndarray, spec: dict) -> list[str]:
    names = {int(t["id"]): t["name"] for t in spec["input"]["tokens"]}
    special = {"BOS", "SEP", "OUT", "PAD"}
    return [" ".join(names[int(t)] for t in row if names[int(t)] not in special)
            for row in x]


def prepare(archive: Path) -> None:
    start = clock()
    INPUTS.mkdir(exist_ok=False)
    selected = {
        "deltas.npz": "runs/20261202T055908.483304Z/replay/run/out/deltas.npz",
        "test_inputs.npz": "causal_ablation_2x2_v1/INPUTS.npz",
        "earlier_owner_official_result.json": "runs/20261202T055908.483304Z/result.json",
        "official_patch.json": "downloads/hf/records/sessions/s9be29c2c302e4daa/final/patch.json",
        "official_program_run.json": "downloads/hf/records/sessions/s9be29c2c302e4daa/final/program_run.json",
        "identity.py": "source_verified_v2/weightcode/common/identity.py",
    }
    provenance = []
    with zipfile.ZipFile(archive) as z:
        for dest, member in selected.items():
            data = z.read(member)
            (INPUTS / dest).write_bytes(data)
            provenance.append({"member": member, **blob(INPUTS / dest)})
    e = load_npz(BASE / "evidence.npz")
    x = np.ascontiguousarray(np.concatenate((e["x_prim"], e["x_old"])), dtype="<i8")
    y = np.ascontiguousarray(np.concatenate((e["y_prim"], e["y_old"])), dtype="<i8")
    assert sha(x.tobytes()) == "e722ee3c6d5611decef79f0729e500b5d00a3b2d5f1ee79ca12b8095d5b1a6da"
    assert sha(y.tobytes()) == "cb464d39c7922e4b1cdac9ff27efb56e5315063387aa7079552afb2f1a4742fc"
    assert x.shape == y.shape == (65, 59) and (y >= 0).sum() == 3120
    spec = json.loads((BASE / "model_spec.json").read_text())
    literal = [{"row": i, "command": c, "x": x[i].tolist(), "y": y[i].tolist()}
               for i, c in enumerate(decode(x, spec))]
    save_json(INPUTS / "TRAIN65_LITERAL.json", literal)
    np.savez(INPUTS / "train65.npz", x=x, y=y)
    # This phase reads the persisted original split only for fixed identity.
    # No parameter, optimizer or test statistic is computed in prepare().
    test = load_npz(INPUTS / "test_inputs.npz")
    record = {"phase": "RECOVERY_INPUT_PREPARATION_ONLY", "new_scientific_runs": 0,
              "source_archive": blob(archive), "members": provenance,
              "train_x_raw_sha256": sha(x.tobytes()), "train_y_raw_sha256": sha(y.tobytes()),
              "train_literal": blob(INPUTS / "TRAIN65_LITERAL.json"),
              "test_canonical_sha256": canonical(test), "test_rows": len(test["x"]),
              "cost": elapsed(start), "neural_forward_calls": 0, "gradient_calls": 0}
    save_json(INPUTS / "PREPARATION.json", record)
    print(json.dumps(record))


def run() -> None:
    start = clock()
    frozen = json.loads((ROOT / "RECOVERY_PROTOCOL_FROZEN.json").read_text())
    assert sha(Path(__file__).read_bytes()) == frozen["source_sha256"]
    for pin in frozen["input_pins"]:
        assert sha(Path(pin["path"]).read_bytes()) == pin["sha256"], pin["path"]
    assert not OUT.exists(), "Run directory already exists; no retry or overwrite"
    OUT.mkdir()
    deadline = start[0] + frozen["whole_cpu_ceiling_seconds"]

    def budget():
        if time.process_time() >= deadline or time.monotonic() - start[1] >= 150:
            raise RuntimeError("RECOVERY predeclared execution budget exhausted")

    spec = json.loads((BASE / "model_spec.json").read_text())
    base = load_npz(BASE / "model.npz")
    assert canonical(base) == "9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc"
    deltas = load_npz(INPUTS / "deltas.npz")
    child = dict(base)
    for k, d in deltas.items():
        child[k] = (base[k].astype(np.float64) + d.astype(np.float64)).astype(np.float32)
    assert canonical(child) == "6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0"
    changed = sum(int(np.count_nonzero(base[k].view(np.uint32) != child[k].view(np.uint32))) for k in base)
    assert changed == 257
    np.savez(OUT / "RECOVERED_OFFICIAL_CHILD.npz", **child)
    assert canonical(load_npz(OUT / "RECOVERED_OFFICIAL_CHILD.npz")) == canonical(child)
    train = load_npz(INPUTS / "train65.npz")
    x, y = train["x"], train["y"]
    assert sha(x.tobytes()) == frozen["training_x_raw_sha256"]
    assert sha(y.tobytes()) == frozen["training_y_raw_sha256"]
    outmask = y >= 0
    target = y[outmask]
    cls = list(spec["classes"])
    jc = cls.index("I_JUMP")
    pc = [cls.index("I_" + s) for s in ("WALK", "LOOK", "RUN")]
    toks = {t["name"]: int(t["id"]) for t in spec["input"]["tokens"]}
    jid = toks["jump"]
    original_theta = np.concatenate((base["head.weight"][jc], base["head.bias"][[jc]])).astype(np.float64)
    centroid_start = clock()
    shared_embedding = np.asarray(base["tok_emb.weight"], dtype=np.float64).copy()
    shared_embedding[jid] = shared_embedding[[toks[k] for k in ("walk", "look", "run")]].mean(axis=0)
    shared_embedding = shared_embedding.astype(np.float32)
    assert np.array_equal(shared_embedding.view(np.uint32), child["tok_emb.weight"].view(np.uint32))
    costs = {"shared_embedding_construction": elapsed(centroid_start)}

    module_spec = importlib.util.spec_from_file_location("official_forward_recovery", BASE / "forward.py")
    fwd = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(fwd)
    raw_linear, raw_tensor = fwd._linear, fwd._tensor
    captured = []

    def tensor_count(params, key):
        STATS["tensor_parameter_words_loaded"] += int(np.asarray(params[key]).size)
        return raw_tensor(params, key)

    def linear_capture(a, params, name):
        if name == "head":
            captured.append(a.copy())
            STATS["forward_chunk_calls"] += 1
        return raw_linear(a, params, name)

    fwd._tensor = tensor_count
    fwd._linear = linear_capture

    def forward_capture(params, rows):
        captured.clear()
        out = fwd.forward(params, rows)
        hidden = np.concatenate(captured, axis=0)
        STATS["forward_calls"] += 1; STATS["forward_rows"] += len(rows)
        check = raw_linear(hidden, params, "head").astype(np.float32)
        STATS["head_calls"] += 1; STATS["head_rows"] += len(rows)
        assert np.array_equal(out.view(np.uint32), check.view(np.uint32))
        STATS["f32_parity_words_checked"] += int(out.size)
        return hidden, out

    models = [base, {**base, "tok_emb.weight": shared_embedding}]
    heads, metadata, selected, features = {}, {}, {}, {}
    gradchecks = {}
    for embed, params in enumerate(models):
        family = f"E{embed}"
        fs = clock()
        hidden, logits = forward_capture(params, x)
        H = np.concatenate((hidden[outmask], np.ones((len(target), 1))), axis=1)
        other_full = raw_linear(hidden, params, "head")[outmask]
        STATS["head_calls"] += 1; STATS["head_rows"] += len(x)
        others = [k for k in range(7) if k != jc]
        m = other_full[:, others].max(axis=1)
        lse = m + np.log(np.exp(other_full[:, others] - m[:, None]).sum(axis=1))
        isjump = (target == jc).astype(np.float64)
        fixed_label_scores = other_full[np.arange(len(target)), target]
        costs[family + "_fit_features"] = elapsed(fs)
        features[family] = {"H_sha256": sha(np.ascontiguousarray(H).tobytes()),
                            "other_logits_sha256": sha(np.ascontiguousarray(other_full[:, others]).tobytes()),
                            "shape": list(H.shape)}

        def loss(theta):
            STATS["training_loss_calls"] += 1
            z = H @ theta
            # Stable full seven-way CE with the six protected logits fixed.
            ce = np.where(isjump > 0, np.logaddexp(0.0, lse-z),
                          (lse-fixed_label_scores) + np.logaddexp(0.0, z-lse))
            return float(ce.mean())

        def grad(theta):
            STATS["training_gradient_evaluations"] += 1
            d = H @ theta - lse
            p = np.exp(-np.logaddexp(0.0, -d))
            return H.T @ (p - isjump) / len(target)

        def keep_head(label, theta, info):
            v = np.asarray(theta, dtype=np.float32)
            heads[label] = v.copy()
            delta = v.astype(np.float64)-original_theta
            metadata[label] = {"label": label, "embedding": family,
                "train_ce": loss(v.astype(np.float64)), "head_l2": float(np.linalg.norm(delta)),
                "head_linf": float(np.max(np.abs(delta))),
                "changed_head_f32_words": int(np.count_nonzero(v.view(np.uint32) != original_theta.astype(np.float32).view(np.uint32))),
                "head_raw_sha256": sha(v.tobytes()), **info}

        keep_head(family + "_KEEP", original_theta, {"method": "KEEP"})
        ds = clock()
        old_logits = logits[1:].astype(np.float64)
        old_out = old_logits[x[1:] == toks["OUT"]]
        winner = old_out.argmax(axis=1)
        primitive = old_out[np.isin(winner, pc)]
        floor = float((primitive.max(axis=1)-primitive[:, pc].mean(axis=1)).min())
        direct = np.concatenate((child["head.weight"][jc].astype(np.float64),
                                  [base["head.bias"][pc].astype(np.float64).mean()+0.9*floor]))
        keep_head(family + "_DIRECT64", direct, {"method": "DIRECT64", "floor": floor})
        costs[family + "_DIRECT64"] = elapsed(ds)

        gs = clock()
        g = grad(original_theta)
        checks = []
        directions = [np.eye(129)[j] for j in (0, 31, 127, 128)]
        directions.append(np.where(np.arange(129) % 2, -1.0, 1.0)/math.sqrt(129))
        for v in directions:
            eps = 1e-4
            fd = (loss(original_theta+eps*v)-loss(original_theta-eps*v))/(2*eps)
            STATS["finite_difference_loss_calls"] += 2
            analytic = float(g @ v)
            err = abs(fd-analytic)
            assert err < 1e-7*max(1.0, abs(analytic)), (fd, analytic)
            checks.append({"finite_difference": fd, "analytic": analytic, "abs_error": err})
        gradchecks[family] = checks
        costs[family + "_gradient_check"] = elapsed(gs)

        os_start = clock()
        names = []
        for lr in RATES:
            theta = original_theta.copy()
            first = np.zeros(129); second = np.zeros(129)
            for step in range(1, 301):
                g = grad(theta)
                first = .9*first + .1*g
                second = .999*second + .001*g*g
                theta = (theta-lr*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)).astype(np.float32).astype(np.float64)
                STATS["optimizer_steps"] += 1
                if step in CHECKPOINTS:
                    name = f"{family}_ADAM_LR{lr:g}_S{step}"
                    keep_head(name, theta, {"method": "Adam", "lr": lr, "steps": step})
                    names.append(name)
                if step % 16 == 0:
                    budget()
                    if time.process_time() - os_start[0] >= 10:
                        raise RuntimeError("RECOVERY Adam family 10 CPU-second ceiling exhausted")
        costs[family + "_Adam_family"] = elapsed(os_start)
        selected[family] = min(names, key=lambda k: (metadata[k]["train_ce"], metadata[k]["steps"], metadata[k]["lr"]))

    # The author full-input edit remains a separate factorial, never a matched64 comparator.
    for e in (0, 1):
        for w in (0, 1):
            for b in (0, 1):
                name = f"FULL_FACTOR_{e}{w}{b}"
                h = original_theta.astype(np.float32).copy()
                if w: h[:128] = child["head.weight"][jc]
                if b: h[128] = child["head.bias"][jc]
                heads[name] = h
                metadata[name] = {"label": name, "embedding": f"E{e}", "method": "FULL_FACTORIAL",
                                  "factors": [e, w, b], "head_raw_sha256": sha(h.tobytes())}

    np.savez(OUT / "CANDIDATE_HEADS.npz", **heads)
    assert all(np.array_equal(load_npz(OUT / "CANDIDATE_HEADS.npz")[k].view(np.uint32), v.view(np.uint32)) for k, v in heads.items())
    commit = {"selection_rule": "train CE only, predeclared tie break step then lr",
              "selected": selected, "metadata": metadata, "candidate_heads": blob(OUT / "CANDIDATE_HEADS.npz"),
              "test_opens_in_run_before_commit": 0, "cost_to_commit": elapsed(start)}
    save_json(OUT / "CANDIDATE_COMMIT.json", commit)
    print(json.dumps({"event": "COMMITTED_BEFORE_TEST_OPEN", "selected": selected,
                      "heads": len(heads), "sha256": blob(OUT / "CANDIDATE_COMMIT.json")["sha256"]}), flush=True)

    test_start = clock()
    test = load_npz(INPUTS / "test_inputs.npz")
    assert canonical(test) == frozen["test_canonical_sha256"]
    tx, ty = test["x"], test["y"]
    assert tx.shape == ty.shape == (3568, 59)
    train_rows = {row.tobytes() for row in x}
    intersections = {"new": sum(row.tobytes() in train_rows for row in tx[:2568]),
                     "old": sum(row.tobytes() in train_rows for row in tx[2568:])}
    assert intersections == {"new": 0, "old": 0}
    costs["test_input_load_and_overlap_check"] = elapsed(test_start)
    pred = {k: np.empty((3568, 59), dtype=np.int16) for k in heads}
    diagnostic_keys = ["E1_DIRECT64", "E1_ADAM_LR0.01_S30", "E1_ADAM_LR0.01_S300"]
    diagnostic_logits = {k: np.empty((3568, 59, 7), dtype=np.float32) for k in diagnostic_keys}
    ev = clock()
    for embed, params in enumerate(models):
        family = f"E{embed}"
        names = [k for k in heads if metadata[k]["embedding"] == family]
        for part_start, part_stop in ((0,2568), (2568,3568)):
            for begin in range(part_start, part_stop, 128):
                end = min(begin+128, part_stop)
                hidden, original = forward_capture(params, tx[begin:end])
                for name in names:
                    hw = base["head.weight"].copy(); hb = base["head.bias"].copy()
                    hw[jc] = heads[name][:128]; hb[jc] = heads[name][128]
                    out = raw_linear(hidden, {"head.weight":hw,"head.bias":hb}, "head").astype(np.float32)
                    STATS["head_calls"] += 1; STATS["head_rows"] += end-begin
                    pred[name][begin:end] = out.argmax(axis=-1).astype(np.int16)
                    if name in diagnostic_logits: diagnostic_logits[name][begin:end] = out
                    if name == family + "_KEEP":
                        assert np.array_equal(out.view(np.uint32), original.view(np.uint32))
                        STATS["f32_parity_words_checked"] += int(out.size)
                budget()
        print(json.dumps({"event":"EVALUATED", "embedding": family, "head_variants": len(names),
                          "cost_so_far": elapsed(start)}), flush=True)
    costs["shared_final_evaluation"] = elapsed(ev)

    metrics = {}
    for name, p in pred.items():
        metrics[name] = {}
        for label, sl in (("new",slice(0,2568)),("old",slice(2568,None))):
            yy = ty[sl]
            right = np.all((p[sl] == yy) | (yy < 0), axis=1)
            base_right = np.all((pred["E0_KEEP"][sl] == yy) | (yy < 0), axis=1)
            metrics[name][label] = {"n":len(right),"correct":int(right.sum()),
                "fixed":int((right & ~base_right).sum()),"broken":int((~right & base_right).sum()),
                "wrong_tokens":int(((p[sl]!=yy)&(yy>=0)).sum())}
    expected = frozen["recorded_old_metrics"]
    metric_comparison = {k: {"recorded":v,"recovery":metrics[k]["new"]["correct"],
                             "same":v==metrics[k]["new"]["correct"]} for k,v in expected.items()}
    np.savez_compressed(OUT / "FINAL_PREDICTIONS.npz", **pred, y=ty, x=tx, idx=test["idx"])
    np.savez_compressed(OUT / "THREE_FIXED_HEAD_LOGITS.npz", **diagnostic_logits)
    stages = {}
    for name in diagnostic_keys:
        p = pred[name][:2568]; yy=ty[:2568]; mask=yy>=0
        stages[name] = {"jump_missing":int(((yy==jc)&(p!=jc)).sum()),
                        "jump_excess":int(((yy!=jc)&(p==jc)&mask).sum()),
                        "other_wrong":int(((yy!=jc)&(p!=jc)&(p!=yy)&mask).sum())}
    p30,p300=pred[diagnostic_keys[1]][:2568],pred[diagnostic_keys[2]][:2568]
    drift = {"jump_to_nonjump":int(((p30==jc)&(p300!=jc)&(ty[:2568]>=0)).sum()),
             "nonjump_to_jump":int(((p30!=jc)&(p300==jc)&(ty[:2568]>=0)).sum())}
    result = {"schema":"hepta.weightcode.recovery.new_source.v1", "phase":"RECOVERY_ONLY",
        "original_source_restored":False,"new_scientific_discovery":False,
        "source":blob(Path(__file__)),"protocol":blob(ROOT/"RECOVERY_PROTOCOL_FROZEN.json"),
        "numpy_version":np.__version__,"python_version":sys.version,"platform":platform.platform(),
        "thread_environment":{k:os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")},
        "recovered_official_child_canonical_sha256":canonical(child),"official_child_changed_f32_words":changed,
        "official_program_reexecuted":False,"official_child_recovery_method":"apply persisted original F64 deltas; no program discovery forward replay",
        "shared_embedding_edit_cost_separate":True,"training_features":features,"gradient_checks":gradchecks,
        "train_selection":selected,"metadata":metadata,"metrics":metrics,
        "recorded_metric_comparison":metric_comparison,"all_recorded_new_counts_same":all(v["same"] for v in metric_comparison.values()),
        "every_old_correct_count_996":all(v["old"]["correct"]==996 for v in metrics.values()),
        "data_overlap":intersections,"fresh_test_claimed":False,"stages_from_predictions":stages,
        "step30_to_300":drift,"step30_status":"post-hoc descriptive trajectory, not train-selected result",
        "counters":STATS,"phase_costs":costs,"cost":elapsed(start),"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "outputs":[blob(p) for p in sorted(OUT.iterdir()) if p.is_file()],
        "limits":["Same editable support and labels, no norm constraint for either method; not an equal-norm comparison.",
                  "Eight full-input factors are separate from matched64, which uses only the fixed65 evidence rows.",
                  "Original lost physical run and current recovery have different source, timings and serialization; aggregate agreement is not byte recovery of those files.",
                  "This analytic head-only optimizer is not full-model backprop training or an entry in the official training-free benchmark.",
                  "Reused original held-out split has been seen before; no fresh-generalization claim."]}
    save_json(OUT / "RESULT.json", result)
    print(json.dumps({"status":"RECOVERY_COMPLETED","all_recorded_new_counts_same":result["all_recorded_new_counts_same"],
                      "every_old_correct_count_996":result["every_old_correct_count_996"],"cost":result["cost"],
                      "result_sha256":blob(OUT/"RESULT.json")["sha256"]}), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare","run"))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        if args.archive is None: parser.error("prepare requires --archive")
        prepare(args.archive)
    else:
        run()
