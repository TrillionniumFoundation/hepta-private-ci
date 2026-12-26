import json
from .run import HERE
from .protocol import MODES


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def display():
    print(read("results")["interruption"])
    for k, row in read("results")["modes"].items():
        print(k, "bytes", row["wire"], "packed evidence", row["peak_evidence_bytes"])
        print("peer and root outbound totals")
        for who in ("peer", "root"):
            print(who, {name: sum(v[who][name] for v in row["ledger"])
                        for name in ("sent", "headers", "bodies", "receipts")})
    for run in ("time", "time_repeat"):
        r = read(run)
        print(run, r["total"], r["load"])
        for k in MODES:
            e = r["modes"][k]
            s = e["summary"]
            print(k, "wall/socket/fork/steady/cpu ms",
                  *(round(v/1e6, 3) for v in (s["closed"][0], s["socketpairs"][0], s["forked"][0],
                                              e["steady_ns"], e["measured_cpu"])))
            print("throughput, round times", round(e["cold_per_s"], 2),
                  round(e["selected_per_s"], 2), e["coordinator_round_ns"])
            print("telemetry", sum(s["telemetry_payloads"]))
            print("CPU ms", {name: round(value/1e6, 3) for name, value in e["phase_cpu"]["phases"].items()})


if __name__ == "__main__":
    display()
