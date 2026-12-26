"""Cross-check preserved qualification artifacts without reading any external service."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

CSV = "670a47f8c76eb5de5936354a4c5de70ce5d5da76e2483c9df3884030aded8016"
VIEWS = "a262acf21b8d507a089b265a49873be8850d9143ecd821ef811e1a0387804f46"
PRIOR = "0ec2c521409d26c995c751f226d888a71056ba3c15248a31d4920e7f542566cb"
MEM = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"
READ = "action.read"
ALT = "action.read.alternate"
PHASES = ("issue", "first", "fallback", "settle", "redeliver")
Q = 1 << 24


def check(value, reason):
    if not value:
        raise ValueError(reason)


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def load(file):
    return json.loads(file.read_bytes())


def log_terminal(file, passed):
    rows = re.findall(rb"(\d+) tests? run: (\d+) passed(?: \(\d+ slow\))?, (\d+) skipped", file.read_bytes())
    check(len(rows) == 1, file.name)
    n, k, skipped = map(int, rows[0])
    check(n == k == passed and n + skipped == 406, "failure or wrong suite")
    return digest(file)


def native(root):
    prior = root / "hia"
    check(digest(prior / "decay_build.json") ==
          "20afbcccd2c53f7e607ae4cc7181755e020f515e5b9eea126838abc7ee55ad89", "module pins")
    build = load(root / "buildA.json")
    expected = load(prior / "decay_build.json")
    for k in ("compiler", "modules"):
        check(build[k] == expected[k], "HIA build")
    assets = {"memory.so": MEM,
              "mem_pair_native.py": "7f7e756e5c84702ea96a10aef6588ed1b8e3712b1f37b873c7a2cc3df5cebf38",
              "forecast_native.py": "b246c18ef90b7af5ad3433dc8d9e66adb99b8d5b7a3738118188959849bd9f0f"}
    for n, m in build["modules"].items():
        assets[n + ".so"] = m["shared_sha256"]
    a = root / "labA"
    for n, h in assets.items():
        check(digest(a / n) == h, n)
        if n.startswith(("forecast_", "decay_")):
            check(digest(a / "cold" / n) == h, "cold " + n)
    report = load(root / "labA-cold.json")
    producer, replay = report["producer"], report["replay"]
    files = [p for p in a.rglob("*") if p.is_file()]
    check({p.relative_to(a).as_posix(): digest(p) for p in files} == producer["files"]
          and sum(p.stat().st_size for p in files) == producer["bytes"], "native inventory")
    prepared = producer["prepared"]
    check(prepared == load(a / "PREPARED.json") and replay == load(a / "cold/REPLAY.json"), "cold files")
    check(prepared["same_committed_readset"] is True and prepared["anchors"] == [5, 7], "anchors")
    check(prepared["confidence_q32"] == [2172339200, 2172339200, 2121681920]
          and prepared["selected"] == [READ, READ, ALT], "change")
    check(prepared["memory_calls"] == len(producer["mem"]) == 7, "memory")
    check(producer["prediction"]["count"] == dict(term=405, sum=54, vote=3, update=18), "arithmetic")
    check(replay["updates"] == 2 and all(prepared[k] == replay[k] for k in ("heads", "checkpoints")),
          "cold reconstruction")
    pair = load(root / "tag_paired/RESULT.json")
    mem = load(root / "tag_mem/RESULT.json")
    for r, calls in ((pair, 20), (mem, 18)):
        check(r["status"] == "PASS" and r["actual_f0_calls"] == calls
              and r["consumer_f0_calls"] == 0, "native consumer")
    proc = pair["processes"]
    check(len(proc) == len({r["pid"] for r in proc}) == 12, "cold PIDs")
    check(all(r["success"] is True and r["exit_code"] == 0 for r in proc), "child process")
    panels = [[c["case"], c["sparse_observation"], c["mem_value_q24"], c["selected"]] for c in pair["cases"]]
    check(panels == [["sparse_low", 1, Q//2, ALT], ["sparse_high", 3, Q//2, READ],
                     ["mem_low", 2, Q//4, ALT], ["mem_high", 2, 3*Q//4, READ]], "paired changes")
    check(Counter((r["case"], r["role"]) for r in proc) ==
          Counter((c[0], role) for c in panels for role in ("producer", "consumer", "duplicate")), "roles")
    for row, action in zip(mem["cases"], [READ, ALT], strict=True):
        check(row["consumer_native_calls"] == row["unknown_f0_attempts"] == 0
              and row["confirmed_f0_calls"] == 9, "MEM accounting")
        for trial in ("first", "duplicate"):
            observe = row[trial]["evaluator_observed"]
            check(row[trial]["selected"] == action and [x["selected"] for x in observe] == [action],
                  "selected evaluation")
    return dict(compiler=build["compiler"], linker=build["linker"], assets=assets,
                files=len(producer["files"]), bytes=producer["bytes"], calls=producer["prediction"]["count"],
                confidence=prepared["confidence_q32"], actions=prepared["selected"], replay_updates=2,
                mem_calls=7, composite_cases=panels, composite_processes=len(proc), consumer_calls=0,
                composite_f0_calls=pair["actual_f0_calls"], single_f0_calls=mem["actual_f0_calls"])


def months(raw, hand, previous):
    costs = Counter()
    cells = Counter()
    receipts = []
    for r in (raw, hand, previous):
        check(r["csv"] == CSV and r["inputs"] == VIEWS and r["training"] == previous["training"],
              "training or panel")
        check(len(r["records"]) == 24, "coverage")
    for multi in zip(raw["records"], hand["records"], previous["records"], strict=True):
        b = multi[0]
        for other in multi[1:]:
            check(all(b[k] == other[k] for k in ("rows", "scalar", "calls", "memory")), "order or work")
        t = len(b["rows"])
        check(0 < t <= 10 and (t == 10 or b["rows"][-1][2] is None), "early stop")
        v = 0
        for i, (f, w, y, frozen, live, c, u, n) in enumerate(b["rows"]):
            check(f in (1, 2, 3) and y in (0, 1, None) and 0 <= w <= Q, "row")
            check(c in (0, 1) and u in (0, 1) and n == 1 + int(u != y), "read cost")
            check(y is not None or i == t-1, "continued after pending")
            if i:
                check(f == 1 + 2*b["rows"][i-1][2], "time")
            costs["attempted"] += 1
            costs["actual"] += n
            costs["verified"] += int(y is not None)
            costs["pending"] += int(y is None)
            v += int(y is not None)
            q = int(2*w >= Q)
            for name, value, action in (("live", live*4, u), ("frozen", frozen*4, c), ("latest", w, q)):
                check(0 <= value <= Q and (value*2 == Q or action == int(value*2 > Q)), "vote")
                costs[name + "_reads"] += 1 + int(action != y)
                if y is not None:
                    costs[name + "_hits"] += int(action == y)
                    costs[name + "_loss"] += (value-y*Q)**2
            if u != q:
                cells["changed"] += 1
                cells["pending" if y is None else "good" if u == y else "bad"] += 1
            receipts.append([f, w, y, frozen, live, c, u, n])
        check((b["memory"], b["calls"]) == (1+4*t, 2*t+v), "invocations")
        check(b["scalar"] == dict(term=270*t, sum=36*t, vote=2*t, update=9*v), "scalar")
        costs.update(memory=b["memory"], calls=b["calls"], scalar=sum(b["scalar"].values()))
    check(costs["actual"] == costs["live_reads"] == 269, "bill")
    check(costs["live_reads"] - costs["latest_reads"] == cells["bad"] - cells["good"], "difference")
    return costs, cells, sha256(json.dumps(receipts, separators=(",", ":")).encode()).hexdigest()


def review(root):
    ref = root / "hia/read_v2_log.json"
    check(digest(ref) == PRIOR and digest(root / "uci381.csv") == CSV, "reference")
    logs = {name: log_terminal(root / name, n) for name, n in
            (("scope_full", 394), ("host_c", 9), ("labA-cold.log", 1), ("labA-forecast.log", 1),
             ("evidence_mem.log", 1), ("evidence_paired.log", 1))}
    raw, hand, score = [load(root / name) for name in ("raw_P1.json", "handoff_H1.json", "scored_P1.json")]
    check(score["log"] == digest(root / "raw_P1.json") and raw["intent_format"] == "HRA2", "score log")
    costs, switch, rows = months(raw, hand, load(ref))
    for k in ("attempted", "verified", "pending", "memory", "calls", "scalar"):
        check(costs[k] == score["counts"][k], k)
    methods = {}
    for k in ("latest", "live", "frozen"):
        m = score["methods"][k]
        check((m["reads"], m["hits"], m["squared_q48"]) ==
              (costs[k+"_reads"], costs[k+"_hits"], costs[k+"_loss"]), "price or loss")
        check(m["brier"] == m["squared_q48"]/(costs["verified"]*Q*Q), "Brier")
        methods[k] = m
    passed = costs["verified"] >= 216 and all(
        methods["live"][k] < methods[c][k] for c in ("latest", "frozen") for k in ("reads", "squared_q48"))
    check(passed == score["passed"], "gate")
    check(len(raw["batches"]) == 4, "batches")
    for i, b in enumerate(raw["batches"]):
        stem = root / "readTrialP1" / f"batch{i}"
        check(b["status"] == 0 and b["start"] == 6*i and b["end"] == 6*(i+1)
              and b == load(stem / "BATCH.json") and b["log"] == log_terminal(stem.with_suffix(".log"), 1),
              "batch log")
    events = hand["phases"]
    check(len(events) == len({r["pid"] for r in events}) == 50, "process count")
    times = Counter()
    folder = root / "fivePhaseH1"
    for n, r in enumerate(events):
        i, phase = n//5, PHASES[n%5]
        active = [j for j, a in enumerate(hand["records"]) if i < len(a["rows"])]
        stem = f"{i}.{phase}"
        base = folder / "commands"
        owner = load(folder / "state" / (stem + ".json"))
        check(owner == dict(index=i, phase=phase, blocks=active, pid=r["pid"]), "phase body")
        check(r == dict(**load(base / (stem + ".json")), active=len(active), pid=r["pid"])
              and r["status"] == 0 and (r["index"], r["phase"]) == (i, phase)
              and r["log"] == log_terminal(base / (stem + ".log"), 1), "phase receipt")
        times[phase] += r["elapsed_ns"]
    check(hand["pins"]["files"] == 24 and hand["pins"]["bytes"] == (24+costs["attempted"])*112, "pins")
    files = [p for p in folder.rglob("*") if p.is_file()]
    check((len(files), sum(p.stat().st_size for p in files)) ==
          (hand["all_files"]["files"], hand["all_files"]["bytes"]), "artifact counts")
    fingerprints = {p: digest(root / p) for p in ("labA-cold.json", "tag_mem/RESULT.json",
                    "tag_paired/RESULT.json", "raw_P1.json", "scored_P1.json", "handoff_H1.json",
                    "buildA.json", "check_c")}
    return dict(native=native(root), logs=logs, source_sha256=CSV, input_sha256=VIEWS,
                prior_sha256=PRIOR, artifacts=fingerprints, methods=methods, passed=passed,
                counts=score["counts"], omitted=240-costs["attempted"], changed_vs_latest=switch,
                rows_sha256=rows, processes=len(events), elapsed_ns=times, elapsed_total_ns=sum(times.values()),
                command_ns=[b["elapsed_ns"] for b in raw["batches"]], handoff=hand["all_files"],
                handoff_mem_ns=sum(q["mem_ns"] for q in hand["records"]), pins=hand["pins"])


if __name__ == "__main__":
    print(json.dumps(review(Path(sys.argv[1])), indent=2, sort_keys=True))
