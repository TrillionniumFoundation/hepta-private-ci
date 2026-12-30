"""Check all revised reports and the independent zero-evidence routing wrapper."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

from audit import (HERE, PRE, check, digest, panel, compact, by_length, decisions,
                   read_validation, drive, MODEL)
from margins import certificate, score_floor
from zero_gate import (TIERS, NAMES, COMPILE_SHA, RUN_SHA, protect, classify, checkpoint)


def blocked(*_):
    raise ValueError("zero-only input reached a backend")


def exhaustive(tier):
    # Exact zeros of every valid length and every pair of possible model outputs.
    zero = [np.zeros((n, 7), float) for n in range(1, 513)]
    y = classify(tier, zero, blocked)
    check(y["zero_count"] == 512 and not y["model_called"] and y["hia_calls"] == 0
          and y["authority"] == "DENY_ALL" and not y["executed"]
          and y["parent"] == y["both"] == [-1]*512, "all-zero lengths")
    # The gate must not use a small-positive threshold, and must see the last token.
    active = np.zeros((512, 7))
    active[-1, 6] = np.nextafter(0., 1.)
    cases = 0
    for pair in itertools.product(range(-1, 7), repeat=2):
        a = np.repeat(np.array(pair)[:, None], 513, axis=1)
        b = protect(tier, [*zero, active], a)
        check((b[:, :-1] == -1).all() and (b[:, -1] == pair).all(), "decision mask")
        check((a == np.array(pair)[:, None]).all(), "changed input decisions")
        cases += 512
    def identity(name, rows):
        check(name == tier and len(rows) == 2, "mixed input preserved")
        return np.array([[1, 2], [3, 4]]), 0
    mixed = classify(tier, [zero[0], active], identity)
    check(mixed["parent"] == [-1, 2] and mixed["both"] == [-1, 4]
          and mixed["model_called"], "mixed routing")
    return {"zero_lengths": 512, "exact_zero_backend_calls": 0, "paired_outputs": cases,
            "zero_acceptances": 0, "nonzero_controls": 65}


def check_invalid():
    cases = [
        lambda: classify("1B", []),
        lambda: classify("unknown", [np.zeros((1, 7))]),
        lambda: classify("1B", [np.zeros((1, 8))]),
        lambda: classify("1B", [np.zeros((513, 7))]),
        lambda: classify("1B", [np.full((1, 7), np.nan)]),
        lambda: classify("1B", [np.full((1, 7), np.inf)]),
        lambda: classify("1B", [np.full((1, 7), -1)]),
        lambda: classify("1B", [np.full((1, 7), 17)]),
        lambda: classify("1B", [np.zeros((1, 7), bool)]),
        lambda: classify("1B", [np.ones((1, 7))]),
        lambda: protect("1B", [np.zeros((1, 7))], np.ones((1, 2), int)),
        lambda: protect("1B", [np.zeros((1, 7))], np.full((2, 1), 7)),
    ]
    for fn in cases:
        try:
            fn()
        except ValueError:
            continue
        raise ValueError("invalid gate case accepted")
    return len(cases)


def smoke_run(repo, raw):
    # The pinned source loader binds its import directory. Build once in a clean
    # process to keep the online checkpoint reader independent from the writer.
    command = """
from pathlib import Path
from tempfile import TemporaryDirectory
from tier_intent.compile import materialize, sources
import sys
with TemporaryDirectory(dir=Path(sys.argv[2]).parent) as folder:
    p, store = sources(Path(sys.argv[1]), Path(folder))
    materialize(p, store, 'smoke', Path(sys.argv[2]))
