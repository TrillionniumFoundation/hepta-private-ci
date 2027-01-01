"""Read frozen records only; no forward calls and no candidate selection."""
from collections import defaultdict
import gzip
import hashlib
import json
import math
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def review(root):
    directory = root/"evidence/regime-panel-recovered"
    protocol = json.loads((directory/"PROTOCOL.json").read_text())
    result = json.loads((directory/"RESULT.json").read_text())
    frozen = root/"evidence/regime-panel-v2"
    assert (directory/"PROTOCOL.json").read_bytes() == (frozen/"PROTOCOL.json").read_bytes()
    inputs_raw = (frozen/"INPUTS.jsonl").read_bytes()
    assert digest(inputs_raw) == protocol["inputs_sha256"]
    inputs = [json.loads(line) for line in inputs_raw.splitlines()]
    with gzip.open(directory/"RECORDS.jsonl.gz", "rt") as stream:
        records = [json.loads(line) for line in stream]
    assert len(records) == len(inputs) == 2560
    for source, identity in protocol["source_hashes"].items():
        assert digest((root/source).read_bytes()) == identity
    families = [scenario[0] for scenario in protocol["scenarios"]]
    groups = defaultdict(list)
    actors = set(records[0]["scores"])
    seen = set()
    for original, row in zip(inputs, records):
        assert all(row[k] == v for k, v in original.items())
        assert digest(row["observations"].encode()) == row["input_sha256"]
        key = row["family"], row["pair"], row["mirror"]
        assert key not in seen; seen.add(key)
        assert set(row["scores"]) == set(row["prequential_log_loss"]) == actors
        assert all(math.isfinite(x) for x in row["scores"].values())
        assert all(math.isfinite(x) and x >= 0 for x in row["prequential_log_loss"].values())
        assert row["historical_core_calls"] == 2*(len(row["observations"])+1)
        assert row["numeric_forward_calls"] == row["numeric_forecast_calls"] == 2*len(row["observations"])
        groups[row["family"]].append(row)
    counts, losses, differences, all_units = {}, {}, {}, []
    for family in families:
        rows = groups[family]; assert len(rows) == 256
        counts[family] = {actor: sum(int((row["scores"][actor] > 0) == (row["label"] == 1))
                                      for row in rows) for actor in actors}
        losses[family] = {actor: math.fsum(row["prequential_log_loss"][actor]/len(row["observations"])
                                          for row in rows)/len(rows) for actor in actors}
        pairs = defaultdict(list)
        for row in rows: pairs[row["pair"]].append(row)
        assert set(pairs) == set(range(128))
        units = []
        for pair in pairs.values():
            assert len(pair) == 2 and {row["mirror"] for row in pair} == {-1, 1}
            a, b = pair
            assert a["seed"] == b["seed"] and a["label"] == -b["label"]
            assert a["observations"].translate(str.maketrans("+-", "-+")) == b["observations"]
            units.append(sum(int((row["scores"]["regime"] > 0) == (row["label"] == 1))
                             - int((row["scores"]["base"] > 0) == (row["label"] == 1))
                             for row in pair)/2)
        differences[family] = math.fsum(units)/len(units)
        all_units.extend(units)
    assert counts == result["counts_by_family"]
    for family in families:
        for actor in actors:
            assert abs(losses[family][actor]-result["mean_per_observation_nll_by_family"][family][actor]) < 1e-12
    changes = {f: 100*(counts[f]["regime"]-counts[f]["hcsn_fast"])/256 for f in families}
    assert changes == result["changes_pp_vs_hcsn_fast"]
    old_pass = all(changes[f] >= (5 if f in ("static_iid", "static_long_shift") else -2) for f in families[:6])
    new_pass = all(differences[f] >= -.02 for f in families[6:])
    nll_gain = math.fsum(losses[f]["base"]-losses[f]["regime"] for f in families[6:])/4
    acc_gain = math.fsum(differences[f] for f in families[6:])/4
    mean = math.fsum(all_units)/len(all_units)
    lower = max(-1., mean-math.sqrt(2*math.log(11/.05)/len(all_units)))
    assert abs(lower-result["overall_one_sided_lower"]) < 1e-14
    assert abs(nll_gain-result["novel_mean_nll_gain"]) < 1e-12
    assert abs(acc_gain-result["novel_mean_accuracy_gain"]) < 1e-14
    assert (old_pass,new_pass) == (result["old_six_family_finite_gate"], result["new_four_family_finite_gate"])
    assert old_pass is False and result["statistical_adoption_gate"] is False
    assert protocol["promotion_eligible"] is False and result["production_adoption"] is False
    return dict(schema="hepta.regime-panel-independent-review.v1", passed=True,
                records=len(records), independent_units=len(all_units), actors=len(actors),
                inputs_and_frozen_source_match=True, old_gate=old_pass, new_gate=new_pass,
                changes_pp_vs_hcsn_fast=changes, novel_mean_nll_gain=nll_gain,
                novel_mean_accuracy_gain=acc_gain, overall_mean=mean, overall_lower=lower,
                new_model_forward_calls=0, new_independent_samples=0,
                original_result_sha256=digest((directory/"RESULT.json").read_bytes()),
                record_archive_sha256=digest((directory/"RECORDS.jsonl.gz").read_bytes()),
                reviewer_sha256=digest(Path(__file__).read_bytes()))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    result = review(root)
    (root/"evidence/regime-panel-recovered/INDEPENDENT_REVIEW.json").write_text(
        json.dumps(result, indent=2, sort_keys=True)+"\n")
    print(json.dumps(result, sort_keys=True))
