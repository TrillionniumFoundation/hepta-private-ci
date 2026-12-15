"""Score pilot outputs with the authors' grader, compare with their per-problem results, project full-run cost.

    python src/grade.py                 # every out/*.jsonl (never out/smoke/; thinking-off only once registered)
    python src/grade.py --selftest      # grade the authors' own released first samples; must match their marks

Grading is the authors' mathqa.extract (last \\boxed{}) and mathqa.is_correct (math-verify), unchanged.
Shorter caps are scored by grading the text up to that many tokens, which is what a run with that max_tokens would
have produced only up to sampling noise; it is a diagnostic, not a substitute for running at that cap.
"""
import glob
import gzip
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "third_party", "lm_understand_logs"))
import mathqa as Q  # noqa: E402

COMMIT = "4d09ba6d6a7e891dd8063974dfe81b3d78e3494f"
# authors' mean tokens per MATH-500 answer (eval/<run>/merged.json), for projecting the full 500 x 4 run
AUTHOR_MEAN_TOKENS = {"think35__base": 30868.4, "think35__edited": 22037.1}


def authors(run):
    rows = [r for f in sorted(glob.glob(os.path.join(ROOT, "data", "authors", f"{run}_math500_*.json")))
            for r in json.load(open(f))]
    return {r["id"]: sum(r["correct"]) / len(r["correct"]) for r in rows}


def correct(text, gold):
    return bool(Q.is_correct(Q.extract(text)[0], gold))


def selftest():
    """The authors released the full text of each problem's first sample; our grading must reproduce their marks."""
    n = agree = 0
    for run in ("unedited", "p50c"):
        marks = {}
        for f in glob.glob(os.path.join(ROOT, "data", "authors", f"{run}_math500_*.json")):
            marks.update({r["id"]: r["correct"][0] for r in json.load(open(f))})
        for i in range(10):
            url = (f"https://raw.githubusercontent.com/RikiyaT/lm_understand-logs/{COMMIT}/exp8_math/eval/{run}/"
                   f"parts/math500_s{i}of10/math500_first_samples.jsonl.gz")
            for line in gzip.decompress(urllib.request.urlopen(url).read()).decode().splitlines():
                r = json.loads(line)
                n += 1
                agree += int(correct(r["text"], r["answer"])) == marks[r["id"]]
    print(f"selftest: {agree} of {n} first samples graded as the authors graded them")
    return agree == n


def main():
    for path in sorted(glob.glob(os.path.join(ROOT, "out", "*.jsonl"))):
        cond = os.path.basename(path)[:-6]
        if cond.startswith("nothink") and not os.path.exists(os.path.join(ROOT, "data", "registration.txt")):
            print(f"{cond}: not scored; thinking-off results stay unseen until data/registration.txt records the "
                  "OSF registration")
            continue
        rows = [json.loads(line) for line in open(path)]
        tm = json.load(open(path.replace(".jsonl", ".timing.json")))
        acc = sum(correct(r["text"], r["answer"]) for r in rows) / len(rows)
        cut = sum(r["finish_reason"] == "length" for r in rows) / len(rows)
        caps = {}
        for c in ("4096", "8192", "16384"):
            ok = sum(correct(r["text"][:r["prefix_chars"][c]] if c in r["prefix_chars"] else r["text"], r["answer"])
                     for r in rows)
            caps[c] = round(ok / len(rows), 3)
        line = {"condition": cond, "n": len(rows), "acc": round(acc, 3), "cut_share": round(cut, 3),
                "mean_tokens": round(sum(r["n_tokens"] for r in rows) / len(rows)), "acc_at_cap": caps,
                "tok_per_s": tm["tokens_per_second"], "gpu": tm["gpu"]}
        run = {"base": "unedited", "edited": "p50c"}.get(cond.split("__")[1].split("-")[0])
        if run and cond.startswith("think35"):
            a = authors(run)
            line["authors_acc_same_ids"] = round(sum(a[r["id"]] for r in rows) / len(rows), 3)
        mt = AUTHOR_MEAN_TOKENS.get(cond, line["mean_tokens"])
        line["full_run_gpu_hours_est"] = round(500 * 4 * mt / tm["tokens_per_second"] / 3600, 1)
        print(json.dumps(line))


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    main()
