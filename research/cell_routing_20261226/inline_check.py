"""Independent consistency checks on matched-call and inlined HIA workloads."""
from itertools import permutations
import json
from pathlib import Path
from statistics import median

from fp_verify import timings
from inline_training import WORD, INLINE, ORDER, ORDERS
from word_route_check import read, digest, NATIVE, DATA
from word_training_check import verify, RESULT as PREVIOUS
from sequence_trial import need

HERE = Path(__file__).resolve().parent
ROUTE = "7b77be62619692a8aa904377e8e907f4f1cc9d39dd7cbc6ff5461cdaf8982589"
TRAIN = "4a5a01eb27f02ddd79b0a02602b35281bd2f9672cee1bed24dbd61cc51dd49da"


def route():
    wide = read("word_images.json", WORD)
    built = read("inline_images.json", INLINE)
    old = read("word_route.json", DATA)
    now = read("inline_route.json", ROUTE)
    need(built["compiler"] == NATIVE and built["script"] == digest(HERE/"inline_build.py"),
         "compiler identity")
    need(built["sites"] == dict(sequence=dict(fp64_put=15, fp64_read=11, read_work=19),
         arithmetic=dict(fp64_put=4, fp64_read=2), route=dict(fp64_read=17, fp64_put=1)), "sites")
    need(built["plan"] == ORDER == now["plan"] and now["base"] == built["parent"] == WORD
         and now["images"] == INLINE and now["prior"] == old["prior"], "lineage")
    for v in (built, now):
        need(not v["production"] and not v["settlement"], "scope")
    for k, v in built["programs"].items():
        before = wide["programs"][k]
        need(v["linker"] == before["linker"] and v["instructions"] == before["instructions"] and
             (v["image"] == before["image"]) == (k == "unaligned"), "objects")
    for k, v in now["scripts"].items():
        need(digest(HERE/k) == v, k)
    need(now["unaligned"] == 256 and now["checks"] == old["checks"] and
         now["arithmetic"] == dict(old["arithmetic"], image=built["programs"]["arithmetic"]["image"]),
         "probe")
    orders = ["".join(v) for v in permutations("WCI")]
    slots = {k: [0, 0, 0] for k in "WCI"}
    gains = []
    for j, (x, p) in enumerate(zip(now["rows"], old["rows"], strict=True)):
        need(all(x[k] == p[k] for k in ("index", "output", "sequences", "batches", "targets")), "packet")
        need(x["order"] == "".join(orders[j%6:]+orders[:j%6]), "permutation")
        total = dict.fromkeys("WCI", 0)
        for i, (k, ns) in enumerate(zip(x["order"], x["ns"], strict=True)):
            need(type(ns) is int and ns > 0, "clock")
            total[k] += ns
            slots[k][i%3] += ns
        gains.append(total["W"]/total["I"])
    single = {k: sum(v)/6 for k, v in slots.items()}
    return dict(panels=len(gains), accelerated=sum(g > 1 for g in gains), slot_ns=slots,
                per_pass_ns=single, wide_over_inline=single["W"]/single["I"],
                inline_over_c=single["I"]/single["C"],
                gain_by_position=[a/b for a, b in zip(slots["W"], slots["I"], strict=True)])


def training():
    verify()
    old = read("word_training.json", PREVIOUS)
    new = read("inline_training.json", TRAIN)
    built = read("inline_images.json", INLINE)
    need(new["plan"] == ORDER and new["variant"] == INLINE and new["design"] == digest(HERE/"inline_training.py")
         and new["inline"] == built["programs"]["sequence"]["image"], "binding")
    for k in ("active", "stock", "settlement", "short", "images", "prior", "hardware", "wide",
              "initial", "strict", "torch"):
        need(new[k] == old[k], k)
    results = []
    costs = dict.fromkeys("ABC", 0)
    for i, (x, p) in enumerate(zip(new["rows"], old["rows"], strict=True)):
        need(all(x[k] == p[k] for k in ("index", "config", "observed", "order")) and
             x["order"] == ORDERS[i%6], "fingerprint")
        total = dict.fromkeys("ABC", 0)
        for k, v in zip(x["order"], x["ns"], strict=True):
            need(len(v) == 3 and all(type(n) is int and n > 0 for n in v), "epoch")
            total[k] += sum(v)
            costs[k] += sum(v)
        results.append(total["B"]/total["C"])
    return dict(configurations=len(results), accelerated=sum(g > 1 for g in results),
                min_median_max=[min(results), median(results), max(results)],
                per_pass_ns={k: v/2 for k, v in costs.items()}, groups=timings(new["rows"]),
                wide_over_inline=costs["B"]/costs["C"], inline_over_c=costs["C"]/costs["A"])


def check():
    return dict(plan=ORDER, route=route(), train=training(), production=False, settlement=False)


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, allow_nan=False, separators=(",", ":")))
