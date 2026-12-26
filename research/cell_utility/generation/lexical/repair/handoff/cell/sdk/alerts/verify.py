"""Small offline consistency checks over aggregate outputs, no model or repository access."""
import json
from pathlib import Path

from .summary import summary

HERE = Path(__file__).resolve().parent


def verify(configs, study, certificate, previous):
    groups = study["targets"]
    assert set(configs) == set(groups) == set(certificate["main"]) == set(previous)
    checked = 0
    for owner, result in groups.items():
        main = result["main"]
        old = previous[owner]["coverage"]
        baseline = main["none"]["wire"]["parts"]
        assert not configs[owner]["historical_menu"]
        methods = configs[owner]["methods"]
        assert main["fallback"]["counts"] == main["feedback"]["counts"]
        assert main["fallback"]["wire"]["cold"] == main["feedback"]["wire"]["cold"]+1
        assert main["role"]["wire"]["cold"] == main["feedback"]["wire"]["cold"]+1
        for name, record in main.items():
            row = record["counts"]
            assert row["calls"] == old["events"] and row["errors"] == old["errors"]
            assert row["opportunity"] == old["trials_with_error"]
            assert row["trials"]-row["empty"] == old["nonempty_trials"]
            assert 0 <= row["first_error_hit"] <= row["hits"] <= row["opportunity"] <= row["errors"]
            assert row["false"] <= (row["trials"]+15)//16
            audit = certificate["main"][owner][name]
            assert row["hits"]+row["blocked_hit"] == audit["eligible_hit"]
            assert row["false"]+row["blocked"]-row["blocked_hit"] == audit["eligible_false"]
            assert row["hits"]+audit["excess_errors"]+audit["wrong_candidate_or_no_hit"]+audit["quota_loss"] == row["errors"]
            if name in ("first", "none", "unknown", "repeat", "either"):
                rule = "earlier_failure" if name == "repeat" else name
                entry = previous[owner]["rules"][rule]
                assert entry["hits"] == audit["eligible_hit"]
                assert entry["alerts"] == entry["hits"]+audit["eligible_false"]
        panels = [main, result["controls"]["matched3"], result["controls"]["matched4"]]
        for panel_id, entries in enumerate(panels):
            if panel_id > 0:
                assert len({record["rows"] for record in entries.values()}) == 1
            for name, record in entries.items():
                row = record["counts"]
                wire = record["wire"]
                parts = wire["parts"]
                assert wire["delivered"] == sum(parts.values())
                assert wire["cold"] == study["schema"]+wire["delivered"]
                assert parts["boundary"] == row["trials"]
                assert parts["requests"] == parts["choices"]+row["calls"]
                assert parts["choices"] <= parts["feedback"] <= row["calls"]
                assert parts["setup"] == 3 and parts["summary"] == 49
                assert all(parts[k] == v for k, v in baseline.items())
                assert parts.get("metadata", 0) == (2 if name in ("P", "LP") else int(name in ("role", "fallback")))
                assert ("upload" in parts) == (name in ("P", "LP", "LA", "LAB", "LBA"))
                assert ("local" in parts) == (name in methods and name != "P")
                if panel_id == 2:
                    assert record["rows"] == methods[name]["matched4"]
                checked += 1
        checked += sum(len(entries) for case, entries in result["controls"].items() if not case.startswith("matched"))
    assert checked == certificate["checks"]
    return checked


def release():
    def read(path):
        return json.loads((HERE/path).read_text())
    n = verify(read("lock.json"), read("results.json"), read("audit.json"), read("../telemetry/alerts.json"))
    assert read("summary.json") == summary()
    return n


if __name__ == "__main__":
    print(release())
