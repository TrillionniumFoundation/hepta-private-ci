"""Exact integer repricing of aggregate slopes, no SciPy or model weights."""
from verify_spoken import sources, require
from verify_ewt import read

H, S = 8, 1 << 38


def bottom(rows, bound, level=0):
    # Choosing an action follows revelation of the current bit.
    if level == 3:
        return rows[0][0]
    m = len(rows)//2
    a, b = rows[:m], rows[m:]
    def pick(block):
        return min(bottom([r[:m] for r in block], bound, level+1),
                   bottom([r[m:] for r in block], bound, level+1))
    return pick(a)+pick(b)


def price(parts, slope):
    flat = [sum(z["lower"][j] for z in parts)-(slope if j%H else 0) for j in range(64)]
    return bottom([flat[i:i+8] for i in range(0, 64, 8)], slope)


def maximum(parts):
    lo, hi = 0, S
    require(price(parts, lo) == 0 and price(parts, hi) < 0)
    while hi-lo > 1:
        mid = (hi+lo)//2
        if price(parts, mid) < 0:
            hi = mid
        else:
            lo = mid
    return lo


def verify():
    data = read("cone-prices.json")
    sources(data)
    require(data["scale"] == S and data["n"] == 3868)
    for body in ("centered", "leak", "gru"):
        r = data["rows"][body]
        a = r["averages"]
        require(len(a) == 4 and sum(row["weight"] for row in a) > 0)
        for z in a:
            require(0 <= z["stressed"] <= z["weight"] and len(z["lower"]) == 64)
            require(all(type(i) is int for i in z["lower"]) and z["lower"][::8] == [0]*8)
            if not z["weight"]:
                require(not any(z["lower"]))
        m = maximum(a)
        require(m == r["units"] and m > 0 and price(a, m) == 0 and price(a, m+1) < 0)
        require(r["error"][0] > -2.e-9 and r["error"][1] < 2.e-8 and r["search"][-1][0] > 0.)
        print(body, m, "/", S, m/S, "first extra unit", price(a, m+1))


if __name__ == "__main__":
    verify()
