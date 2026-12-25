"""Separate the mean quality terms, fees and the two risk premia under the actual law."""
from math import fsum
from verify_spoken import require, sources, read


def levels(score):
    q = score["components"][:4]
    mean = score["expected_hard"]
    a = [q[0]*5./8., *(x/8. for x in q[1:]), -score["fee"]]
    shortfall = fsum(a)-mean
    # Nonnegative because min(q) <= text. Zero means a.s. active in exact arithmetic.
    require(-2.e-12 < shortfall < 2.e-12)
    v, ce = score["hard"]["mean"], score["hard"]["ce"]
    return [*a, -shortfall, v-mean, ce-v]


def main():
    r = read("tower-evaluation.json")
    sources(r)
    print("text, light, audio, video, negative fee, active-min correction, path and subject risk")
    for g in ("train", "evaluation"):
        t = r[g]
        z = {k:levels(v) for k, v in t["scores"].items()}
        for pair, p in t["pairs"].items():
            a, b = pair.split("-")
            contribution = [x-y for x, y in zip(z[a], z[b], strict=True)]
            require(abs(fsum(contribution)-p["hard"]["change"]) < 2.e-12)
            print(g, pair, *contribution, fsum(contribution))


if __name__ == "__main__":
    main()
