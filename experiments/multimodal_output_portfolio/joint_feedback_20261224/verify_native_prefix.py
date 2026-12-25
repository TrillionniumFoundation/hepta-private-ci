"""Check the exact number of action maximizations and matched deployment positions."""
from verify_spoken import read, sources, require
from verify_ewt import sha


def verify():
    r = read("native-prefix.json")
    sources(r)
    book = read("decision-build.json")
    require(book["source"] == sha("decide.hia") and r["elf"] == book["shared"] and
            book["core_admitted"] and not book["adopted"] and book["backend"] == "hia-direct")
    n = read("tree-cpu.json")
    a = read("tree-policy-plans.json")
    b = read("tree-safe-plans.json")
    sources(n)
    sources(a)
    sources(b)
    require(r["policies"] == len(n["fits"])*(2+len(b["models"][0]["plans"])))
    nodes = n["train"]["nodes"][:3]
    require(r["nodes"] == sum(nodes)*r["policies"] and r["error"] < 3.e-12)
    for key in ("actual", "challenge"):
        c = r[key]
        require(c["calls"] == 2*c["rows"] and
                0 <= c["low_needed"] <= c["high_ties"] <= c["rows"]-c["all_invalid"])
    require(r["actual"]["rows"] == r["policies"]*sum(5**i*k for i, k in enumerate(nodes)))
    print(r["actual"], r["nodes"])


if __name__ == "__main__":
    verify()
