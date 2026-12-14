"""Export frozen V10 numerical scenarios after exact archival replay gates.

Run on the host holding authorized source data. Raw media, prompts, filenames
and actor identifiers are excluded. Alternative-action computation is offline.
"""

import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time

import numpy as np


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assert_same(got, expected, label="replay"):
    """Integer counts/paths are exact; floats use registered fixed bounds."""
    if isinstance(expected, dict):
        for key, value in expected.items():
            assert_same(got[key], value, label + "/" + key)
    elif isinstance(expected, list):
        if len(got) != len(expected):
            raise AssertionError(label + ": length mismatch")
        for index, value in enumerate(expected):
            assert_same(got[index], value, label + "/" + str(index))
    elif isinstance(expected, float):
        if not np.isclose(got, expected, atol=1e-11, rtol=1e-11):
            raise AssertionError(f"{label}: {got!r} != {expected!r}")
    elif got != expected:
        raise AssertionError(f"{label}: {got!r} != {expected!r}")


def import_pinned(root, expected):
    for record in expected["source_files"]:
        if sha(root / record["path"]) != record["sha256"]:
            raise AssertionError("pinned source mismatch: " + record["path"])
    for relative in ("v9", "v10/joint", "v10/joint/dynamic"):
        sys.path.insert(0, str(root / relative))
    return tuple(importlib.import_module(name) for name in ("bellman", "symmetry", "spend"))


def matched_pairs(actors, seed):
    rng = np.random.default_rng(seed)
    groups = []
    for actor in np.unique(actors):
        indexes = np.flatnonzero(actors == actor)
        if len(indexes) % 2:
            raise ValueError("even actor group size required")
        groups.append(rng.permutation(indexes).reshape(-1, 2))
    np.testing.assert_array_equal(np.sort(np.vstack(groups).ravel()), np.arange(len(actors)))
    return groups


def visible_cache(b, p, prep, memory, words, audio, video):
    """Reveal each late block only for its selected active-request mask."""
    z, _, _ = b.observe(prep, words, audio[:, :4], video[:, :1], 0)
    h, ad = b.advance(p, "event", 0, np.zeros((2, 32)), np.zeros((2, 32)), z)
    z, _, summary = b.observe(prep, words, audio[:, :12], video[:, :3], 1)
    h, ad = b.advance(p, "event", 1, h, ad, z)
    values, early = b.forecast(memory, h, summary)
    late = np.zeros((4, 2, 4, 5))
    for mask in (1, 2, 3):
        active = np.array([j for j in range(2) if mask & (1 << j)])
        z, _, summary = b.observe(prep, words[active], audio[active], video[active], 2)
        future, _ = b.advance(p, "event", 2, h[active], ad[active], z)
        observation = np.c_[future / 32 ** .5, summary]
        for index, request in enumerate(active):
            for first in range(4):
                late[mask, request, first] = (
                    observation[index] @ p["conditional"][first] + p["intercept"][first]
                )
    return values, early, late


def choose_from_cache(early, late, first, menu, path_last):
    """No terminal loss or outcome label is accepted by this chooser."""
    mask = int(first[0] != 0) + 2 * int(first[1] != 0)
    benefits = np.zeros((2, 5))
    for request in np.flatnonzero(first):
        benefits[request] = late[mask, request, first[request] - 1]
    score = (early[0, menu[:, 0]] + benefits[0, path_last[menu[:, 0]]]
             + early[1, menu[:, 1]] + benefits[1, path_last[menu[:, 1]]])
    return menu[int(score.argmax())]


def fresh_stats():
    return dict(calls=np.zeros((2, 17), dtype=np.int64), first=0, last=0,
                paired=0, better=0, worse=0, premium=0., gain=0., predicted=0,
                max_error=0.)


