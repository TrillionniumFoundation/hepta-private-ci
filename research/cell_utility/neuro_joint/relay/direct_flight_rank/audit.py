from math import ceil
from statistics import median
from ..direct_flight.simulator import check, digest
from ..direct_flight_credit.replay import update
from ..direct_flight_stream.state import merge
from ..direct_flight_socket.protocol import diff
from ..direct_flight_delta.codec import combine
from .workers import frame, MODES


def reference(seeds, schedule):
    base = sum(seeds)
    seen = None
    states = [base]
    expected = {k: [[0, 0] for _ in range(7)] for k in MODES}
    for seq, batch in enumerate(zip(*schedule, strict=True), 1):
        if (seq-1) % 48 == 0:
            seen = [{} for _ in range(8)]
        local = [update(base, facts) for facts in batch]
        new = update(base, merge(batch))
        up = [v ^ base for v in local]
        merged, _, *down = combine(base, up)
        check(merged == new, "same merged snapshot")
        legacy = diff(base.to_bytes(48, "little"), new.to_bytes(48, "little"))
        for i in range(1, 8):
            cumulative = merge((seen[i], batch[i]))
            dirty = {k: v for k, v in cumulative.items() if v != seen[i].get(k)}
            seen[i] = cumulative
            for j in (0, 1):
                a, b = (dirty, up[i]) if j == 0 else (legacy, down[i])
                sizes = [len(frame(k, seq, a if k == "legacy" else b))+2 for k in MODES]
                check(sizes == sorted(sizes, reverse=True), "link guarantee")
                for k, size in zip(MODES, sizes, strict=True):
                    expected[k][i-1][j] += size
        base = new
        states.append(base)
    return digest(states), expected


def verify(records, expected, state):
    check(len(records) == 8 and all(r["states"] == state for r in records), "every published table")
    for i, (up, down) in enumerate(expected, 1):
        root = records[0]["links"][i]
        peer = records[i]["links"][0]
        check(root == [up, down, down+228, up+212, 579, 577], "root amounts")
        check(peer == [up, down, up+212, down+228, 577, 579], "peer amounts")
    a, b = [sum(v) for v in zip(*expected, strict=True)]
    return dict(tables=state, up=a, down=b, total=a+b+3080, common=3080, links=expected,
                confirmed=7*(579+577))


def timing(reports, times):
    def summary(waits):
        return [median(waits), sorted(waits)[ceil(len(waits)*.95)-1], sorted(waits)[ceil(len(waits)*.99)-1],
                max(waits)]
    return dict(launch=times, endpoint_setup=[v["setup"] for v in reports],
                endpoint_data=[v["data"] for v in reports],
                endpoint_complete=[v["complete"] for v in reports],
                cpu_data=sum(r["data"][1] for r in reports),
                cpu_complete=sum(r["complete"][1] for r in reports),
                cpu_codec=sum(r["clocks"][k][1] for r in reports for k in ("encode_data", "decode_data")),
                root_merge=reports[0]["clocks"].get("reducer"),
                rounds=[summary(v["waits"]) for v in reports])
