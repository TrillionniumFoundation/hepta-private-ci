"""Release-only recomputation of grouped performance. No event access."""
from collections import Counter
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAIN = ("gpt", "claude", "o4", "mini")


def add(rows):
    counts = Counter()
    for row in rows:
        counts.update(row)
    return dict(counts)


def compact(rows):
    names = ("events", "errors", "missed", "false", "wrong", "teaching", "tasks", "nonempty_tasks",
             "direct", "bits", "ceiling", "pad", "payload", "oracle_loss", "pairs", "upper")
    out = add(({k: row[k] for k in names if k in row} for row in rows))
    out["macro"] = round(sum(x["macro"] for x in rows)/len(rows), 8)
    out["warm"] = sum(row["wire"]["warm"] for row in rows)
    out["cold"] = sum(row["wire"]["cold"] for row in rows)
    out["external"] = sum(row["wire"]["external"] for row in rows)
    out["components"] = add(x["wire"]["parts"] for x in rows)
    if "arithmetic" in rows[0]:
        out["arithmetic"] = {k: sum(x["arithmetic"][k] for x in rows) for k in ("warm", "cold")}
        out["arithmetic"]["payload"] = sum(x["arithmetic"]["parts"]["payload"] for x in rows)
    return out


def group(records):
    output = {}
    for key in ("main", "equal"):
        output[key] = {}
        for name in records[0][key]:
            output[key][name] = compact([row[key][name] for row in records])
    groups = {}
    for key in records[0]["switch"]:
        stages = {}
        for name in ("pre", "first", "early", "tail"):
            stages[name] = add(x["switch"][key][name] for x in records)
        groups[key] = stages
    output["switch"] = groups
    return output


def checks(data, frozen):
    assert len(data) == 18 and set(data) == set(frozen)
    for k, record in data.items():
        lock = frozen[k]["costs"]
        ref = record["main"]["raw"]
        for panel in ("main", "equal"):
            for name, model in record[panel].items():
                field = "events" if panel == "main" else "clipped"
                assert model["teaching"] == lock[name][field]
                assert model["events"] == ref["events"] and model["errors"] == ref["errors"]
                assert model["missed"] <= ref["errors"] and model["false"] <= ref["events"]-ref["errors"]
                assert model["missed"]+model["false"] <= model["wrong"]
                assert model["bits"]+model["pad"] == model["payload"]*8
                assert model["payload"] <= ref["payload"]
                assert model["ceiling"] == ref["ceiling"] == ref["bits"]
                if "upper" in model:
                    assert model["oracle_loss"] <= model["upper"] and model["wrong"] <= model["upper"]
                wire = model["wire"]
                parts = wire["parts"]
                assert wire["cold"] == sum(parts.values())
                assert wire["warm"] == model["payload"]+31+2*37
                assert wire["external"] == 43*lock[name]["remote"]+lock[name]["metadata"]
                assert model["payload"] == parts["payload"]
                assert parts["directory"] == ref["wire"]["parts"]["directory"]
                assert parts["schema"] == ref["wire"]["parts"]["schema"]
                if "arithmetic" in model:
                    control = model["arithmetic"]
                    assert control["warm"] == control["parts"]["payload"]+35
                    assert control["cold"]-control["warm"] == wire["cold"]-wire["warm"]
        assert len({row["teaching"] for row in record["equal"].values()}) == 1
        assert record["main"]["unknown"]["wire"]["cold"] == record["main"]["D"]["wire"]["cold"]+1
        for stages in record["switch"].values():
            for field in ("events", "wrong", "errors", "false", "missed"):
                assert sum(stages[part][field] for part in ("pre", "early", "tail")) == stages["total"][field]


def summary():
    data = json.loads((HERE/"results.json").read_text())
    records = data["targets"]
    frozen = json.loads((HERE/"lock.json").read_text())
    checks(records, frozen)
    return dict(main=group([records[k] for k in MAIN]), other=group([x for k, x in records.items() if k not in MAIN]))


if __name__ == "__main__":
    print(json.dumps(summary(), allow_nan=False, indent=2, sort_keys=True))
