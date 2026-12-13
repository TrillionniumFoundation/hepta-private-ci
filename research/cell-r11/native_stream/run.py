"""Audit every transition with independent arithmetic and online.policy callbacks."""
import argparse
import collections
import csv
import gzip
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from kernels import ROLES

HERE = Path(__file__).resolve().parent
NAMES = ["gate", "guard", "inherited", "cumulative", "recent", "context", "gate_only"]
PANELS = ("route", "hour49", "hour97", "hour193")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_panel(circuit, online, panel, child):
    target = circuit / (panel + ".csv")
    data_path = circuit / (panel + ".json.gz")
    data = json.loads(gzip.decompress(data_path.read_bytes()))
    with target.open() as handle:
        frozen = iter(list(csv.DictReader(handle)))
    counters = collections.Counter()
    hit_counts = collections.Counter()
    authors = [0] * 4
    sha = hashlib.sha256()
    min_bal = 1
    max_bal = 1

    def call(msg):
        child.stdin.write(msg + "\n")
        child.stdin.flush()
        output = child.stdout.readline()
        assert output, msg.split()[0]
        sha.update((msg + "\n" + output).encode())
        return json.loads(output)

    for group, name, windows in data:
        past = [0] * 4
        assert call("reset") == past
        traces = []
        expected = []
        for j, (n, packed, train, gap) in enumerate(windows, 1):
            counters["windows"] += 1
            author = call(f"open {n} {gap} {train}")
            assert author == past.index(max(past))
            authors[author] += 1
            rows = bytes.fromhex(packed)
            history = bytes.fromhex(train)
            counters["initial_labels"] += len(history)
            phase = collections.Counter()
            for i, y in enumerate(history):
                for p in online.PERIODS:
                    phase[p, i % p] += 1 if y else -1
            scores = [0] * 16
            contextual = [[0] * 16 for _ in range(4)]
            ring = collections.deque(maxlen=32)
            credit = [0] * len(NAMES)
            balance = 1
            for t, record in enumerate(rows):
                raw = record & 127
                # No label or subsequent observation reaches the worker until this reply.
                ctx, bands, votes, before, actions = call(f"see {raw}")
                pos = len(history) + gap + t
                branch = [phase[p, pos % p] for p in online.PERIODS]
                base = [(raw >> i) & 1 for i in range(6)]
                maj = int(sum(base) > 3 or (sum(base) == 3 and base[-1]))
                other = [int(v > 0) if v else maj for v in branch]
                assert votes == base + other and ctx == 2 * (raw >> 6) + maj
                assert bands == [s + 1024 for s in branch] and before == balance
                if t == n:
                    locked = scores.copy()
                    gate = locked[:6].index(max(locked[:6]))
                if t >= n:
                    counters["decisions"] += 1
                    recent = list(map(sum, zip(*ring))) if ring else [0] * 16
                    matching = [s + 2 * z for s, z in zip(scores, contextual[ctx])]
                    methods = [votes[r.index(max(r))] for r in (scores, recent, matching, locked)]
                    r, d = base[gate], methods[author]
                    assert actions == [r, d if balance else r, d, *methods]
                    counters["zero_balance"] += before == 0
                    counters["overridden"] += actions[1] != d
                    counters["different_from_gate"] += actions[1] != r
                    traces.append((raw, branch, votes, ctx, author, past, methods, actions[1],
                                   balance, gate))
                else:
                    counters["calibration"] += 1
                    assert not actions
                y = record >> 7
                returned = call(f"label {y}")
                if actions:
                    credit = [s + int(a == y) for s, a in zip(credit, actions)]
                    balance = 1 + credit[1] - credit[0]
                    min_bal = min(balance, min_bal)
                    max_bal = max(balance, max_bal)
                    assert balance >= 0
                for p in online.PERIODS:
                    phase[p, pos % p] += 1 if y else -1
                reward = [int(a == y) for a in votes]
                ring.append(reward)
                for i, hit in enumerate(reward):
                    scores[i] += hit
                    contextual[ctx][i] += hit
                assert returned == [balance, scores, contextual[ctx], list(map(sum, zip(*ring))), credit]
            m = len(rows) - n
            past = [x + (y * 1_000_000) // m for x, y in zip(past, credit[-4:])]
            assert call("close") == past
            hit_counts.update(dict(zip(NAMES, credit)))
            expected.append([j, m, author, *credit])
        # Run the original policy independently only after the worker's entire series.
        exact = []
        def record_reference(*args):
            exact.append(args[:10])
        source = list(online.policy(windows, recorder=record_reference))
        assert exact == traces and len(expected) == len(source)
        for want, row in zip(expected, source, strict=True):
            assert [*row[:3], *[row[3 + online.NAMES.index(k)] for k in NAMES]] == want
            reference = next(frozen)
            assert reference["cluster"] == group and reference["series"] == name
            assert [int(reference[x]) for x in ("window", "n", "author", *online.NAMES)] == row
    assert next(frozen, None) is None
    return dict(inputs={p.name: digest(p) for p in (target, data_path)}, series=len(data),
                counters=dict(counters), hits=dict(hit_counts), authors=authors,
                wallet_range=[min_bal, max_bal], transcript_sha256=sha.hexdigest())


def main():
    if not __debug__:
        raise SystemExit("Run without -O")
    parser = argparse.ArgumentParser()
    parser.add_argument("--circuit", type=Path, default=HERE.parent / "circuit")
    parser.add_argument("--hia", type=Path, default=HERE.parents[1] / "cell-r10/hia")
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    src = args.circuit / "online.py"
    assert digest(src) == "38f23767e64c5315b9ad78e58d54a599a9a3da4c663c9a4a1db0757a373d1ea6"
    spec = importlib.util.spec_from_file_location("online", src)
    online = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(online)
    results = dict(online_sha256=digest(src), roles=ROLES, panels={})
    with tempfile.TemporaryDirectory() as temp:
        output = Path(temp)
        child = subprocess.Popen(
            [sys.executable, "-B", str(HERE / "stream.py"), str(args.hia.resolve()), temp],
            text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd=temp)
        with child:
            assert child.stdout.readline() == "ready\n"
            for p in output.iterdir():
                if p.suffix in (".json", ".hepta"):
                    if args.generate:
                        (HERE / p.name).write_bytes(p.read_bytes())
                    assert p.read_bytes() == (HERE / p.name).read_bytes()
            results["native_sha256"] = digest(output / "native.json")
            for panel in PANELS:
                result = run_panel(args.circuit, online, panel, child)
                results["panels"][panel] = result
                print(panel, result, file=sys.stderr, flush=True)
            child.stdin.write("quit\n")
            child.stdin.flush()
            assert child.wait() == 0
    report = json.dumps(results, indent=2, sort_keys=True) + "\n"
    target = HERE / "results.json"
    if args.generate:
        target.write_text(report)
    assert report == target.read_text()
    print(report, end="")


if __name__ == "__main__":
    main()
