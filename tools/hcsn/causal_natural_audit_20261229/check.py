"""Independently replay byte metrics and check public receipts. Never load weights."""
import argparse
from bisect import bisect_right
from collections import Counter
from hashlib import sha1, sha256
from itertools import accumulate
import json
import math
from pathlib import Path
import subprocess

import numpy as np

ROOT = Path(__file__).resolve().parent
INPUTS = json.loads((ROOT / "inputs.json").read_bytes())
BOOK = "01b38ea4c710a84bc18d0bd41271a5a1a92b94e97b2812f4dece97d4a694725e"
SPLIT = {"train": list(range(1, 9)), "validation": [9, 10], "test": [11, 12]}
BATCH, LENGTH, STEPS, SEED = 8, 64, 100, 2911


def check(ok, what):
    if not ok:
        raise ValueError(what)


def blob(raw):
    return sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def read_chapters(raw):
    check(len(raw) == 174311 and sha256(raw).hexdigest() == BOOK, "wrong book edition")
    check(blob(raw) == INPUTS["public_book"]["blob"], "mirror Git blob")
    marks = [b"CHAPTER " + s + b"." for s in b"I II III IV V VI VII VIII IX X XI XII".split()]
    offsets, pos = [], 0
    for line in raw.splitlines(keepends=True):
        if line.rstrip(b" \t\r\n") in marks:
            check(line.rstrip(b" \t\r\n") == marks[len(offsets)], "chapter order")
            offsets.append(pos)
        elif line.startswith(b"*** END OF THE PROJECT GUTENBERG EBOOK "):
            offsets.append(pos)
            break
        pos += len(line)
    check(len(offsets) == 13, "chapter markers")
    chapters = {i: raw[a:b] for i, (a, b) in enumerate(zip(offsets, offsets[1:]), 1)}
    manifest = [dict(chapter=i, offset=offsets[i-1], end=offsets[i], bytes=len(c),
                     sha256=sha256(c).hexdigest()) for i, c in chapters.items()]
    return chapters, manifest


def replay_windows(chapters):
    # Independent flat-index mapping. Position j points at input byte j, target j+1.
    ends = list(accumulate(len(chapters[i]) - LENGTH for i in SPLIT["train"]))
    rng = np.random.Generator(np.random.PCG64(SEED + 100000))
    windows = []
    for _ in range(STEPS):
        for draw in rng.integers(ends[-1], size=BATCH).tolist():
            slot = bisect_right(ends, draw)
            windows.append((slot+1, draw - (ends[slot-1] if slot else 0)))
    positions = [(i, k) for i, j in windows for k in range(j, j+LENGTH)]
    updates = dict(rng="PCG64", seed=SEED+100000, possible_starts=ends[-1],
                   draws=len(windows), unique_starts=len(set(windows)), updates=len(positions),
                   unique_targets=len(set(positions)), repeats=len(positions)-len(set(positions)))
    return positions, updates


def bigram(chapters, positions, include_train=False):
    counts = Counter((chapters[c][k], chapters[c][k+1]) for c, k in positions)
    totals = Counter()
    for (x, y), v in counts.items():
        totals[x] += v
    score = {pair: math.log(10*totals[pair[0]]+256) - math.log(10*n+1)
             for pair, n in counts.items()}
    metrics = {}
    for name, group in SPLIT.items():
        if name == "train" and not include_train:
            continue
        losses, means, tails, by_chapter = [], [], [], []
        for i in group:
            raw = chapters[i]
            values = [score[x, y] if (x, y) in score else math.log(10*totals[x]+256)
                      for x, y in zip(raw, raw[1:])]
            by_chapter.append(math.fsum(values)/len(values))
            for j in range(0, len(values), LENGTH):
                part = values[j:j+LENGTH]
                if len(part) < LENGTH:
                    tails.append(len(part))
                means.append(math.fsum(part)/len(part))
            losses.extend(values)
        n = len(losses)
        check(n == LENGTH*(len(means)-len(tails))+sum(tails), name+" chunks")
        mean = math.fsum(losses)/n
        p = (len(means)-1)*.9
        sorted_means = sorted(means)
        p90 = sorted_means[int(p)]*(1-p%1)+sorted_means[math.ceil(p)]*(p%1)
        metrics[name] = dict(target_bytes=n, chunks=len(means), tail_target_bytes=tails,
            batch_calls=math.ceil((len(means)-len(tails))/BATCH)+len(tails),
            nll_nats_per_byte=mean, bits_per_byte=mean/math.log(2), chapter_nats=by_chapter,
            chunk_mean_nll_nats=math.fsum(means)/len(means), chunk_p90_nll_nats=p90,
            chunk_entropic_risk_nats=math.log(math.fsum(math.exp(2*x) for x in means)/len(means))/2)
    return metrics


