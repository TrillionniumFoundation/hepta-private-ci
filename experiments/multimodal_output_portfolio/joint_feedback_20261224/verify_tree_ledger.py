"""Aggregate identity and count checks without a shared object."""
from native_rebill import metadata
from verify_spoken import read, sources, require


def check():
    b = metadata()
    q, d = read("quarter-build.json"), read("debit-build.json")
    r = read("tree-ledger.json")
    sources(r)
    require(r["images"] == [m["shared"] for m in (b, d, q)])
    for m in (b, d, q):
        require(m["core_admitted"] and m["backend"] == "hia-direct" and
                not (m["external_assembler"] or m["llvm"] or m["adopted"]))
        require([c["claim"] for c in m["checks"] if c["status"] == "proved"] ==
                ["core_admission", "encoding_check", "lowering_refinement"])
    p = r["checks"]
    require(p["legal"]+p["rejected"] == p["calls"] == 450+10**4*7+3*20000+(p["false_witness"]-40000))
    require(40000 <= p["false_witness"] <= 60000 and p["isolated"] == 450+9**3*15)
    total = 0
    for name in ("train", "dev"):
        z = r[name]
        a = z["calls"]
        cpu = read("tree-cpu.json")[name]
        require(z["networks"] == 24 and z["n"] == cpu["n"] and z["count"] == z["n"]*24*17)
        expected = sum(k*n for k, n in zip((5, 25, 125, 125), cpu["nodes"], strict=True))
        require(a["attempts"] == 24*expected == a["accepted"]+a["refused"]+a["unreachable"])
        require(a["witnesses"] == (a["accepted"]+a["refused"])*4 and a["charges"] == a["accepted"]*4)
        total += a["witnesses"]
    require(r["issued"] == total and total < r["scales"] <= 2*total)
    print("signed settlements", total, "radix calls", r["scales"])


if __name__ == "__main__":
    check()
