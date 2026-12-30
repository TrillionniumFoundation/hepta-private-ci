"""Re-score saved public generations without loading a model or importing Torch.

The normalizer follows the fixed upstream common.py (MIT; see upstream/LICENSE).
Data literals and input Git blob identities are checked before using them.
This is a post-result audit, not another scientific/model evaluation.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import random
import re
import unicodedata


HERE = Path(__file__).resolve().parent


def normalize(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.strip().lower().split("\n")[0].strip()
    text = re.sub(r"[\.\,\;\:\!\?\"“”‘’]+$", "", text).strip()
    return text.strip("'\"")


def original_score(generation, answers):
    value = normalize(generation)
    return bool(value) and any(value == normalize(a)
        or value.startswith(normalize(a) + " ")
        or value.startswith(normalize(a) + ",") for a in answers)


def read_checked(relative, entries):
    raw = (HERE / "upstream" / relative).read_bytes()
    item = entries[relative]
    blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if len(raw) != item["size_bytes"] or blob != item["git_blob_sha1"]:
        raise ValueError("Upstream Git blob mismatch: " + relative)
    return raw


def audit(result_path):
    result_bytes = result_path.read_bytes()
    result = json.loads(result_bytes)
    protocol = result["protocol"]
    manifest = json.loads((HERE / "source_manifest_corrected_v2.json").read_text())
    entries = {x["path"]: x for x in manifest["files"]}
    source = read_checked("wsp/tasks.py", entries).decode()
    read_checked("wsp/common.py", entries)
    published = json.loads(read_checked("results/v2/capital_fable_s2.json", entries))
    if protocol["task"] != "capital":
        raise ValueError("This fixed audit supports only the predeclared capital task")
    nodes = [n for n in ast.parse(source).body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == "CAPITAL" for t in n.targets)]
    if len(nodes) != 1:
        raise ValueError("Unexpected data source shape")
    literal = ast.literal_eval(nodes[0].value)
    items, seen = [], set()
    for x, ys in literal:
        if x.lower() not in seen:
            seen.add(x.lower())
            items.append((x, list(ys)))
    random.Random(protocol["split_seed"]).shuffle(items)
    n_train, n_dev = protocol["n_demo"], protocol["n_dev"]
    train, dev, test = items[:n_train], items[n_train:n_train+n_dev], items[n_train+n_dev:]
    dataset_hash = hashlib.sha256(json.dumps([train, dev, test], ensure_ascii=False,
                              separators=(",", ":")).encode()).hexdigest()
    if dataset_hash != result["dataset_sha256"] or len(test) != protocol["n_test"]:
        raise ValueError("Frozen dataset mismatch")
    order_matches = [(x, ys) for x, ys in test] == [
        (e["x"], e["gold"]) for e in published["examples"]]
    if not order_matches:
        raise ValueError("Published example order mismatch")
    actual = {"schema": "hepta.wsp.actual_output_independent_audit.v1",
              "new_model_forward_calls": 0,
              "kind": "deterministic_post_result_scoring_audit",
              "dataset_sha256": dataset_hash,
              "dataset_order_matches_published": order_matches,
              "conditions": {}}
    scores = {}
    for name, condition in result["conditions"].items():
        raw = condition["raw_generations"]
        if len(raw) != len(test):
            raise ValueError("Generation count mismatch")
        original = [original_score(g, ys) for g, (_, ys) in zip(raw, test)]
        strict = [normalize(g) in {normalize(y) for y in ys} for g, (_, ys) in zip(raw, test)]
        if original != condition["correct"] or strict != condition["strict_correct"]:
            raise ValueError("Saved scoring flags mismatch: " + name)
        if [normalize(g) for g in raw] != condition["generations"]:
            raise ValueError("Saved normalization mismatch: " + name)
        scores[name] = strict
        actual["conditions"][name] = {
            "n": len(test), "original_correct": sum(original), "strict_correct": sum(strict),
            "prefix_only_examples": [{"input": x, "gold": ys, "raw_generation": g}
                for g, (x, ys), o, s in zip(raw, test, original, strict) if o and not s]}
    conditions = result["conditions"]
    mapping = {"base_zero_shot": "zs_base", "base_16_shot": "icl_base", "author_delta": "zs_edited"}
    actual["published_normalized_generation_agreement"] = {
        name: sum(normalize(g) == e[field] for g, e in zip(conditions[name]["raw_generations"], published["examples"]))
        for name, field in mapping.items()}
    base = conditions["base_zero_shot"]["raw_generations"]
    actual["random_raw_generation_agreement_with_base"] = {
        name: sum(g == b for g, b in zip(conditions[name]["raw_generations"], base))
        for name in ("random_42", "random_137", "random_271")}
    actual["strict_regressions_vs_base"] = [
        {"input": x, "gold": ys, "base": b, "edited": e}
        for (x, ys), b, e, bc, ec in zip(test, base, conditions["author_delta"]["raw_generations"],
                                       scores["base_zero_shot"], scores["author_delta"])
        if bc and not ec]
    prior = json.loads((HERE / "ACTUAL_OUTPUT_AUDIT_V2.json").read_text())
    if actual != prior:
        raise ValueError("Independent audit does not reproduce the retained audit")
    return {"schema": "hepta.wsp.saved_score_audit_reproduction.v1",
            "status": "passed", "new_model_forward_calls": 0, "torch_imported": False,
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "input_sha256": hashlib.sha256(result_bytes).hexdigest(),
            "prior_audit_sha256": hashlib.sha256((HERE / "ACTUAL_OUTPUT_AUDIT_V2.json").read_bytes()).hexdigest(),
            "all_798_original_and_strict_flags_match": True,
            "prior_audit_matches": True, "audit": actual}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, default=HERE / "raw_v2/pilot_result.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError("Preserve prior audit files; choose a fresh output")
    report = audit(args.result)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": report["status"], "prior_audit_matches": True,
                      "new_model_forward_calls": 0}))
