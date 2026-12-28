"""File-only cross-check of the empirical comparison, delivery and paired transport bounds."""
import math
import verify_extension as ev
from verify_extension import check, close, read, sha


def sources(items):
    for item in items:
        for k, v in item["sources"].items():
            check(sha(k) == v, k)


def comparisons(panel):
    rows = panel["comparisons"]
    check(len(rows) == 3, "comparisons")
    adjustment = 0.
    for i, tag in enumerate(sorted(rows, key=lambda key: rows[key]["p"])):
        a, b = tag.split("__")
        stats = rows[tag]
        for j, seed in enumerate((6101, 6102, 6103)):
            left, right = (panel["models"][k+"_"+str(seed)]["ce"] for k in (a, b))
            close(left-right, stats["seeds"][j], "paired")
        close(sum(stats["seeds"])/3., stats["delta"], "mean")
        n = stats["wins"]+stats["losses"]
        k = min(stats["wins"], stats["losses"])
        exact = min(1., 2*sum(math.comb(n, j) for j in range(k+1))/2**n)
        close(exact, stats["p"], "sign")
        adjustment = max(adjustment, min(1., (3-i)*exact))
        close(stats["holm"], adjustment, "Holm")


def transport():
    info = read("audience-coupling")
    sources([info])
    check(info["rows"] == 883 and 883 <= info["cells"] <= 216*883
          and len(info["models"]) == 7 and len(info["pairs"]) == 5, "transport scope")
    for entry in info["models"].values():
        close(-4.*math.log(entry["positive"]["upper"]), entry["lower"], "lower CE")
        close(-4.*math.log(-entry["negative"]["upper"]), entry["upper"], "upper CE")
        check(entry["lower"] <= entry["independent"]+1.e-10 and
              entry["independent"] <= entry["upper"]+1.e-10 and
              entry["upper"] <= entry["pooled"]+1.e-10, "Jensen")
    for key, pair in info["pairs"].items():
        a, b = [info["models"][k] for k in key.split("__")]
        close(a["independent"]-b["independent"], pair["independent"], "common draws")
        close(a["lower"]-b["upper"], pair["unlinked"][0], "decoupled")
        close(a["upper"]-b["lower"], pair["unlinked"][1], "decoupled")
        close(-4.*math.log(pair["ab"]["upper"]), pair["lower"], "minimum")
        close(4.*math.log(pair["ba"]["upper"]), pair["upper"], "maximum")
        check(pair["unlinked"][0]-1.e-10 <= pair["lower"] <= pair["independent"]+1.e-10
              and pair["independent"] <= pair["upper"]+1.e-10 <= pair["unlinked"][1]+2.e-10, "range")
        for r in (pair["ab"], pair["ba"]):
            close(max(0., r["upper"]-r["value"]), r["gap"], "fractional gap")
            check(r["gap"] < 1.e-10 and r["floor"] > 0., "accuracy")
            for z in r["history"]:
                close(z["numerator"]-z["trial"]*z["denominator"], z["value"], "LP witness")
                check(z["error"] < 1.e-11 and z["denominator"] >= r["floor"]-1.e-10
                      and z["value"] <= z["upper"]+1.e-11, "LP")
            close(min(z["trial"]+max(0., z["upper"])/r["floor"] for z in r["history"]),
                  r["upper"], "ratio enclosure")


def verify():
    tags = (("train", 56, 1008), ("cal", 8, 512), ("outer", 27, 883))
    master = read("audience-train")["source"]
    check(master["rows"] == 3*master["recordings"] == 22326 and
          sum(z["total"] for z in master["counts"].values()) == 212000, "votes")
    for name, n, size in tags:
        doc, table = read("audience-"+name), read("audience-"+name+"-bank")
        sources([doc, table])
        check(doc["source"] == master and doc["actors"] == n == table["people"] and
              doc["rows"] == size == table["rows"] == sum(table["counts"]) and
              doc["dimensions"]["order"] == [size, 8, 27] and
              doc["dimensions"]["votes"] == [size, 3, 6], "recordings")
        check(doc["order"] == ["FaceVote", "VoiceVote", "MultiModalVote"]
              and len(table["counts"]) == 16 and len(table["matched"]) == 4, "conditions")
    allocation = read("audience-allocation")
    trained = read("audience-freeze")
    report, live = read("audience-results"), read("audience-live")
    sources([allocation, trained, report, live])
    check(len(allocation["models"]) == 12 and len(trained["models"]) == 18, "fit count")
    for key, row in allocation["models"].items():
        close(row["value"]+row["gap"], row["upper"], "original objective")
        check(row["gap"] < 1.e-6 and row["error"] < 1.e-10 and max(row["budget"]) <= 15.+1.e-10,
              "allocation")
        if "feedback" in key:
            check(allocation["models"][key.replace("feedback", "single")]["value"]
                  <= row["upper"]+1.e-10, "shared subset")
    for key, row in trained["models"].items():
        check(len(row["gradients"]) == 48 and row["replay"] < 1.e-10
              and row["parameters"] == 8450 and len(row["weights"]) == 64, "network")
        for t, info in row["snapshots"].items():
            close(info["value"], info["forward" if "forward" in key else "ce"], "train criterion")
            check(info["error"] < 1.e-10 and sum(info["updated"].values()) <= 8450, "updates")
    for tag, n, size in tags[1:]:
        a, b = report["panels"][tag], live["panels"][tag]
        check(a["rows"] == size and a["people"] == n and a["matched"] ==
              read("audience-"+tag+"-bank")["matched"][-1], "panels")
        check(len(a["models"]) == 49 and a["models"].keys() == b["models"].keys(), "plans")
        for p in (a, b):
            comparisons(p)
            for key, r in p["models"].items():
                check(r["peak"] <= 15.+1.e-10 and 0. <= r["exact"] <= r["characters"] <= 1.+1.e-10
                      and len(r["trace"]) == 64, "delivery")
                close(sum(r["ordered"])/4., r["exact"], "whole text")
                close(sum(r["position"])/4., r["characters"], "position")
                close(r["text"], r["losses"][0], "text loss")
                scale = read("audience-train-bank")["scale"]
                for j in range(3):
                    close(.5*(r["physical"][j]/scale[j]+r["brier"][j]), r["losses"][j+1], "head")
                close(-4.*math.log(sum(math.exp(-v/4.) for v in r["stages"])/4.), r["ce"], "CE")
        for key, r in b["models"].items():
            close(r["ce"]-a["models"][key]["ce"], r["delta"], "rounded")
            check(r["seconds"] > 0. and 0 <= r["text_changes"] <= size*4, "receipt")
    check(live["rows"] == 49*(512+883) and live["stops"] == 4*live["rows"]
          and live["calls"] == 10*live["stops"] and live["characters"] == 8*live["stops"]
          and live["coordinates"] == 378*live["stops"] and live["elf"] == read("debit-build")["shared"],
          "Q24")
    transport()
    print(ev.count)


if __name__ == "__main__":
    verify()
