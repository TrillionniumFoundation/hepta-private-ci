"""Archive-free checks of published anonymized prompts, decisions and aggregate files."""
import json
from collections import Counter

from check_versions import HASH, decide
from experiment import HERE, anonymize, sha
from independent import solve
from score import SEALED, analytic, validate
from transport import anonymous


def load(name):
    return json.loads((HERE / name).read_text())


def verify():
    raw = (HERE / "task.txt").read_bytes()
    out = load("results.json")
    assert sha(raw) == out["task_sha256"] == SEALED
    assert sha((HERE / "answers.json").read_bytes()) == out["answers_sha256"]
    plans = validate(load("answers.json"), anonymize())
    for line in raw.decode().splitlines()[-26:]:
        key, *items = line.split()
        vec = list(map(float, items))
        assert len(vec) == 14
        assert analytic(vec) == solve(vec) == plans[key]
    assert len(plans) == 26
    for name in ("aggregate_solver", "agent"):
        result = out["methods"][name]
        assert result["summary"]["all"]["correct"] == 26
        assert result["summary"]["repairable"]["restored"] == 18
        for item in result["arms"]:
            assert plans[item["id"]] == item["target"] == item["proposal"]
            if item["attempted_edit"]:
                assert item["after"]["restored"] and item["after"]["action_changes"] == 0
    initial = load("independent.json")
    assert initial["lookup_matches_agent"] == 26
    assert initial["panels"]["archived_holdout"]["n"] == 232
    assert initial["panels"]["synthetic"]["n"] == 257
    for details in initial["panels"].values():
        assert max(details["max_abs_logit_posterior_advantage"]) <= 1e-10

    text = (HERE / "versions.txt").read_bytes()
    second = load("versions_result.json")
    blind = second["arm"]
    assert sha(text) == HASH == blind["prompt_sha256"]
    assert sha((HERE / "versions_answers.json").read_bytes()) == blind["answer_sha256"]
    for line, given, result, key in zip(text.decode().splitlines()[-22:],
                                       load("versions_answers.json"), blind["rows"],
                                       anonymous(), strict=True):
        code, pin, *items = line.split()
        assert key == code == result["id"] == given["id"]
        assert len(items) == 8
        expected = decide(pin, list(map(float, items)))
        assert given["ops"] == result["expected"] == expected
    assert blind["agent_correct"] == blind["rule_correct"] == 22
    assert blind["transport_passes"] == {"raw_delta": 1, "orthogonal": 1,
                                           "linear": 6, "refactor": 6}
    assert second["stress"]["summary"]["valid_source"]["passes"]["linear"] == 11
    stable = load("stabilized.json")
    assert stable["summary"] == {"candidate": 12, "rollback": 0, "invalid_source": 4}
    extra = load("randomized.json")
    assert len(extra["records"]) == 80 and extra["summary"]["final_pass"] == 64
    assert Counter(r["status"] for r in extra["records"]) == {"candidate": 64, "invalid_source": 16}
    assert sum(r.get("direct", 1.) <= 1e-5 for r in extra["records"]) == 56
    assert all(r.get("final", 0.) <= 1e-5 for r in extra["records"])
    mod = load("observable.json")
    assert mod["dormant"]["exact_zero_channels"] == 92
    assert all(x["historical_max_logit_drift"] == 0 and x["synthetic_nonzero"] == 257
               for x in mod["dormant"]["cases"])
    assert all(s["larger_than_revision"] == 8 and s["unpaired_accuracy"] == .5
               for s in mod["drift"]["summary"].values())
    print("26 intervention cases, 22 version cases, 16 chart pairs and 80 random charts verified")


if __name__ == "__main__":
    verify()