def replay_case(b, s, p, prep, memory, data, forecast, early, late, loss, stage, targets,
                strict, order, stats):
    executed = {}
    for adaptive in ([True, False] if order % 2 else [False, True]):
        executed[adaptive] = b.deliver(p, prep, memory, *data, adaptive, strict)
    actual, unpriced, paths_list = [], [], []
    for method, adaptive in enumerate((True, False)):
        out, paths, mac, details = executed[adaptive]
        first, menu, reserved, _, _ = b.solve(forecast, adaptive, strict)
        cached_paths = choose_from_cache(early, late, first, menu, b.B)
        np.testing.assert_array_equal(cached_paths, paths)
        np.testing.assert_array_equal(mac, b.INITIAL + b.INCREMENT[paths])
        assert reserved == details["reserved"]
        error = b.g.errors(out, targets, prep["variance"], True)[0]
        expected = stage[np.arange(2)[:, None], s.AGE[paths], np.arange(4)]
        stats["max_error"] = max(stats["max_error"], float(abs(error - expected).max()))
        assert stats["max_error"] < 1e-10
        quality = np.exp(-error)
        raw = 1 - .15 * quality.sum(1) - .4 * quality.prod(1)
        paid = raw + s.PRICE * (mac - b.INITIAL)
        np.testing.assert_allclose(paid, loss[np.arange(2), paths], atol=1e-10, rtol=0.)
        actual.append(float(np.exp(s.ETA * paid).mean()))
        unpriced.append(float(np.exp(s.ETA * raw).mean()))
        stats["calls"][method] += np.bincount(paths, minlength=17)
        paths_list.append(paths)
    candidate, baseline = executed[True], executed[False]
    if strict:
        assert candidate[2].sum() == baseline[2].sum()
    assert candidate[3]["reserved"] == baseline[3]["reserved"]
    changed = int(np.sum(b.A[candidate[1]] != b.A[baseline[1]]))
    stats["first"] += changed
    stats["last"] += int(np.sum(b.B[candidate[1]] != b.B[baseline[1]]))
    stats["premium"] += candidate[3]["premium"]
    stats["gain"] += candidate[3]["choice_gain"]
    stats["predicted"] += int(candidate[3]["choice_gain"] > 5e-14)
    if changed:
        stats["paired"] += 1
        stats["better"] += int(actual[0] < actual[1] - 1e-12)
        stats["worse"] += int(actual[0] > actual[1] + 1e-12)
    else:
        np.testing.assert_array_equal(candidate[1], baseline[1])
    return [*actual, *unpriced], paths_list, candidate[3]["reserved"]


