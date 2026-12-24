"""Pure selection rule using held-out training actors. Official test scores do not enter."""

from fractions import Fraction
import json
from pathlib import Path


def choose(root):
    meta = json.loads((root / "speech_folds.json").read_bytes())
    rows = [
        r
        for suffix in "abc"
        for r in json.loads((root / ("voices_" + suffix + ".json")).read_bytes())
    ]
    assert [r["fold"] for r in rows] == list(range(5))
    assert [x for m in meta for x in m["speakers"]] == [0, 1, 2, 3, 6, 7, 8, 9, 10, 11]

    def overall(fn):
        return (
            sum(
                Fraction(c, n)
                for row, m in zip(rows, meta, strict=True)
                for c, n in zip(fn(row), m["valid"], strict=True)
            )
            / 10
        )

    grid = [overall(lambda row: row["grid"][i]) for i in range(72)]
    warm = [overall(lambda row: row["warm"][i]["correct"]) for i in range(12)]
    bp = [overall(lambda row: row["bp"][i]["correct"]) for i in range(12)]
    best = grid.index(max(grid))
    return dict(
        index=best,
        epoch=warm.index(max(warm)) + 1,
        default=float(grid[0]),
        accuracy=float(grid[best]),
        warm=list(map(float, warm)),
        bp=list(map(float, bp)),
    )


if __name__ == "__main__":
    print(json.dumps(choose(Path.cwd()), allow_nan=False, separators=(",", ":")))
