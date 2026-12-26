"""Recompute both-ends accounting and per-representation margins without task files."""
import json

from stream_owner import require
from .audit_short import HERE, envelope, total


def verify(data, previous):
    require(data["sdk"] == previous["sdk"] == "0.28.0", "SDK")
    require(data["candidates"] == 7493441354750211, "ordinal support")
    report = {"encoder_prepare":data["prepare"]}
    for branch in ("prior","full","check"):
        groups = []
        for domain in ("airline","retail"):
            result = data["domains"][domain][branch]
            groups.append(result)
            reference = previous["domains"][domain][branch]
            require(result["metrics"] == reference["metrics"], "same predictions and packets")
            if branch == "check":
                require(result["controls"] == reference["controls"] and
                        all(result["controls"].values()), "withdrawal")
            for style in ("rank","cached"):
                block = result["costs"][style]
                baseline = reference["costs"]["cached"]
                require(block["receiver"]["stats"] == baseline["receiver"]["stats"], "same work")
                for label,row in block["costs"].items():
                    require(row["n"] == baseline["costs"][label]["n"], "same requests")
                    if label.startswith("use_"):
                        require(row["sent"] == baseline["costs"][label]["sent"] and
                                row["received"] == baseline["costs"][label]["received"], "same task")
        channels = {style:envelope(groups,style) for style in ("cached","rank")}
        stage = report[branch] = dict(channels=channels, wall_ns=sum(g["wall_ns"] for g in groups))
        for field in ("encoder","decoder","prepare"):
            stage[field] = total(g["costs"]["rank"]["receiver"][field] for g in groups)
        for field in ("changed","saved","bindings","filtered"):
            require(stage["encoder"][field] == stage["decoder"][field], "matched changes")
        plain,ordinal = [channels[style]["applications"] for style in ("cached","rank")]
        savings = {}
        for name, order in ordinal.items():
            first = plain[name]
            require(first["install"] == order["install"] and first["uses"] == order["uses"],
                    "only bind may shrink")
            paid = first["total"] - order["total"]
            if branch != "check":
                require(paid == (0 if name in ("fixed","direct") else 16), "two initial vectors")
            savings[name] = dict(versus_previous=paid,
                                 versus_direct=ordinal["direct"]["total"]-order["total"],
                                 versus_fixed=ordinal["fixed"]["total"]-order["total"])
        stage["savings"] = savings
        if branch != "check":
            require(sum(row["versus_previous"] for row in savings.values()) == stage["encoder"]["saved"],
                    "aggregate byte effect")
            require(stage["encoder"]["saved"] == stage["encoder"]["changed"]*8,
                    "eight per changed field")
    return report


if __name__ == "__main__":
    print(json.dumps(verify(*(json.loads((HERE/file).read_text()) for file in ("rank.json","short.json"))),
                     indent=2,sort_keys=True))
