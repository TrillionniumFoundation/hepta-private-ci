"""Check the frozen transfer tests, charges, source manifest, sign tests and familywise correction."""
from collections import Counter
from verify_extension import read, sha, check, close
from verify_bilateral import sign
import verify_extension as ev


def verify():
    v = read("rav-results")
    for k, h in v["sources"].items():
        check(sha(k) == h, k)
    check(v["manifest"] == "f0dd836ca145d09d994ed0aaee7b8109ce17ccc339409fd625b1b7d7ae7731ab"
          and v["source_bytes"] == 13357344723 and v["failures"] == v["short"] == 0
          and v["elf"] == read("debit-build")["shared"], "coverage")
    choice = read("bilateral-stop")["models"]
    calls = served = 0
    for t in ("0", "1"):
        controls = v["controls"][t]
        check(controls["n"] == 1440 and controls["people"] == 24 and controls["calls"] == 69120 and
              set(controls["values"]) == {"prior", "last", "table"}, "corpus")
        group = v["models"][t]
        check(group.keys() == choice.keys() and len(group) == 20, "all networks")
        for name, r in group.items():
            served += r["delivered"]
            calls += r["calls"]
            check(r["changed"] == 0 and r["error"] < 1.e-10 and
                  choice[name]["tree"]["support"] == [[r["policy"], 1.]] and
                  r["delivered"] == 1440*12 and r["calls"] == 4*(r["steps"]+1440*12), "execution")
            close(2.5-r["steps"]/r["delivered"], r["tree"]["saved"], "remaining")
            close(r["full"]["windows"], 5.75, "maximum reads")
            close(r["full"]["saved"], 0., "unrestricted")
            check(r["tree"]["ce"] > r["full"]["ce"] and all(
                  s["ce"] <= s["value"]+1.e-10 and 0. <= s["exact"] <= s["characters"] <= 1.
                  and s["exact"] == 0. and s["production"] <= 15./16.+1.e-10 for s in (r["full"], r["tree"])),
                  "comparison")
    check(served == 691200 and calls == 8573628, "counters")
    contrasts = v["comparisons"]
    check(len(contrasts) == 96 and Counter(r["kind"] for r in contrasts.values()) ==
          dict(body=32, signed=24, risk=20, stop=20), "family")
    current = 0.
    for j, (name, d) in enumerate(sorted(contrasts.items(), key=lambda x: x[1]["p"])):
        t, left, right = name.split("__")
        close(v["models"][t][left]["tree"]["ce"]-v["models"][t][right]["tree"]["ce"],
              d["difference"], "population")
        check(d["wins"]+d["losses"] <= 24, "actor count")
        close(sign(d["wins"], d["losses"]), d["p"], "paired sign test")
        current = max(current, min(1., (96-j)*d["p"]))
        close(current, d["holm"], "Holm")
    check([sum(r["holm"] < .05 and k.startswith(t) for k, r in contrasts.items())
           for t in ("0", "1")] == [1, 3], "adjusted counts")
    print(ev.count)


if __name__ == "__main__":
    verify()
