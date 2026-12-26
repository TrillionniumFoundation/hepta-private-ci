from .test_results import read


def display():
    for phase in ("training", "results"):
        result = read(phase)["summary"]
        print(phase, "cheapest feasible calls scans net")
        for name, row in result["methods"].items():
            print(name, *(row[k] for k in ("cheap", "feasible", "calls", "scans")), row["net_tenths"]/10)
    print("paired wins losses ties delta 95%")
    for alt, row in result["paired"]["against"].items():
        print(alt, *(row[k] for k in ("wins", "losses", "ties")),
              *(f"{row[k]:.6f}" for k in ("mean", "low", "high")))
    for split in ("date", "profile", "reverse"):
        for key, detail in result[split].items():
            print(split, key, detail["requests"], *(detail["methods"][k]["cheap"]
                  for k in ("direct", "transfer", "trained", "union")))
    for phase in ("train", "held"):
        for rep in ("", "_repeat"):
            detail = read(phase+"_time"+rep)
            print(phase+rep, detail["total"], detail.get("fit_both_and_verify"))
            for method in ("direct", "transfer", "gate"):
                if method not in detail:
                    continue
                for component in ("search", "filter", "decision", "end_to_end"):
                    if component in detail[method]:
                        ms = detail[method][component]
                        print(method, component, *(round(ms[k]["total_ns"]/1e6, 3) for k in ("wall", "cpu")),
                              round(ms["wall"]["median_ns"]/1000, 3), round(ms["wall"]["p95_ns"]/1000, 3))


if __name__ == "__main__":
    display()
