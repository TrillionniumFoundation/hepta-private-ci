"""Reproduce frozen results with exact nomination. Never write into evolution/."""
import argparse
import csv
import json
import tempfile
from pathlib import Path

from kern import HERE, LIMIT, build, digest
from replay import Credit, FIELDS, PINS, SRC, e, np, panel


def test_table(groups):
    result = []
    for name, rows in groups.items():
        v = np.array([np.array(r[-len(e.NAMES):])/r[2] for r in rows]).reshape(-1, 6, len(e.NAMES))
        for j in (0, 4, 5, 6):
            z = v[:, j-1] if j else v.mean(1)
            for i, key in enumerate(e.NAMES[1:], 1):
                d = z[:, 0] - z[:, i]
                n, mu = len(d), d.mean()
                se = d.std(ddof=1) / np.sqrt(n)
                p = e.t.sf((mu-.001)/se, n-1) if se else float(mu <= .001)
                result.append([name, j, key, n, mu, mu - e.t.ppf(1-.05/80, n-1)*se, p, 0])
    assert len(result) == 80
    previous = 0
    for i, row in enumerate(sorted(result, key=lambda x: x[-2])):
        previous = min(1, max(previous, (80-i)*row[-2]))
        row[-1] = previous
    return result


def fixture(f):
    # Equal rational gain but 0.3 and 0.1 + 0.2 have different representations.
    credit = Credit(f)
    scores = []
    for pair in ((0, 0), (3, 1), (0, 2)):
        raw = [*pair, *([0] * 14)]
        credit.update(10, raw, 0)
        scores.append(np.array(raw)/10)
    for local in (True, False):
        mark = credit.inspect(0, scores, local)
        assert mark.old == 1 and mark.exact == 0 and mark.ties == 2
    # Unequal lengths must be per-window rates, not pooled counts.
    credit = Credit(f)
    scores = []
    for n, a, b in ((10, 6, 0), (240, 0, 100)):
        raw = [a, b, *([0] * 14)]
        credit.update(n, raw, 0)
        scores.append(np.array(raw)/n)
    assert credit.inspect(0, scores, False).exact == 0
    assert credit.inspect(8, scores, False).exact == 1
    # Incumbent and its XOR edits precede smaller IDs on equal scores.
    credit = Credit(f)
    credit.update(20, [8] * 16, 5)
    scores = [np.full(16, 8/20 - 5/20)]
    for i in range(16):
        for local in (True, False):
            assert credit.inspect(i, scores, local).exact == i


def generate(tmp):
    f = build(tmp)
    fixture(f)
    results = dict(inputs=PINS, native_sha256=digest(tmp / "native.json"),
                   max_numerator=LIMIT, panels={})
    baseline, exact = {}, {}
    with (tmp / "changes.csv").open("w", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(FIELDS)
        for name in ("Weekly", "Daily"):
            result, old, after = panel(name, f, tmp, writer)
            baseline[name], exact[name] = old, after
            print(name, result["authors"], flush=True)
            results["panels"][name] = result
    with (SRC / "tests.csv").open() as fp:
        header, *archived = list(csv.reader(fp))
    old = test_table(baseline)
    new = test_table(exact)
    assert archived == [list(map(str, row)) for row in old]
    with (tmp / "tests.exact.csv").open("w", newline="") as fp:
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(new)
    original_pass = [r[:3] for r in old if r[5] > .001]
    assert original_pass == [r[:3] for r in new if r[5] > .001]
    assert original_pass == [r[:3] for r in old if r[-1] < .05]
    assert original_pass == [r[:3] for r in new if r[-1] < .05]
    results["tests"] = dict(passed=original_pass, changed=sum(int(x != y) for x, y in zip(old, new, strict=True)),
                            max_delta=float(max(abs(x[4]-y[4]) for x, y in zip(old, new, strict=True))),
                            original_holm=sum(int(x[-1] < .05) for x in old),
                            exact_holm=sum(int(x[-1] < .05) for x in new),
                            original_bonferroni=sum(int(x[5] > .001) for x in old),
                            exact_bonferroni=sum(int(x[5] > .001) for x in new))
    print(results["tests"])
    (tmp / "results.json").write_text(json.dumps(results, indent=2, sort_keys=True) + "\n")
    assert all(digest(SRC / p) == sha for p, sha in PINS.items())


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=HERE, prefix=".run-") as d:
        tmp = Path(d)
        generate(tmp)
        for name in ("accumulate.hepta", "choose5.hepta", "choose16.hepta", "native.json",
                     "changes.csv", "Weekly.exact.csv", "Daily.exact.csv", "tests.exact.csv",
                     "results.json"):
            source = (tmp / name).read_bytes()
            if args.generate:
                (HERE / name).write_bytes(source)
            assert source == (HERE / name).read_bytes(), name


if __name__ == "__main__":
    main()
