"""Read pinned research objects and independently recompute retained arithmetic.

No model selection, audit generation, repository checkout or external mutation.
Raw downloads, if a local blob is absent, are verified against its Git tree OID.
"""
import argparse
from collections import defaultdict
from fractions import Fraction as F
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import urllib.parse
import urllib.request

RSI = "f46cd6015255cde27bed9e180dd14b46dc6f1b09"
NUMERICS = "b98332e42a15986c576b7adbdaf6bd53a10c4d65"
BIO = "0ca91ec289ab7440ec02099547adbe69af352c4e"


class Objects:
    def __init__(self, repository):
        self.repository = str(repository)
        self.sources, self.cache = {}, {}

    def read(self, commit, path):
        key = commit+":"+path
        if key in self.cache:
            return self.cache[key]
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1")
        listed = subprocess.check_output(["git", "ls-tree", commit, "--", path],
            cwd=self.repository, env=env).decode().strip()
        fields = listed.split(maxsplit=3)
        if len(fields) != 4 or fields[1] != "blob" or fields[3] != path:
            raise ValueError("pinned Git tree lacks the requested blob: "+key)
        expected = fields[2]
        proc = subprocess.run(["git", "cat-file", "blob", expected], cwd=self.repository,
            env=env, capture_output=True)
        source = "local Git object"
        if proc.returncode:
            url = ("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"
                   +commit+"/"+urllib.parse.quote(path, safe="/"))
            with urllib.request.urlopen(url, timeout=30) as stream:
                raw = stream.read()
            source = "pinned raw URL verified against local tree"
        else:
            raw = proc.stdout
        observed = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        if observed != expected:
            raise ValueError("download does not match the pinned Git object: "+key)
        self.sources[key] = dict(git_blob=expected, sha256=hashlib.sha256(raw).hexdigest(),
                                bytes=len(raw), retrieval=source)
        self.cache[key] = raw
        return raw

    def json(self, commit, path):
        return json.loads(self.read(commit, path))


def retained_arithmetic(objects):
    historical = objects.json(RSI, "qualification/cell-rsi-evaluation/evidence/EVOLVE1_EXACT_SUMMARY.json")
    gains, losses = [], []
    for row in historical["blocks"]:
        for j in (0, 2):
            gains.append(F(str(row["gain"][j+1]))-F(str(row["gain"][j])))
            losses.append(F(str(row["retention_loss"][j+1]))-F(str(row["retention_loss"][j])))
    gain, loss = sum(gains)/len(gains), sum(losses)/len(losses)
    assert gain == F(-85, 1536) and loss == F(-103, 1536)
    assert gain-2*loss == F(121, 1536) and gain/loss == F(85, 103)
    cloud = objects.json(RSI, "qualification/cell-rsi-evaluation/evidence/cloud/kaggle_verified/DERIVED_ANALYSIS.json")
    savings = sum(r["saved_dense_mac"] for r in cloud["paired_confirmation"])
    cost = cloud["net_dense_mac_accounting"]["evolution_search_dense_mac_in_source_scope"]
    assert savings == 718744 and cost == 82173168 and savings-cost == -81454424
    assert all(r["mse_delta"] == 0 for r in cloud["paired_confirmation"])
    assert cloud["labels"]["ordinary_same_proposals_same_costs_same_losses"]
    summary = objects.json(BIO, "qualification/cell-credit-assignment/evidence/local_run_01/SUMMARY.json")
    assert len(summary["cases"]) == 36
    radius = math.sqrt(2*math.log(36/.05)/8192)
    grouped = defaultdict(lambda: dict(rows=0, child=0, reference=0, monolithic=0, positive=0,
                                      min_lower=1.0, max_lower=-1.0))
    for case in summary["cases"]:
        arms, formal = case["arms"], case["formal_contrast"]
        a = arms["shared_context"]["successes"]
        b = arms["symmetrized_positional"]["successes"]
        m = arms["monolithic_context"]["successes"]
        assert arms["shared_context"]["rows"] == 8192
        assert case["shared_monolithic_action_mismatches"] == 0 and a == m
        assert formal["paired_sum"] == a-b
        lower = F(a-b, 8192).__float__()-radius
        assert abs(formal["simultaneous_lower_bound"]-lower) < 1e-14
        assert formal["positive_lower_bound"] == (lower > 0)
        group = grouped[case["environment"]]
        group["rows"] += 8192
        group["child"] += a
        group["reference"] += b
        group["monolithic"] += m
        group["positive"] += lower > 0
        group["min_lower"] = min(group["min_lower"], lower)
        group["max_lower"] = max(group["max_lower"], lower)
    assert grouped["context_reversal"]["positive"] == 12
    assert grouped["aligned"]["positive"] == grouped["hidden"]["positive"] == 0
    log = objects.read(BIO, "qualification/cell-role-identifiability/cells_numerics_tests.log").decode()
    assert "Ran 25 tests" in log and "\nOK" in log
    return dict(historical=dict(outer_lineages=len(historical["blocks"]), gain=str(gain),
        retention_loss=str(loss), lambda_two=str(gain-2*loss), zero_crossing=str(gain/loss),
        qualification=historical["qualification"]["status"]),
        old_kaggle=dict(cases=len(cloud["paired_confirmation"]), all_mse_differences_zero=True,
            saved_mac=savings, search_mac=cost, net_mac=savings-cost),
        candidate_credit=dict(conditions=36, radius=radius, groups=dict(grouped),
            confirmed_row_count=8192*36, shared_monolithic_different_actions=0,
            raw_archive_rows_independently_replayed=False),
        retained_numerics_log=dict(tests=25, outcome="OK", rerun_in_this_review=False))


def norm_boundary(objects):
    import numpy as np
    path = "scripts/hepta_pred1/models.py"
    raw = objects.read(NUMERICS, path)
    namespace = {"__name__": "read_only_pinned_model"}
    exec(compile(raw, NUMERICS+":"+path, "exec"), namespace)
    model = namespace["Model"]("single_step", 2, 1, 2, 2, 0)
    for value in model.params.values():
        value.fill(0)
    model.params["by"][:] = [700.0, 0.0]
    x, action, allowed = np.zeros((1, 2, 2)), np.zeros((1, 1)), [[True, False]]
    loss, gradients = model.loss_and_grads(x, action, allowed)
    naive = float(np.sqrt(sum(np.sum(v**2) for v in gradients.values())))
    robust = math.hypot(*(float(x) for v in gradients.values() for x in v.flat))
    before = {k: v.copy() for k, v in model.params.items()}
    model.fit_step(x, action, allowed)
    changed = any(np.any(before[k] != v) for k, v in model.params.items())
    assert loss > 0 and robust > 0 and naive == 0 and model.steps == 0 and not changed
    return dict(source=NUMERICS+":"+path, numpy=np.__version__, loss=loss,
        bias_gradient=gradients["by"].tolist(), naive_norm=naive, hypot_norm=robust,
        optimizer_steps=model.steps, any_weight_changed=changed,
        scope="new extreme-tail numeric counterexample; not measured practical task harm")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    objects = Objects(args.repository)
    result = dict(pinned_heads=dict(rsi=RSI, numerics=NUMERICS, biomimetic=BIO),
        retained_arithmetic=retained_arithmetic(objects), new_norm_boundary=norm_boundary(objects))
    result["read_sources"] = objects.sources
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(passed=True, sources=len(objects.sources), output=str(args.output)), sort_keys=True))


if __name__ == "__main__":
    main()
