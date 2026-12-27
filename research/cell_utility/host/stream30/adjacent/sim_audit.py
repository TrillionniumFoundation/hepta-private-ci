"""No SDK. Verify simulated split, equal outputs and the isolated teaching effect."""
from .audit import check, read


def validate(data):
    check(data["checks"] == [True]*8 and data["sdk"] == "0.30.0")
    check(len(data["results"]) == 44 and len(data["cells"]) == 22)
    totals, cells, sizes = {}, {}, {}
    for name, values in data["cells"].items():
        layer, mode = name.split("_")
        check(set(values) == {"single0", "single1", "wide0", "wide1", "wide2"})
        agg = {}
        for part, row in values.items():
            m = dict(zip(data["parts"], row, strict=True))
            check(m["used"] == m["misses"]+m["matched"] == m["batches"]*(part[-1] != "0"))
            check(m["matched"] <= m["early"] <= m["n"])
            check(m["gain"] == 2*m["matched"]-m["early"])
            check(m["n"] >= m["batches"]*(1+part.startswith("wide")))
            check(m["positive"] >= m["batches"]*int(part[-1]))
            if part[-1] != "2":
                check(m["positive"] == m["batches"]*int(part[-1]))
            if mode == "Q":
                check(m["matched"] == m["early"] == m["used"] == m["expanded"]+m["extra"])
                check(not m["second"])
            elif mode == "I":
                check(m["used"] == m["expanded"]+m["extra"])
            else:
                check(m["extra"] == m["misses"])
            if mode == "F" and part.startswith("wide"):
                check(not m["early"])
            if mode == "J":
                check(m["early"] == m["batches"])
            size = tuple(m[k] for k in ("batches", "n", "positive", "used", "rows"))
            check(size == sizes.setdefault((layer, part), size))
            agg[part] = m
        cells[layer, mode] = agg
    for label, v in data["results"].items():
        layer, order, mode = label.split("_")
        check(layer in ("first", "repeat") and order in ("0", "1") and mode in "LRIHTUXFJGQ")
        row = dict(zip(data["columns"], v, strict=True))
        check([row[k] for k in ("n", "positive", "filled", "rows")] ==
              ([53, 32, 26, 117] if layer == "first" else [109, 85, 75, 284]))
        for col in data["parts"][:9]:
            check(row[col] == sum(g[col] for g in cells[layer, mode].values()))
        check(row["count_time"] <= row["delivery_time"] <= row["wall"])
        check(row["first_cpu"]+row["second_cpu"] <= row["desk_cpu"])
        row["cpu"] = row["host_cpu"]+row["desk_cpu"]+row["reader_cpu"]
        row["bytes"] = row["desk_bytes"]+row["reader_bytes"]
        totals[layer, int(order), mode] = row
    for layer in ("first", "repeat"):
        for part in cells[layer, "F"]:
            other = "L" if part.startswith("single") else "R"
            check(cells[layer, "F"][part] == cells[layer, other][part])
            other = "L" if part.startswith("single") else "H"
            check(cells[layer, "G"][part] == cells[layer, other][part])
    return totals, cells


if __name__ == "__main__":
    rows, groups = validate(read("simulation"))
    print("stage order mode coverage missed rereads CPU_ms wall_ms pipe_B")
    for name, row in sorted(rows.items()):
        print(*name, row["matched"], row["filled"]-row["matched"], row["extra"],
              round(row["cpu"]/1e6, 3), round(row["wall"]/1e6, 3), row["bytes"])