def summarize(b, s, stats, matrix):
    count = stats["calls"]
    n = int(count[0].sum())
    mac = count @ (b.INITIAL + b.INCREMENT)
    return dict(n=n, counts=count.tolist(), total_mac=mac.tolist(), mean_mac=(mac / n).tolist(),
                changed_first=stats["first"], changed_last=stats["last"], changed_pairs=stats["paired"],
                better=stats["better"], worse=stats["worse"],
                continuation_premium=stats["premium"] / (n // 2), first_gain=stats["gain"] / (n // 2),
                predicted_switches=stats["predicted"], ce=(np.log(matrix.mean((0, 1))) / s.ETA).tolist(),
                by_pairing=(np.log(matrix.mean(1)) / s.ETA).tolist())


def aggregate(b, s, matrices, runs):
    stack = np.asarray(matrices)
    matrix = stack.mean((0, 1))
    draw = np.random.default_rng(412513).integers(len(matrix), size=(9999, len(matrix)))
    tests = {"primary": s.compare(matrix[:, 0], matrix[:, 1], draw),
             "no_price": s.compare(matrix[:, 2], matrix[:, 3], draw)}
    for owner in s.CLOCKS:
        selected = np.array([key.startswith(owner + "-") for key in runs])
        avg = stack[selected].mean((0, 1))
        tests[owner] = s.compare(avg[:, 0], avg[:, 1], draw)
    for j, seed in enumerate(b.PAIRING):
        avg = stack[:, j].mean(0)
        tests[str(seed)] = s.compare(avg[:, 0], avg[:, 1], draw)
    records = list(runs.values())
    total = sum(r["n"] for r in records)
    mac = np.sum([r["total_mac"] for r in records], axis=0)
    sums = {key: sum(r[key] for r in records) for key in (
        "changed_first", "changed_last", "changed_pairs", "better", "worse", "predicted_switches")}
    return dict(tests=tests, runs=runs, total=total, mac=mac.tolist(), mean_mac=(mac / total).tolist(),
                counts=np.sum([r["counts"] for r in records], axis=0).tolist(),
                continuation_premium=float(np.mean([r["continuation_premium"] for r in records])),
                first_gain=float(np.mean([r["first_gain"] for r in records])), **sums)


def export(args, receipt):
    expected = json.loads(args.expectations.read_text())
    protocol_hash = sha(args.protocol)
    frozen_hash = args.protocol.with_suffix(".sha256").read_text().split()[0]
    assert protocol_hash == frozen_hash
    b, s, spend = import_pinned(args.source, expected)
    train, dev, reference, additional = s.load(args.cache, args.extra)
    row = {"reference": reference, "additional": additional}[args.subset]
    actors, words, _, audio, video = row
    assert len(np.unique(actors)) == 27 and min(actors) >= 64 and max(actors) <= 90
    words = np.asarray(words)
    groups = [matched_pairs(actors, seed) for seed in b.PAIRING]
    _, x, targets = b.g.packet(row)
    fields = {key: [] for key in ("visible_forecast", "visible_early", "stage2_benefits",
                                  "scoring_terminal_loss", "case_index", "original_paths", "reserved")}
    matrices = {tag: [] for tag in ("equal", "limit")}
    runs = {tag: {} for tag in matrices}
    models = []
    max_decode_error = 0.
    for model_index, record in enumerate(expected["models"]):
        key = record["key"]
        checkpoint = args.work / record["relative_path"]
        p, prep, kind, _ = s.read_checkpoint(checkpoint)
        assert kind == "event" and b.g.hash_model(p) == record["parameter_digest"]
        refits, meta = s.refit(p, prep, train, dev)
        assert {clock: meta[clock]["digest"] for clock in s.CLOCKS} == record["refit_digests"]
        policy, description = spend.planner(p, prep, train, dev)
        assert description["digest"] == record["planner_digest"]
        memory = b.bank(refits, prep, policy, train)
        assert b.g.hash_model(memory) == record["memory_digest"]
        p = refits["feedback"]
        loss, _, _, stage = s.evaluate(p, prep, "event", "feedback", b.inputs(prep, x), targets)
        stats = [fresh_stats(), fresh_stats()]
        samples = [[[[] for _ in range(27)] for _ in b.PAIRING] for _ in range(2)]
        order = 0
        for pairing_index, pairing in enumerate(groups):
            for anonymous_actor, pairs in enumerate(pairing):
                for indexes in pairs:
                    data = words[indexes], audio[indexes, :20], video[indexes, :5]
                    forecast, early, late = visible_cache(b, p, prep, memory, *data)
                    paths, reserves = [], []
                    for mode, strict in enumerate((True, False)):
                        moments, selected, reserved = replay_case(
                            b, s, p, prep, memory, data, forecast, early, late, loss[indexes],
                            stage[indexes], [target[indexes] for target in targets], strict, order, stats[mode])
                        samples[mode][pairing_index][anonymous_actor].append(moments)
                        paths.append(selected)
                        reserves.append(reserved)
                    fields["visible_forecast"].append(forecast)
                    fields["visible_early"].append(early)
                    fields["stage2_benefits"].append(late)
                    fields["scoring_terminal_loss"].append(loss[indexes])
                    fields["case_index"].append([model_index, pairing_index, anonymous_actor])
                    fields["original_paths"].append(paths)
                    fields["reserved"].append(reserves)
                    order += 1
        for mode, tag in enumerate(("equal", "limit")):
            matrix = np.array([[np.mean(cases, axis=0) for cases in pairing] for pairing in samples[mode]])
            result = summarize(b, s, stats[mode], matrix)
            assert_same(result, expected["expected"][args.subset][tag]["runs"][key], tag + "/" + key)
            matrices[tag].append(matrix)
            runs[tag][key] = result
            max_decode_error = max(max_decode_error, stats[mode]["max_error"])
        models.append(dict(key=key, parameter_digest=record["parameter_digest"],
                           checkpoint_sha256=sha(checkpoint), preparation_digest=b.g.hash_model(prep),
                           refit_digests=record["refit_digests"], planner_digest=record["planner_digest"],
                           memory_digest=record["memory_digest"]))
        print(json.dumps(dict(model=key, archival_replay="passed", completed_models=len(models))), flush=True)
    report = {tag: aggregate(b, s, matrices[tag], runs[tag]) for tag in matrices}
    assert_same(report, expected["expected"][args.subset])
    arrays = {key: np.asarray(value) for key, value in fields.items()}
    for key in ("case_index", "original_paths", "reserved"):
        arrays[key] = arrays[key].astype(np.int64)
    arrays.update(path_first=b.A, path_last=b.B, path_increment=b.INCREMENT,
                  path_mac=b.INITIAL + b.INCREMENT, pair_paths=b.PAIRS, pair_group=b.GROUP,
                  pair_total=b.TOTAL, pairing_seeds=np.array(b.PAIRING),
                  model_keys=np.array([r["key"] for r in models]), subset=np.asarray(args.subset),
                  protocol_sha256=np.asarray(protocol_hash), source_commit=np.asarray(expected["source_commit"]),
                  schema=np.asarray("frozen_v10_scenario_cache_v1"))
    for name, value in arrays.items():
        if value.dtype.kind == "O" or (value.dtype.kind in "fc" and not np.isfinite(value).all()):
            raise ValueError("unsafe or nonfinite export array: " + name)
    target = args.output / "scenarios.npz"
    with (args.output / "scenarios.tmp").open("wb") as handle:
        np.savez_compressed(handle, **arrays)
    os.replace(args.output / "scenarios.tmp", target)
    receipt.update(status="passed", subset=args.subset, schema="frozen_v10_scenario_cache_v1",
                   source_commit=expected["source_commit"], source_files=expected["source_files"],
                   source_archive_hashes=expected["archive_files"], protocol_sha256=protocol_hash,
                   expectations_sha256=sha(args.expectations), exporter_sha256=sha(__file__),
                   models=models, model_count=len(models), anonymous_actor_count=27,
                   case_count=len(arrays["case_index"]), replay=report, max_decode_error=max_decode_error,
                   cache_sha256=sha(target), cache_bytes=target.stat().st_size,
                   array_shapes={name: list(value.shape) for name, value in arrays.items()},
                   input_hashes={name: sha(path) for name, path in {
                       "cache_input": args.cache / "input.zip", "cache_events": args.cache / "events.npz",
                       "cache_sources": args.cache / "sources.json", "extra_events": args.extra / "events.npz",
                       "extra_sources": args.extra / "sources.json"}.items()},
                   scope="Offline frozen-model counterfactual preparation, including extra alternative-mask computation; no new online execution claim.",
                   untouched_confirmatory_data=False,
                   path_gate="Cached paths equal live original deliver; archive retains aggregate path counts only.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "cache", "extra", "work", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    here = Path(__file__).parent
    parser.add_argument("--expectations", type=Path, default=here / "V10_EXPORT_EXPECTATIONS.json")
    parser.add_argument("--protocol", type=Path, default=here / "V10_DEPENDENCE_PROTOCOL.json")
    parser.add_argument("--subset", choices=("additional", "reference"), default="additional")
    args = parser.parse_args()
    os.umask(0o077)
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    receipt = dict(status="running", numpy_version=np.__version__)
    try:
        export(args, receipt)
    except Exception as exc:
        receipt.update(status="failed", failure_type=type(exc).__name__, failure=str(exc))
        for name in ("scenarios.npz", "scenarios.tmp"):
            (args.output / name).unlink(missing_ok=True)
        raise
    finally:
        receipt.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu)
        (args.output / "summary.json").write_text(json.dumps(receipt, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
