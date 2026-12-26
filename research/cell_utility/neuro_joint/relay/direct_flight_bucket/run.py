from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_flight.run import elapsed, tick
from ..direct_flight.simulator import check, digest, encode
from ..direct_flight_bound.run import dependencies
from ..direct_flight_factor.run import HERE as FACTOR, lock as factor_lock
from ..direct_flight_retry.run import HERE as RETRY, lock as retry_lock, provider
from ..direct_flight_delta.synthetic import bind
from ..direct_flight_delta.kernel import Native
from ..direct_flight_rank.audit import timing
from ..direct_flight_rank.run import HERE as RANK, lock as rank_lock
from ..direct_flight_mux.run import HERE as MUX, lock as mux_lock
from ..direct_flight_mux.replay import lock as replay_lock
from .bucket import certificate, ORDERED
from .replay import perform, warm
from .workers import launch

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py", "PLAN.md", "PROOF.md", "bucket.py", "replay.py", "run.py", "workers.py",
         "test_bucket.py", "test_stream.py", "../direct_flight_mux/replay_source.json",
         "../direct_flight_mux/replayed.json", "../direct_flight_factor/selection.json",
         "../direct_flight_rank/source.json", "../direct_flight_fused/channel.py",
         "../direct_flight_stream/online.py", "../direct_flight_delta/synthetic.json")
RUNS = [(mode, op) for op in ("c", "hia") for mode in ORDERED]


def lock():
    return {k: sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def verify(reports, states, expected):
    tables = digest(states)
    check(len(reports) == 8 and all(r["states"] == tables for r in reports), "all installed")
    links = []
    for cell in range(1, 8):
        root = reports[0]["links"][cell]
        peer = reports[cell]["links"][0]
        up, down = root[:2]
        check(root == [up, down, down+226, up+214, 147, 145], "root counter")
        check(peer == [up, down, up+214, down+226, 145, 147], "peer counter")
        links.append([up, down])
    a, b = [sum(v) for v in zip(*links, strict=True)]
    check([a, b] == expected[:2] and a+b+3080 == expected[-1], "same directional accounting")
    return dict(links=links, tables=tables, up=a, down=b, common=3080, total=a+b+3080, confirmed=7*(147+145))


def run(repo, order, clock):
    t = tick()
    source = lock()
    check(order in ("0", "1") and source == json.loads((HERE/"source.json").read_bytes()), "source")
    dependencies()
    check(retry_lock() == json.loads((RETRY/"source.json").read_bytes()), "retry")
    check(rank_lock() == json.loads((RANK/"source.json").read_bytes()), "rank")
    check(mux_lock() == json.loads((MUX/"source.json").read_bytes()), "coding")
    saved = json.loads((MUX/"replayed.json").read_bytes())
    selected = json.loads((FACTOR/"selection.json").read_bytes())
    check(saved["source"] == replay_lock() and selected["source"] == factor_lock(), "previous")
    reverse = bool(int(order))
    output = dict(source=source, prior=digest(saved), certificate=certificate())
    with TemporaryDirectory() as tmp:
        calls, meta, startup = bind(Path(tmp))
        check(meta == json.loads((HERE/"../direct_flight_delta/synthetic.json").read_bytes())["source"],
              "native images")
        native = {k: Native(calls[k]) for k in ("c", "hia")}
        times = dict(reverse=int(reverse), build=startup, units="ns [wall,cpu]")
        for name in ("original", "exchanged"):
            clocks = times.setdefault(name, {})
            src = provider(repo, name, reverse, False, clocks.setdefault("harness", {}))
            seeds = warm(src, clocks.setdefault("warm_replay", {}))
            report, (states, changes) = perform(src, reverse, selected[name]["observed"],
                                                saved[name]["report"], clocks)
            physical = src.accounting()
            check(physical == saved[name]["physical"], "identical search scope")
            physical.update(warm_replay=252, warm_scans=src.setup["scans"], total_calls=physical["calls"]+252,
                            total_scans=physical["scans"]+src.setup["scans"])
            ledger = {}
            for mode, op in reversed(RUNS) if reverse else RUNS:
                reports, measured = launch(seeds, changes, mode, reverse, native[op], name)
                row = verify(reports, states, report["original"][0][mode])
                check(mode not in ledger or ledger[mode] == row, "matching ledgers")
                ledger[mode] = row
                clocks.setdefault("process", {})[mode+"_"+op] = timing(reports, measured)
            output[name] = dict(physical=physical, report=report, inputs=digest([seeds, changes]), ledger=ledger)
    times["total"] = elapsed(t)
    Path(clock).write_bytes(encode(times)+bytes([10]))
    return output


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv) == 1 else run(*sys.argv[1:])).decode())
