"""Audit a complete fixed ICL archive without Torch, models, tokenizers or fitting.

This checks archived evidence, not an independent repeat of neural execution.
The scientific experiment's original failure status is never changed here.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import io
import json
import math
from pathlib import Path
import re
import time
import unicodedata
import zipfile

SOURCE_SHA = "daf62c26b7289d7bfed8c27ba04284b72bc2b8abc38a6fb7fcaf082a97362792"
SPLIT_SHA = "82a3fdd7041db20805992c4307b7556e7f13603ae7d4ce1507438286b9d2c397"
DELTA_SHA = "39a91b481de8e141b10fcb510e5fbbb5e1f46741e70a890a006390b83ca4ef2d"
REMOTE_SHA = "18eafeb73be14209c2788b4e2400d0ffee35975e0687e37f210a0a86225cbace"
LAYERS = (8, 12, 14, 16, 20)
LRS = (0.0003, 0.001, 0.003)
TEMPLATES = {
    "train": ("Input: {x}\nOutput:", "Input: {x}\nOutput: {y}\n\n"),
    "qa": ("Q: {x}\nA:", "Q: {x}\nA: {y}\n\n"),
    "arrow": ("{x} ->", "{x} -> {y}\n"),
    "word_answer": ("word: {x}\nanswer:", "word: {x}\nanswer: {y}\n\n"),
}


def need(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def norm(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.strip().lower().split("\n")[0].strip()
    return re.sub(r'[\.\,\;\:\!\?\"“”‘’]+$', "", text).strip().strip("'\"")


def score(text, answers, strict=False):
    g = norm(text)
    return bool(g) and any(g == norm(a) or (not strict and
        (g.startswith(norm(a) + " ") or g.startswith(norm(a) + ","))) for a in answers)


def dyadic(word):
    sign, exponent, fraction = word >> 31, (word >> 23) & 255, word & 0x7fffff
    need(exponent != 255, "finite F32 word")
    n = (fraction + (1 << 23 if exponent else 0)) * (-1 if sign else 1)
    shift = exponent - 150 if exponent else -149
    return Fraction(n << shift) if shift >= 0 else Fraction(n, 1 << -shift)


def rn32(value):
    if not value:
        return 0
    sign = int(value < 0)
    value = abs(value)
    n, d = value.numerator, value.denominator
    exponent = n.bit_length() - d.bit_length()
    if (n < d << exponent) if exponent >= 0 else (n << -exponent < d):
        exponent -= 1
    scale = 149 if exponent < -126 else 23 - exponent
    numerator, denominator = (n << scale, d) if scale >= 0 else (n, d << -scale)
    q, r = divmod(numerator, denominator)
    if 2 * r > denominator or (2 * r == denominator and q & 1):
        q += 1
    if exponent < -126:
        need(q <= 1 << 23, "subnormal rounding")
        body = q
    else:
        if q == 1 << 24:
            q >>= 1
            exponent += 1
        need(-126 <= exponent <= 127 and 1 << 23 <= q < 1 << 24, "finite normal rounding")
        body = ((exponent + 127) << 23) | (q - (1 << 23))
    return (sign << 31) | body


def main(args):
    started, cpu = time.monotonic(), time.process_time()
    path = Path(args.archive)
    need(path.is_file() and not path.is_symlink() and path.stat().st_size == args.bytes
         and 0 < args.bytes <= 134217728, "bounded exact archive size")
    raw = path.read_bytes()
    need(sha(raw) == args.sha256, "caller-bound original archive")
    z = zipfile.ZipFile(io.BytesIO(raw))
    infos = z.infolist()
    need(0 < len(infos) <= 256 and sum(i.file_size for i in infos) <= 134217728 + 262144,
         "expanded archive bound before CRC")
    names = [i.filename for i in infos]
    need(len(names) == len(set(names)), "unique archive members")
    need(all(not Path(n).is_absolute() and ".." not in Path(n).parts and "\\" not in n for n in names),
         "relative archive members")
    need(z.testzip() is None, "archive CRC")
    manifest = json.loads(z.read("MEMBER_MANIFEST.json"))
    need(set(names) == set(manifest) | {"MEMBER_MANIFEST.json"}, "complete manifest")
    for name, pin in manifest.items():
        data = z.read(name)
        need({"bytes": len(data), "sha256": sha(data)} == pin, "member identity " + name)

    def js(name):
        return json.loads(z.read(name))

    def lines(name):
        return [json.loads(line) for line in z.read(name).splitlines()]

    result = js("science/RESULT.json")
    need(result["status"] == "COMPLETE", "complete original scientific evidence required")
    launch = js("launch_evidence/LAUNCH_RESULT.json")
    need(launch["status"] == "COMPLETE" and launch["cost"]["scientific_subprocesses_requested"] == 1,
         "one successful original scientific child")
    need(sha(z.read("science/EXECUTED_SOURCE.py")) == SOURCE_SHA, "exact executed scientific source")
    contract_raw = z.read("science/EXECUTION_CONTRACT.original.json")
    contract = json.loads(contract_raw)
    need(contract == js("science/EXECUTION_CONTRACT.json") == js("EXECUTION_CONTRACT.json"),
         "unchanged execution contract")
    need(contract["source_sha256"] == SOURCE_SHA and contract["execution_authorized"] is True,
         "source-bound original execution authorization")
    need(contract["source_commit"] == "9666622ff252a002f5a96edb7800b676bdf0b795",
         "exact frozen scientific commit")
    need(sha(z.read("source/REMOTE_ASSETS.json")) == REMOTE_SHA, "exact asset identity manifest")
    for item in js("source/REMOTE_ASSETS.json")["assets"]:
        need(contract["assets"][item["relative"]] == {k: item[k] for k in ("bytes", "sha256")},
             "fixed original model/tokenizer/corpus asset " + item["relative"])
    need(sha(z.read("assets/SPLIT.json")) == SPLIT_SHA and sha(z.read("assets/selected_delta.pt")) == DELTA_SHA,
         "exact split and published delta")
    split = js("assets/SPLIT.json")
    need([len(split[k]) for k in ("train", "dev", "test")] == [16, 30, 129], "split sizes")
    expected_phases = {}
    total_records = 0

    def check_rows(rows, items, condition, template="train", demos=()):
        nonlocal total_records
        need(len(rows) == len(items), "complete evaluation " + condition)
        need(all(type(row["correct"]) is bool and type(row["strict_correct"]) is bool for row in rows), "boolean scores")
        query, example = TEMPLATES[template]
        prefix = "".join(example.format(x=x, y=ys[0]) for x, ys in demos)
        for i, (row, (x, gold)) in enumerate(zip(rows, items)):
            need((row["index"], row["input"], row["gold"], row["template"], row["condition"]) ==
                 (i, x, gold, template, condition), "ordered row identity")
            need(row["prompt"] == prefix + query.format(x=x), "exact prompt")
            need(row["normalized"] == norm(row["raw_generation"])
                 and row["correct"] == score(row["raw_generation"], gold)
                 and row["strict_correct"] == score(row["raw_generation"], gold, True), "independent scores")
            need(len(row["input_ids"]) == len(row["attention_mask"])
                 and all(type(x) is int and 0 <= x < 151936 for x in row["input_ids"] + row["generated_ids"])
                 and all(type(x) is int and x in (0, 1) for x in row["attention_mask"]), "token ledger types")
        counts = expected_phases.setdefault(condition, Counter())
        for start in range(0, len(rows), 32):
            batch = rows[start:start + 32]
            lengths = {len(r["generated_ids"]) for r in batch}
            need(len(lengths) == 1 and 1 <= next(iter(lengths)) <= 6, "complete greedy batch lengths")
            calls = next(iter(lengths))
            counts.update(requested=calls, completed=calls, rows=len(batch) * calls,
                          tokens=sum(sum(r["attention_mask"]) for r in batch) + len(batch) * (calls - 1))
        total_records += len(rows)
        return {"correct": sum(r["correct"] for r in rows),
                "strict": sum(r["strict_correct"] for r in rows), "n": len(rows)}

    checkpoints = lines("science/CHECKPOINTS.jsonl")
    traversal = [(layer, lr, step) for layer in LAYERS for lr in LRS for step in range(10, 121, 10)]
    need(len(checkpoints) == len(traversal) == 180, "all 180 candidate records")
    best = None
    for row, key in zip(checkpoints, traversal):
        need((row["layer"], row["lr"], row["step"]) == key, "fixed candidate traversal")
        dev = check_rows(row["dev"], split["dev"], "selection_dev")
        train = check_rows(row["train"], split["train"], "selection_train")
        score_pair = [dev["correct"], train["correct"]]
        need(row["score"] == score_pair, "candidate counts")
        if best is None or tuple(score_pair) > tuple(best["score"]):
            best = row
    selected = js("science/SELECTED_CHECKPOINT_BEFORE_TEST.json")
    need(all(selected[k] == best[k] for k in ("layer", "lr", "step", "score"))
         and selected["selection_complete_before_test"] is True, "fixed earliest maximizer")
    steps = lines("science/FIT_STEPS.jsonl")
    need(len(steps) == 1800, "all optimizer-step records")
    for row, key in zip(steps, ((l, r, s) for l in LAYERS for r in LRS for s in range(1, 121))):
        need((row["layer"], row["lr"], row["step"]) == key and math.isfinite(row["loss"]), "fit step identity/finite")
    configs = lines("science/CONFIGURATIONS.jsonl")
    need([(r["layer"], r["lr"], r["steps"], r["status"]) for r in configs] ==
         [(l, r, 120, "complete") for l in LAYERS for r in LRS], "all fifteen finished configurations")
    training = js("science/TRAINING_TOKENS.json")
    need(len(training["input_ids"]) == len(training["attention_mask"]) == len(training["labels"]) == 16,
         "sixteen training sequences")
    expected_phases["fit"] = Counter(requested=1800, completed=1800, rows=1800 * 16,
        tokens=1800 * sum(sum(mask) for mask in training["attention_mask"]))
    original = {}
    arm_metrics = {}
    for arm in ("base", "released", "rank1"):
        recorded = js("science/" + arm + "_METRICS.json")
        metrics = {}
        for template in TEMPLATES:
            rows = lines("science/" + arm + "__" + template + ".jsonl")
            metrics[template] = check_rows(rows, split["test"], arm + "/" + template, template)
            if template == "train":
                original[arm] = rows
        for part in ("train", "dev"):
            metrics[part + "_split"] = check_rows(lines("science/" + arm + "__" + part + "_split.jsonl"),
                                                  split[part], arm + "/" + part + "_split")
        need(metrics == recorded["accuracy_counts"], "all recorded arm metrics")
        pp = recorded["perplexity"]
        need((pp["windows"], pp["tokens"], pp["predicted_tokens"]) == (24, 12288, 12264)
             and len(pp["window_losses"]) == 24 and all(math.isfinite(x) for x in pp["window_losses"]), "Wiki evidence")
        mean = math.fsum(pp["window_losses"]) / 24
        need(mean == pp["mean_loss"] and math.isclose(math.exp(mean), pp["ppl_F64"], rel_tol=4e-15),
             "independent Wiki aggregate; libm exp tolerance only")
        expected_phases[arm + "/perplexity"] = Counter(requested=24, completed=24, rows=24, tokens=12288)
        arm_metrics[arm] = metrics
    for template in TEMPLATES:
        check_rows(lines("science/ICL16__" + template + ".jsonl"), split["test"],
                   "ICL16/" + template, template, split["train"])
    expected_phases["setup"] = Counter(requested=0, completed=0, rows=0, tokens=0)
    expected_phases["delta_apply"] = Counter(requested=0, completed=0, rows=0, tokens=0)
    cost = result["cost"]
    need({k: dict(v) for k, v in expected_phases.items()} == cost["phase_counts"], "independent per-phase call ledger")
    totals = sum(expected_phases.values(), Counter())
    need(cost["counts"]["forward_requested"] == cost["counts"]["forward_completed"] == totals["requested"]
         and cost["counts"]["sequence_rows"] == totals["rows"]
         and cost["counts"]["nonpadding_input_tokens"] == totals["tokens"], "full forward ledger")
    need(all(cost["counts"][k] == 1800 for k in ("backward_requested", "backward_completed",
         "optimizer_requested", "optimizer_completed")), "complete gradient cost")

    import numpy as np
    base = js("science/BASE_PARAMETER_INVENTORY.json")
    need(sum(p["words"] for n, p in base.items() if not n.startswith("buffer::")) == 494032768,
         "complete unique parameter count")
    for n, item in base.items():
        need(math.prod(item["shape"]) == item["words"] and re.fullmatch("[0-9a-f]{64}", item["sha256"]),
             "inventory shape/hash " + n)
    with np.load(io.BytesIO(z.read("science/RANK1_STORED_PATCH.npz")), allow_pickle=False) as f:
        need(set(f.files) == {"old", "new", "u", "v"}, "rank-one patch members")
        arrays = {k: f[k].copy() for k in f.files}
    need(all(a.dtype == np.float32 and np.isfinite(a).all() for a in arrays.values()), "rank-one finite F32")
    need(arrays["old"].shape == arrays["new"].shape == (896, 4864)
         and arrays["u"].shape == (896,) and arrays["v"].shape == (4864,), "rank-one shapes")
    rank_audit = js("science/RANK1_EDIT_AUDIT.json")
    patch_bytes = z.read("science/RANK1_STORED_PATCH.npz")
    need(selected["patch"] == {"bytes": len(patch_bytes), "sha256": sha(patch_bytes)}, "selected stored patch pin")
    matrix_name = "model.layers." + str(selected["layer"]) + ".mlp.down_proj.weight"
    need(sha(arrays["old"].tobytes()) == base[matrix_name]["sha256"]
         and sha(arrays["new"].tobytes()) == rank_audit["inventory"][matrix_name]["sha256"], "rank-one original/new bytes")
    changed = int(np.count_nonzero(arrays["old"].view(np.uint32) != arrays["new"].view(np.uint32)))
    need(changed == rank_audit["changed_words"] and all(rank_audit["inventory"][n] == p
         for n, p in base.items() if n != matrix_name), "rank-one scope")
    difference = arrays["new"].astype(np.float64) - arrays["old"].astype(np.float64)
    stored_norm = float(np.sqrt(np.sum(difference * difference, dtype=np.float64)))
    need(math.isclose(stored_norm, rank_audit["stored_delta_L2"], rel_tol=1e-12, abs_tol=1e-15),
         "independent stored F32 difference norm; reduction tolerance only")
    numpy_merged = np.add(arrays["old"], np.multiply(arrays["u"][:, None], arrays["v"][None, :],
                          dtype=np.float32), dtype=np.float32)
    merge_words = int(np.count_nonzero(numpy_merged.view(np.uint32) != arrays["new"].view(np.uint32)))
    merged_score = [arm_metrics["rank1"]["dev_split"]["correct"], arm_metrics["rank1"]["train_split"]["correct"]]
    need(merged_score == selected["score"], "merged dev/train counts")
    inverse_rank = js("science/RANK1_INVERSE.json")
    need(inverse_rank["all_original_parameter_hashes_equal"] is True, "runtime full-state inverse evidence")
    with np.load(io.BytesIO(z.read("science/RELEASED_STORED_PATCH.npz")), allow_pickle=False) as f:
        need(set(f.files) == {"idx", "old", "new"}, "released patch members")
        idx, old, new = (f[k].copy() for k in ("idx", "old", "new"))
    need(idx.dtype == np.int64 and old.dtype == new.dtype == np.float32
         and idx.shape == old.shape == new.shape == (1788,), "released patch types/shapes")
    need(np.isfinite(old).all() and np.isfinite(new).all() and np.all(idx[1:] > idx[:-1]), "released finite/index order")
    dz = zipfile.ZipFile(io.BytesIO(z.read("assets/selected_delta.pt")))
    index_name = next(n for n in dz.namelist() if n.endswith("/data/0"))
    delta_name = next(n for n in dz.namelist() if n.endswith("/data/1"))
    need(idx.tobytes() == dz.read(index_name), "exact published index storage")
    delta_words = np.frombuffer(dz.read(delta_name), dtype="<u4")
    old_words, new_words = old.view(np.uint32), new.view(np.uint32)
    need(len(delta_words) == 1788, "published value storage")
    need(all(rn32(dyadic(int(a)) + dyadic(int(b))) == int(c)
         for a, b, c in zip(old_words, delta_words, new_words)), "exact-dyadic RN32 published addition")
    need(int(np.count_nonzero(old_words != new_words)) == 1788, "actual published changed words")
    release_audit = js("science/RELEASED_EDIT_AUDIT.json")
    need(all(release_audit["inventory"][n] == p for n, p in base.items()
         if n != "model.embed_tokens.weight"), "released edit scope")
    inverse = js("science/RELEASED_INVERSE.json")
    need(inverse["all_original_parameter_hashes_equal"] is True and inverse["subtract_delta_used"] is False,
         "runtime assignment-based full-state inverse evidence")
    comparisons = []
    for name, a, b in (("released-base", "released", "base"), ("rank1-base", "rank1", "base"),
                       ("released-rank1", "released", "rank1")):
        cells = dict(both_correct=0, fix=0, **{"break": 0}, both_wrong=0)
        for x, y in zip(original[a], original[b]):
            key = "both_correct" if x["correct"] and y["correct"] else (
                "fix" if x["correct"] else "break" if y["correct"] else "both_wrong")
            cells[key] += 1
        m = cells["fix"] + cells["break"]
        p = min(Fraction(1), Fraction(2 * sum(math.comb(m, i) for i in
                 range(min(cells["fix"], cells["break"]) + 1)), 2 ** m)) if m else Fraction(1)
        comparisons.append({"name": name, "cells": cells, "p": p})
    maximum = Fraction(0)
    for i, row in enumerate(sorted(comparisons, key=lambda r: (r["p"], r["name"]))):
        maximum = max(maximum, min(Fraction(1), (3 - i) * row["p"]))
        row.update(Holm_p=maximum, reject_at_0_05=maximum <= Fraction(1, 20))
    for row, recorded in zip(comparisons, result["comparisons"]):
        need(row["name"] == recorded["name"] and row["cells"] == recorded["cells"]
             and row["reject_at_0_05"] == recorded["reject_at_0.05"], "independent paired/Holm decisions")
        for key in ("p", "Holm_p"):
            p = row[key]
            need(str(p.numerator) == recorded[key]["numerator"] and str(p.denominator) == recorded[key]["denominator"],
                 "exact rational statistic")
            row[key] = {"numerator": str(p.numerator), "denominator": str(p.denominator), "decimal": float(p)}
    report = {"schema": "hepta.wsp.icl.artifact-audit.v1", "status": "ARTIFACT_COHERENCE_PASS",
              "original_archive": {"bytes": args.bytes, "sha256": args.sha256},
              "members_verified": len(manifest), "generation_records_verified": total_records,
              "candidate_checkpoints": 180, "optimizer_steps": 1800, "arm_metrics": arm_metrics,
              "comparisons": comparisons, "exact_dyadic_published_additions_verified": 1788,
              "rank1_changed_words": changed, "rank1_independent_stored_delta_L2": stored_norm,
              "CPU_numpy_merged_diagnostic_word_mismatches": merge_words,
              "rank1_numpy_diagnostic_is_not_a_model_replay": True,
              "full_inverse_scope": "Original runtime full-state hash evidence cross-bound; full 2GB base model not reloaded here",
              "native_provider_terminal_authentication": "Separate root collector prerequisite; not established by this archive alone",
              "runtime_cost": cost, "audit_CPU_seconds": time.process_time() - cpu,
              "audit_wall_seconds": time.monotonic() - started,
              "new_model_forward_calls": 0, "new_fit_calls": 0, "new_editor_API_calls": 0}
    output = Path(args.output)
    with output.open("x") as f:
        json.dump(report, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({"status": report["status"], "output": str(output), "records": total_records}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--bytes", type=int, required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--output", required=True)
    main(parser.parse_args())