"""
    with TemporaryDirectory(dir=HERE) as temp:
        path = Path(temp)/"smoke"
        subprocess.run([sys.executable, "-B", "-c", command, str(repo), str(path)],
                       cwd=HERE.parent, check=True)
        before = []
        model = checkpoint(repo, path)
        def observed(tier, evidence):
            pred, calls = model(tier, evidence)
            before.append(pred)
            return pred, calls
        got = classify("smoke", raw, observed)
        check(got["hia_calls"] == 3326400 and got["zero_count"] == 3 and len(before) == 1,
              "real smoke checkpoint")
        return before[0], np.array([got["parent"], got["both"]], dtype="i1")


def compare(tier, pool, flags, baseline, raw, zero, smoke, evidence):
    name = NAMES[tier]+".json"
    new_file, old_file = TIERS/name, TIERS/"initial"/name
    new, old = [json.loads(p.read_bytes()) for p in (new_file, old_file)]
    check(new["preset"] == old["preset"] == tier and new["code"]["run.py"] == RUN_SHA and
          old["code"]["run.py"] == PRE["run_sha256"] and new["code"]["compile.py"] == COMPILE_SHA,
          "report lineage")
    check(new["model"] == old["model"] and new["forward"]["verified"] == new["model"]["tensors"]
          and new["authority"] == "DENY_ALL" and not new["trained"] and new["words"] == 6414,
          "parameter identity")
    if tier == "smoke":
        before, after = smoke
        check(new["forward"]["all_outputs"] == evidence["audit"]["corrected"]["output_sha256"],
              "smoke seven-head digest differs")
    else:
        # For large tiers compare complete decision vectors by their archived digests.
        # A mismatch would invalidate this reconstruction. No large tensor is rebuilt.
        before = baseline
        after = protect(tier, raw, baseline)
    check((after[:, zero] == -1).all() and np.array_equal(after[:, ~zero], before[:, ~zero]),
          "gate altered a nonempty case")
    known = certificate(pool, flags, new["maximum_pooled_delta"])
    for j, part in enumerate(("parent", "both")):
        d = new["results"]["dense"][part]
        check(digest(before[j].tobytes()) == d["hash"] and
              digest(baseline[j].tobytes()) == new["results"]["compact"][part]["hash"],
              "recorded vector mismatch")
        known[part].update(unchanged_decisions_vs_first=d["hash"] == old["results"]["dense"][part]["hash"],
                           changed_by_gate=int(np.sum(before[j] != after[j])),
                           all_zero_abstain=int(np.sum(after[j, zero] == -1)),
                           nonzero_changed=int(np.sum(after[j, ~zero] != before[j, ~zero])),
                           gated_sha256=digest(after[j].tobytes()))
    # Actual three zero-drive utterances through the deferred wrapper, all tiers.
    only = classify(tier, [row for row, empty in zip(raw, zero) if empty], blocked)
    check(only["parent"] == only["both"] == [-1]*3 and not only["model_called"], "real zero bypass")
    return dict(heads=known, evidence="fresh smoke checkpoint" if tier == "smoke" else "decision digest match",
                first_sha256=digest(old_file.read_bytes()), revised_sha256=digest(new_file.read_bytes()),
                unchanged_model=True, tensor_outputs_changed=new["forward"]["all_outputs"] != old["forward"]["all_outputs"],
                maximum_token_delta=new["maximum_token_delta"], maximum_pooled_delta=new["maximum_pooled_delta"],
                initial_pool_radius_change=new["maximum_pooled_delta"]-old["maximum_pooled_delta"],
                synthetic=exhaustive(tier))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("data", type=Path)
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    ev = json.loads((HERE/"RESULTS.json").read_bytes())
    x, groups, labels, flags = panel(args.data)
    pool, _ = by_length(compact(x, groups, "repaired"), groups)
    base = decisions(pool, flags)
    raw = [drive(text, MODEL) for text, _ in read_validation(args.data)]
    zero = np.array([not np.any(z) for z in raw])
    check(np.sum(zero) == 3 and (base[:, zero] == -1).all(), "zero set")
    fresh = smoke_run(args.repo.resolve(), raw)
    reports = {t: compare(t, pool, flags, base, raw, zero, fresh, ev) for t in NAMES}
    out = dict(source={f: digest((HERE/f).read_bytes()) for f in
                       ("audit.py", "margins.py", "zero_gate.py", "check_gate.py", "RESULTS.json")},
               tiers=reports, invalid_rejected=check_invalid(), improvement_floor=score_floor(pool, flags, labels, base, zero))
    text = json.dumps(out, sort_keys=True, allow_nan=False, indent=2)+"\n"
    if args.save:
        with args.save.open("x") as f:
            f.write(text)
    else:
        check((HERE/"GATE.json").read_text() == text, "gate replay")
    print("Verified four corrected reports, smoke checkpoint, all valid zero lengths and decision pairs.")


if __name__ == "__main__":
    main()