def book_report(raw):
    c, manifest = read_chapters(raw)
    draws, replay = replay_windows(c)
    full = [(i, k) for i in SPLIT["train"] for k in range(len(c[i])-1)]
    replay["coverage"] = replay["unique_targets"]/len(full)
    return dict(sha256=BOOK, chapters=manifest, splits=SPLIT, sampling=replay,
        chapter_one_probe_sha256=sha256(c[1][:97]).hexdigest(),
        bigram_all=bigram(c, full, True), bigram_matched=bigram(c, draws),
        bigram_matched_unique=bigram(c, set(draws)))


def verify_public(raw, read_object, report):
    files, paths = {}, {}
    for item in INPUTS["inputs"]:
        name = item["name"]
        data = read_object(item)
        check(len(data) == item["size"] and blob(data) == item["blob"], name+" Git identity")
        files[name] = data
        paths[item["path"]] = name
    check(len(files) == len(paths) == 26, "expected 26 distinct inputs")
    def read(name):
        return json.loads(files[name + ".json"])

    def match(data, entry):
        return len(data) == entry["bytes"] and sha256(data).hexdigest() == entry["sha256"]

    groups, review = read("PUBLICATION_GROUPS"), read("PILOT_V2_INDEPENDENT_REVIEW")
    group_files = {groups["canonical_repository_directory"]+"/"+f["path"]: f
                   for group in groups["groups"] for f in group["files"]}
    common = paths.keys() & group_files.keys()
    check(len(common) == 23 and all(match(files[paths[p]], group_files[p]) for p in common), "group hashes")
    check(len(review["files"]) == 13, "pilot size")
    for k, entry in review["files"].items():
        check(match(files[k], entry), k+" review identity")
    check(len(review["source_checks"]) == 8, "reviewed sources")
    for path, entry in review["source_checks"].items():
        check(match(files[paths[path]], entry), "review source " + path)
    receipt, spec, agg = read("RUN_RECEIPT"), read("FROZEN_SPEC"), read("AGGREGATE")
    check(receipt["all_passed"] and len(receipt["source_identities"]) == 9, "source count")
    for path, entry in receipt["source_identities"].items():
        data = raw if path == "private_input/pg11.txt" else files[paths[path.removeprefix("science_repo/")]]
        check(match(data, entry), path)
    check([s["name"] for s in receipt["steps"]] == ["training", "prefix_graph", "reload_inference"], "steps")
    for step in receipt["steps"]:
        check(not step["timed_out"] and step["exit_code"] == 0, step["name"])
        for stream in ["stdout", "stderr"]:
            log = "logs/"+step["name"]+"."+stream+".log"
            check(sha256(files[log]).hexdigest() == step[stream+"_sha256"], log)
    check(agg == dict(read("AGGREGATE.partial"), completed=True), "partial vs final")
    check(agg["source"] == read("SOURCE_MANIFEST"), "source manifest")
    check(agg["source"]["chapters"] == report["chapters"] and agg["source"]["splits"] == SPLIT, "boundaries")
    check(BOOK == receipt["book_sha256"] == spec["book_sha256"] == agg["source"]["original_sha256"], "source")
    check(spec["configuration"] == receipt["configuration"], "frozen configuration")
    cfg = {k.replace("-", "_"): v for k, v in spec["configuration"].items()}
    check(agg["config"] == dict(cfg, source_sha256=BOOK), "actual configuration")
    check((cfg["batch"],cfg["length"],cfg["steps"],cfg["seeds"],cfg["beta"]) ==
          (BATCH,LENGTH,STEPS,str(SEED),2), "sampling config")
    revision = read("NATURAL_SOURCE_REVISION_V2")
    v1, v2 = revision["v1"], revision["v2"]
    check(v1["upstream_model_sha256"].encode() in files["PRE_RUN_PROTOCOL.md"]
          and not v1["execution_attempted"], "historical v1 pin")
    check(v2["upstream_model_git_blob"] == blob(files["model.py"]), "v2 model Git identity")
    check(v2["upstream_model_sha256"] == sha256(files["model.py"]).hexdigest(), "v2 model")
    check(v2["upstream_config_sha256"] == sha256(files["config.py"]).hexdigest(), "v2 config")
    for path, digest in v2["other_five_pilot_sources_unchanged"].items():
        check(sha256(files[path]).hexdigest() == digest, "v2 source " + path)
    check(v2["loader_sha256"] == sha256(files["text_models.py"]).hexdigest(), "loader")
    for file, digest in agg["frozen_hcsn_source_sha256"].items():
        check(digest == sha256(files[file]).hexdigest() and digest.encode() in files["text_models.py"], file)
    base = report["bigram_all"]
    check(review["split_target_counts"] == {k:v["target_bytes"] for k,v in base.items()}, "targets")
    for split in ("validation", "test"):
        ref = agg["baseline_bigram"][split]
        check(ref["train_smoothing"] == .1, "smoothing")
        for key in ("target_bytes", "bits_per_byte", "nll_nats_per_byte"):
            check(abs(base[split][key]-ref[key]) < 1e-12, key)

    logs = [json.loads(line) for line in files["logs/training.stdout.log"].splitlines()]
    check(len(logs)==7 and logs.pop()==dict(event="completed", runs=3, source_sha256=BOOK), "training logs")
    runs = {}
    for row, rev in zip(agg["runs"], review["runs"], strict=True):
        arm = row["arm"]
        check(row["seed"] == SEED and rev["arm"] == arm, arm)
        hist = row["validation_history"]
        check([h["step"] for h in hist] == [0,50,100], "steps")
        best = min(hist, key=lambda h:h["validation"]["nll_nats_per_byte"])
        check(row["selected_step"] == rev["selected_step"] == best["step"], "selection")
        for h in hist[1:]:
            event = logs.pop(0)
            del event["elapsed_seconds"]
            check(event == dict(arm=arm,seed=SEED,step=h["step"],event="validation",
                                nll=h["validation"]["nll_nats_per_byte"]), "validation stdout")
        for split, m in [("validation", h["validation"]) for h in hist]+[("test",row["test"])]:
            check(m["target_bytes"] == base[split]["target_bytes"] and m["chunks"] == base[split]["chunks"], split)
            check(abs(m["nll_nats_per_byte"]/math.log(2)-m["bits_per_byte"]) < 1e-12, "bits")
            check(m["state_reset"] == "each nonoverlapping chunk" and m["tail_chunks_in_risk_have_equal_weight"]
                  and m["risk_beta"] == 2 and m["chunk_mean_nll_nats"] <= m["chunk_entropic_risk_nats"], "risk")
        check(row["train_token_updates"] == report["sampling"]["updates"] == rev["training_target_updates"], "updates")
        for group in ["first_update_gradient","selected_parameter_change"]:
            norms = row[group]["squared_l2_by_group"]
            check(len(norms)==3 and all(0 < v < math.inf for v in norms.values()), group)
        check(len(row["generations"]) == 2 and all(
            sample["generated_bytes"] == cfg["generate_bytes"] == 64 and
            sample["full_vs_chunked_prompt_max_abs_logit_error"] <= 2e-4 and
            sample["recurrent_state_reused_for_every_generated_byte"]
            for sample in row["generations"]), "generation receipts")
        nll = row["test"]["nll_nats_per_byte"]
        check(nll == rev["test_nll_nats_per_byte"], "review test")
        runs[arm] = dict(parameters=row["parameters"], selected_step=best["step"],
            validation_nll=best["validation"]["nll_nats_per_byte"], test_nll=nll,
            test_risk=row["test"]["chunk_entropic_risk_nats"], checkpoint_sha256=row["checkpoint_sha256"],
            test_minus_bigram=nll-base["test"]["nll_nats_per_byte"],
            test_minus_matched=nll-report["bigram_matched"]["test"]["nll_nats_per_byte"])
    check(list(runs) == cfg["arms"].split(",") and not logs, "arm order")
    graph, inference = read("PREFIX_GRAPH"), read("INFERENCE_PUBLIC")
    check(graph == json.loads(files["logs/prefix_graph.stdout.log"]) and graph["passed"], "prefix graph")
    check(graph["checkpoint_sha256"] == inference["checkpoint_sha256"] == runs["hcsn_mean"]["checkpoint_sha256"],
          "checkpoint linkage")
    check(inference["sample_seed"] == spec["post_training"]["reload_seed"] and
          inference["prompt"] == spec["post_training"]["reload_prompt"], "reload spec")
    check(graph["raw_train_byte_probe_sha256"] == report["chapter_one_probe_sha256"], "probe")
    check(graph["prefix_bytes"] == graph["suffix_target_bytes"] == 48 and not graph["state_detached"], "suffix")
    gradients = graph["actual_initial_state_gradient_squared_l2"]
    check(len(gradients)==4 and all(0 < v < math.inf for v in gradients) and graph["all_derivatives_finite"], "gradient")
    check(inference["generated_bytes"] == spec["post_training"]["reload_new_bytes"] and
          inference["loaded_with_weights_only"] and inference["recurrent_state_reused_for_every_generated_byte"], "reload")
    return dict(commit=INPUTS["commit"], git_blobs=len(files), publication_checks=len(common),
                pilot_files=len(review["files"]), sources_including_book=len(receipt["source_identities"]),
                log_streams=6, pilot_numpy=agg["environment"]["numpy"], runs=runs,
                independent_neural_forward=False, independent_bigram_replay=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book", required=True, type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--repo", type=Path, help="local Git clone containing pinned public commit")
    source.add_argument("--cache", type=Path, help="offline JSON object of public UTF-8 files by name")
    parser.add_argument("--emit", action="store_true", help="print a new full report instead of comparing")
    args = parser.parse_args()
    raw = args.book.read_bytes()
    actual = {"replay":book_report(raw)}
    if args.repo or args.cache:
        if args.repo:
            def get(item):
                return subprocess.check_output(["git","-C",str(args.repo),"cat-file","blob",
                                                 INPUTS["commit"]+":"+item["path"]])
        else:
            cache = json.loads(args.cache.read_bytes())
            def get(item):
                return cache[item["name"]].encode("utf-8")
        actual["public"] = verify_public(raw, get, actual["replay"])
    if args.emit:
        check("public" in actual, "full replay requires a source")
        print(json.dumps(actual, indent=2, allow_nan=False))
    else:
        expected = json.loads((ROOT/"audit.json").read_bytes())
        def compare(a,b,key):
            if isinstance(a,dict):
                check(a.keys()==b.keys(),key)
                for k in a:
                    compare(a[k],b[k],key+"."+k)
            elif isinstance(a,list):
                check(len(a)==len(b),key)
                for i, value in enumerate(a):
                    compare(value,b[i],key+"."+str(i))
            elif isinstance(a,float):
                check(abs(a-b)<1e-12,key)
            else:
                check(a==b,key)
        for key in actual:
            compare(actual[key],expected[key],key)
        print("Verified", ", ".join(actual))

if __name__ == "__main__":
    main()
