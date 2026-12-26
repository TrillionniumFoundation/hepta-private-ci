"""Independent subset-weighted attribution and consistency checks. Standard library only."""

import hashlib
import json
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def effects(v):
    return {
        k: sum(
            (v[s | b] - v[s]) / (4 * math.comb(3, s.bit_count()))
            for s in range(16)
            if not s & b
        )
        for k, b in zip("TAVB", (1, 2, 4, 8), strict=True)
    }


def check():
    if not __debug__:
        raise RuntimeError("enable assertions")
    d = json.loads((HERE / "decomposition_v1.json").read_text())
    pick = HERE.parent / "selections_v1.json"
    for f, digest in d["code"].items():
        p = pick if f == pick.name else HERE / f
        assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
    anchors = json.loads(pick.read_text())["models"]
    obs = d["models"]
    assert d["order"] == "TAVB"
    assert set(obs) == {
        f"{s}{m}" for s in (17, 71, 131) for m in ("HP", "HS", "HD", "HO", "FP", "RP")
    }
    for name, r in obs.items():
        assert r["proxy_replay"] <= 2e-13
        assert abs(r["values"][0] - anchors[name]["fit"]["after"]["value"]) <= 2e-13
        assert r["values"][15] == anchors[name]["choice"]["value"]
        for field, result in (("values", "value_effect"), ("loss", "loss_effect")):
            a = r[field]
            assert len(a) == 16 and all(map(math.isfinite, a))
            own = effects(a)
            assert abs(sum(own.values()) - (a[-1] - a[0])) <= 2e-14
            assert all(abs(x - r[result][k]) <= 2e-14 for k, x in own.items())
        assert min(r["loss"]) >= -2e-14 and r["loss"][-1] == 0
        ids = r["support_sha"]
        assert len(ids) == 16 and all(len(bytes.fromhex(x)) == 32 for x in ids)
        for i in range(16):
            a, b = r["matches_proxy"][i], r["matches_deployed"][i]
            assert 0 <= a <= 4 and 0 <= b <= 4
            assert (a == 4) == (ids[i] == ids[0])
            assert (b == 4) == (ids[i] == ids[-1])
            if b == 4:
                assert r["loss"][i] == 0
            if not i & 1:
                assert a == 4
    for key in ("value_effect", "loss_effect"):
        print(key, {k: mean(x[key][k] for x in obs.values()) for k in d["order"]})
    for i in (0, 1, 14, 15):
        print(
            i,
            sum(x["matches_deployed"][i] for x in obs.values()),
            mean(x["loss"][i] for x in obs.values()),
            mean(x["values"][i] for x in obs.values()),
        )


if __name__ == "__main__":
    check()
