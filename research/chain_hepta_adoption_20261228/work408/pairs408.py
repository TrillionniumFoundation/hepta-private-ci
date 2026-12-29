"""Optional incremental replay with pinned P409, all three pairs and all 24 switch orders."""
from itertools import permutations
from pathlib import Path
import json
import runpy
import sys

HERE = Path(__file__).resolve().parent
P = runpy.run_path(str(HERE / "replay408.py"))
check, sha = P["check"], P["sha"]
SCRIPT = "892787e5ce2a32cb11002dd0e5aba465fd02ae8fbb985d59e517b81ea9878776"
INDEX = "2a4001310e1b9142a3909e68f9a026832496e012b7af63cb72e0df473431791a"


def attempt(m, folder, pins, roles, order, policy):
    idx = (folder/"index.bin").read_bytes()
    packages = {r:(folder/(r+".pkg")).read_bytes() for r in roles}
    receiver = m["Receiver"](idx, INDEX)
    io = []

    class Observed:
        size = receiver.size
        total_sha256 = receiver.total_sha256

        def read(self, offset, n):
            data = receiver.read(offset, n)
            io.append(n)
            return data

    def ensure(start, length):
        mask = 0
        for stripe, live, needed in receiver.missing(start, length):
            check((live, needed) == (7, 2), "fresh stripe")
            mask |= 1 << stripe
        if mask:
            for role in roles:
                request = receiver.request(role, mask)
                receiver.accept(m["serve"](packages[role], request), request)

    reader = P["Reader"].from_receiver(Observed(), *P["args"](pins))
    check(not io and not reader.complete and reader.current() is None, "no eager read")
    earlier, waits, milestones = [], [], []
    for number in order:
        if policy == "known_prefix":
            # Prior knowledge of the format of this specific archive, not an HRS1 rule.
            ensure(0, [1383, 1772, 2090, 2899][number-1])
        if policy == "whole":
            ensure(0, receiver.size)
        prev = reader.current()
        for _ in range(26):
            try:
                view = reader.switch(number)
                break
            except m["Need"] as gap:
                check(policy == "exact" and reader.current() is prev, "previous view while filling")
                ensure(gap.offset, gap.size)
                waits.append([gap.offset, gap.size])
        else:
            raise ValueError("finite refill")
        check(reader.current() is view and view.sequence == number, "current sequence")
        P["evidence"](view, pins)
        earlier.append(view)
        milestones.append([receiver.ledger[k] for k in ("new_share_B", "wire_B")])
    for view in earlier:
        P["evidence"](view, pins)
    check(not reader.complete and not receiver.missing(0, receiver.size), "received all stripes")
    successful_read_bytes = sum(io)
    check(reader.verify_all() == pins["expected_sha256"] and reader.complete, "final SHA")
    check(sum(io) == successful_read_bytes+2899, "whole-object verification")
    frame = receiver.ledger
    check(frame["new_share_B"] == frame["payload_B"] == 2900, "no repeat shares")
    check(frame["wire_B"] == 2900+82*frame["batches"], "application frames")
    return dict(sequence=list(order), partial_reads_B=successful_read_bytes,
                complete_verification_B=2899, waits=waits, first_to_last_payload_wire=milestones,
                ledger=dict(frame))


def main(src):
    path = src/"stripe409.py"
    check(sha(path.read_bytes()) == SCRIPT, "pinned P409")
    m = runpy.run_path(str(path))
    pins = json.loads((HERE/"pins408.json").read_bytes())
    rows = {}
    for policy in ("exact", "known_prefix", "whole"):
        orders = []
        for order in permutations([1, 2, 3, 4]):
            results = [attempt(m, src/"bundle", pins, role, order, policy)
                       for role in ("AB", "AC", "BC")]
            check(results[0] == results[1] == results[2], "same verified cross-pair result")
            orders.append(results[0])
        charge = [i["ledger"]["wire_B"] for i in orders]
        read = [i["partial_reads_B"] for i in orders]
        rows[policy] = dict(ordered_launches=3*len(orders), wire_range_B=[min(charge), max(charge)],
                            successful_partial_calls_range_B=[min(read), max(read)],
                            waits_across_all_pairs=3*sum(len(r["waits"]) for r in orders),
                            forward=orders[0], reverse=orders[-1],
                            all_orders_sha256=sha(json.dumps(orders, sort_keys=True,
                                                          separators=(",", ":")).encode()))
    return dict(index_sha256=INDEX, module_sha256=SCRIPT, directory_B=2440,
                launch_count=3*3*24, resolved_snapshots=3*3*24*4,
                distinct_frames=4, policies=rows)


if __name__ == "__main__":
    print(json.dumps(main(Path(sys.argv[1]) if sys.argv[1:] else HERE), indent=2, sort_keys=True))
