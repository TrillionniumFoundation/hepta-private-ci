"""The frozen 10-positive/14-rejection TV-law cohort; construction is explicit."""
from fractions import Fraction

__all__ = ["specifications", "InjectedCheckpointStop"]


class InjectedCheckpointStop(RuntimeError):
    pass


def specifications():
    """Construct exactly the previously frozen cases, without calling a solver."""
    def positive(name, counts, values, radius, beta=Fraction(1)):
        return dict(case_id=name, counts=tuple(counts), values=tuple(values),
            radius=radius, box=Fraction(1), beta=beta, initial_work={},
            expected="RETURN", stop_at=None)
    cases = [
        positive("P01", (7,), (Fraction(-1, 2),), Fraction(1, 3)),
        positive("P02", (3, 1), (Fraction(-1), Fraction(0)), Fraction(0), Fraction(0)),
        positive("P03", (1, 3), (Fraction(0), Fraction(-1)), Fraction(1)),
        positive("P04", (2, 0, 3),
                 (Fraction(-1), Fraction(-1, 2), Fraction(0)), Fraction(1, 3)),
        positive("P05", (1, 2, 0, 1),
                 (Fraction(-1, 2), Fraction(-1), Fraction(-1, 2), Fraction(0)),
                 Fraction(1, 4)),
        positive("P06", (1, 0, 2, 1), (Fraction(-1, 3),) * 4, Fraction(1, 2)),
        positive("P07", (0, 5, 0, 0),
                 (Fraction(0), Fraction(-1, 2), Fraction(-1), Fraction(0)),
                 Fraction(1, 10)),
    ]
    n, b, t = 1 << 40, (1 << 64) - 1, (1 << 4096) - 1
    cases.extend([
        positive("P08", (n - 1, 1), (Fraction(-1), Fraction(0)), Fraction(b - 1, b)),
        positive("P09", (1, 1),
                 (Fraction(-(t - 2), t - 1), Fraction(-(t - 1), t)), Fraction(1, 2)),
        positive("P10", (1,) * 256,
                 tuple(Fraction(-index, 255) for index in range(256)), Fraction(1, 7)),
    ])
    base = dict(cases[1], beta=Fraction(1), expected="ValueError")
    changes = [
        ("R01", dict(counts=(0, 0))),
        ("R02", dict(counts=(1 << 40, 1))),
        ("R03", dict(box=Fraction(0))),
        ("R04", dict(beta=Fraction(-1))),
        ("R05", dict(beta=Fraction(3))),
        ("R06", dict(values=(Fraction(-2), Fraction(0)))),
        ("R07", dict(radius=Fraction(3, 2))),
        ("R08", dict(radius=Fraction(1, 1 << 64))),
        ("R09", dict(stop_at=1, expected="InjectedCheckpointStop")),
        ("R10", dict(cases[4], stop_at=9, expected="InjectedCheckpointStop")),
        ("R11", dict(counts=(True, 1))),
        ("R12", dict(counts=(1,) * 257, values=(Fraction(0),) * 257)),
        ("R13", dict(values=(Fraction(-1, 1 << 4096), Fraction(0)))),
        ("R14", dict(initial_work={"occupied": 1}, expected="TypeError")),
    ]
    for name, change in changes:
        record = dict(base)
        record.update(change)
        record.update(case_id=name)
        record["initial_work"] = dict(record["initial_work"])
        cases.append(record)
    if (len(cases) != 24 or len({item["case_id"] for item in cases}) != 24
            or [item["case_id"] for item in cases[:10]] !=
               ["P%02d" % index for index in range(1, 11)]):
        raise AssertionError("fixed cohort specification identity")
    return tuple(cases)
