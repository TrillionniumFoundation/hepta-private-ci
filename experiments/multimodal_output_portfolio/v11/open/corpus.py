"""Selection on input data only. Source and changes are detailed in PROTOCOL.md."""
import hashlib
import json
import sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

SOURCE = "8cb2f0fc23ce612e5f0c7bbe3dcac57f6764b7b3"
ROOT = Path(__file__).resolve().parent


def facts(row):
    a, b = [Decimal(x) for x in row["values"]]
    rate = (100 * abs(b - a) / a).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return ("rose" if b > a else "fell"), int(rate)


def select(blob):
    sha = hashlib.sha1(b"blob %d\0" % len(blob) + blob).hexdigest()
    if sha != SOURCE:
        raise ValueError(f"wrong input {sha}")
    table = {(r["country"], r["year"]): r for r in json.loads(blob, parse_float=Decimal)}
    order = sorted({k[0] for k in table}, key=lambda c: hashlib.sha256(("v11n:" + c).encode()).digest())
    rows = []
    for c in order:
        if len(rows) >= 60:
            break
        i = len(rows)
        field, measure = [("pop", "population"), ("fertility", "fertility")][i % 2]
        z = 2005 - 5 * ((i // 6) % 3)
        for offset in (0, 1, 2, 3, 4, 5):
            y = z - 5 * (2 + ((i + offset) % 6))
            row = dict(id=i, place=c, measure=measure, years=[y, z],
                       values=[str(table[c, t][field]) for t in (y, z)])
            if 2 <= facts(row)[1] <= 95:
                rows.append(row)
                break
    assert len(rows) == 60
    return rows


def inputs():
    return json.loads((ROOT / "inputs.json").read_text())


if __name__ == "__main__":
    print(json.dumps(select(Path(sys.argv[1]).read_bytes()), separators=(",", ":")))
