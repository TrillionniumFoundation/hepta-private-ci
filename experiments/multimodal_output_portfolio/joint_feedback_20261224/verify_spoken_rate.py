"""Public, dependency-free re-evaluation of the exact uniform-grammar information curve."""
from spoken_rate import compute, uniform
from verify_ewt import sha, read, check


def verify():
    r = read("spoken-grammar-rate.json")
    c = read("spoken-grammar-ceiling.json")
    for report in (r, c):
        check(all(sha(k) == d for k, d in report["sources"].items()))
    replay = compute(uniform())
    check(all(r[k] == v for k, v in replay.items()))
    a, b = r["baseline"]
    check(a == 457 and b == 16000 and abs(a/b-c["result"]["mean"]["exact"]) < 1.e-14)
    m = c["result"]["mean"]
    check(m["best_marginal_exact"] < m["exact"] and m["marginal_exact"] == 0.)
    check(c["result"]["rows"] == 64000 and abs(m["entropy"]+m["correlation"]-m["marginal_bits"]) < 1.e-12)
    previous = 0.
    for k, v in r["targets"].items():
        low, high = v["bits"]
        check(0 <= high-low <= 2 and low > previous and low/1.e12 >= c["result"]["bits_for_exact"][k])
        previous = high
    print("grammar costs verified")


if __name__ == "__main__":
    verify()
