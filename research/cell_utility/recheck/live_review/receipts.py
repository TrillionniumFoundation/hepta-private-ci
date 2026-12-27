"""Compare the separately pinned live receipt with the reconstructed cached account."""
from hashlib import sha1
import json
from pathlib import Path
import sys

LIVE = "31da126fc82512445c34d2009dc19020f7535dbb"
PINS = {"mass_live.json": "c48803689a28b457ae1af8d02b901bac8cb84b93",
        "mass_live_check.json": "9c7d91ed46c6bbf988e95a8a4a186e615b1f5ad8"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def pinned(folder, name, expected):
    b = (Path(folder)/name).read_bytes()
    require(sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest() == expected, name)
    return json.loads(b)


def verify(data, live):
    here = Path(__file__).resolve().parent
    cached_id = json.loads((here/"sources.json").read_bytes())["audit_data"]["massive_cached.json"]
    old = pinned(data, "massive_cached.json", cached_id)
    now = pinned(live, "mass_live.json", PINS["mass_live.json"])
    stamp = pinned(live, "mass_live_check.json", PINS["mass_live_check.json"])
    calc = json.loads((here/"results.json").read_bytes())
    require(now["states"] == old["states"] == calc["benchmark_ledger_digests"] and
            now["prior"] == old["prior"] and now["panel"] == old["panel"], "ledger or panel")
    require(stamp["cached"] is False and stamp["observed"] == 2136 and stamp["rounds"] == 534,
            "receipt scope")
    out = {}
    for i, k in enumerate("sqm"):
        a, b, check = old["results"][i], now["results"][i], stamp["runs"][i]
        fields = ["edits", "events", "hits", "order", "peak", "source", "status"]
        require(all(a[f] == b[f] for f in fields), "cached record mismatch")
        hits = list(map(sum, zip(*b["hits"])))
        require(check["key"] == k and check["predictions"] == hits and
                check["accepted"] == b["edits"] and check["events"] == b["events"] and
                check["forwards"] == b["forwards"] and
                b["forwards"][0] == sum(b["forwards"][1:]) == 712, "live summary")
        out[k] = {"shadow_hits": hits, "reported_calls": b["forwards"]}
    for i, (who, mask) in enumerate([(2, "sm"), (1, "m"), (4, "-")]):
        after = calc["survivors"][mask]
        require(now["revoked"][i][:2] == old["revoked"][i][:2] and
                now["revoked"][i][0] == who == stamp["withdrawal"][i]["who"] and
                stamp["withdrawal"][i]["remaining"] ==
                [after["benchmark_routes"], after["full_rows"]], "withdrawal")
    return {"live_input": LIVE, "waves": out, "same_orders_and_event_digests": True,
            "independent_live_inference": False}


if __name__ == "__main__":
    print(json.dumps(verify(*sys.argv[1:]), indent=2, sort_keys=True))
