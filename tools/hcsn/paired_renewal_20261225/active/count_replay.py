"""Read-only verification of single-wire deployment records, no HIA installation needed."""

from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from relation_results import read, check
from soft_record import decode


def replay():
    t = read("count_native_table.json")
    check(t["source"])
    fixed = np.array(t["table"], dtype="<i8")
    assert fixed.nbytes == 28672 and sha256(fixed.tobytes()).hexdigest() == t["digest"]
    assert (
        [r[0] for r in t["collisions"]] == list(range(15))
        and t["error_q30"] < 6
        and t["spacing_words"] > 1.86
    )
    d = read("count_native_check.json")
    check(d["source"])
    for name, p in d["programs"].items():
        assert p["source"] == sha256(Path(name + ".hepta").read_bytes()).hexdigest()
    assert d["exercise"]["refused"] == 14 and d["exercise"]["peak"] < 6
    meta = read("shd_rev_index.json")
    y, p = (decode(meta[k]) for k in ("labels", "people"))
    assert [r["seed"] for r in d["rows"]] == meta["seeds"]
    total = {k: np.zeros(5, dtype=int) for k in ("all", "held")}
    clocks = []
    words = different = 0
    for r in d["rows"]:
        old = read("crossing_%s_cold.json" % r["seed"])["row"]
        a = decode(old["test"]["prediction"])
        b = decode(r["prediction"])
        for label, mask in [("all", y >= 0), ("held", np.isin(p, [4, 5]))]:
            v = [
                int((f & mask).sum())
                for f in [
                    a == y,
                    b == y,
                    (a == y) & (b != y),
                    (a != y) & (b == y),
                    a != b,
                ]
            ]
            assert v == r[label]
            total[label] += v
        n = r["native"]
        assert (
            n["points"] == 2264 * 12 * 16
            and n["bytes"] == n["points"] * 2
            and n["peak"] < 6
        )
        words += n["points"]
        different += n["different"]
        clocks.append(
            [n["clock"][k]["cpu"] for k in ("send", "receive", "integer", "floating")]
        )
    return dict(
        words=words,
        distinct_prices=different,
        all=total["all"].tolist(),
        held=total["held"].tolist(),
        cpu=np.median(clocks, axis=0).tolist(),
    )


if __name__ == "__main__":
    print(json.dumps(replay(), separators=(",", ":"), allow_nan=False))
