"""Post-hoc leave-one-day accounting on published paths. Decisions are held fixed."""
from .report import read
from ..direct_flight_stream.state import DAYS


def summary():
    observed = read("selection")["observed"]
    ex = read("results")["experiment"]
    order = ex["order"]
    fixed = order.index(4)
    matrix = []
    for placement, row in zip(observed["panels"][1:], ex["rows"][1:], strict=True):
        series = []
        for k, daily in zip(placement["primary"]["periods"], row["daily"], strict=True):
            selected = daily[order.index(k)]
            reference = daily[fixed]
            series.append((selected[2]-reference[2], selected[3]-reference[3]))
        assert sum(10000*w-b for w, b in series) == row["policies"]["primary"][2]-row["controls"]["k4"]
        matrix.append(series)
    total = sum(10000*w-b for row in matrix for w, b in row)
    for date, values in zip(DAYS, zip(*matrix, strict=True), strict=True):
        hits = sum(a for a, _ in values)
        wire = sum(b for _, b in values)
        print(date, "added hits", hits, "added bytes", wire,
              "mean margin excluding this date", (total-10000*hits+wire)/160000)


if __name__ == "__main__":
    summary()
