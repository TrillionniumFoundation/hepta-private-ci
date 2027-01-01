"""Bounded metadata decoder for ordinary comparison; no numerical reference."""
import json


def fee_pairs(raw, nodes):
    assert type(raw) is bytes and 0 < len(raw) <= 1 << 20
    expected = sum(1+len(n.edges) for n in nodes)
    assert len(raw) == 66*expected
    pairs = []
    for offset in range(0, len(raw), 66):
        pairs.append((int.from_bytes(raw[offset:offset+33], "big", signed=True),
                      int.from_bytes(raw[offset+33:offset+66], "big", signed=True)))
    return tuple(pairs)


def numeric_rows(raw, nodes, fees):
    assert type(raw) is bytes and 0 < len(raw) <= 4 << 20
    assert type(nodes) is tuple and 0 < len(nodes) <= 2478
    offset = 0
    def take(size):
        nonlocal offset
        assert type(size) is int and 0 <= size <= 512
        assert offset+size <= len(raw), "short numeric words"
        result = raw[offset:offset+size]
        offset += size
        return result
    def pair():
        return (int.from_bytes(take(33), "big", signed=True),
                int.from_bytes(take(33), "big", signed=True))
    rows = []
    for node in nodes:
        value, terminal = pair(), pair()
        chosen = take(1)[0]
        selected = None if chosen == 255 else chosen
        key = take(32).hex()
        size = int.from_bytes(take(2), "big")
        assert 0 < size <= 512
        policy_raw = take(size)
        count = len(node.edges)+1 if node.layer < 36 else 0
        parts = [(pair(), pair(), pair()) for _ in range(count)]
        rows.append(dict(node=node.index, value=value, terminal=terminal,
            selected=selected, policy_raw=policy_raw, policy_version=key, parts=parts))
    assert offset == len(raw), "trailing numeric words"
    fee_offset = 0
    for node, row in zip(nodes, rows):
        wait_fee = fees[fee_offset]
        fee_offset += 1
        service_fees = fees[fee_offset:fee_offset+len(node.edges)]
        fee_offset += len(node.edges)
        actions = []
        for index, fields in enumerate(row.pop("parts")):
            if index < len(node.edges):
                edge = node.edges[index]
                head = (edge.action, edge.child, edge.fee_ticks, service_fees[index])
                child_version, waits = rows[edge.child]["policy_version"], 0
            else:
                head = ("TAIL", None, node.wait_ticks, wait_fee)
                child_version, waits = None, 36-node.layer
            actions.append((*head, *fields, child_version, waits))
        row["actions"], row["wait_fee"] = tuple(actions), wait_fee
    assert fee_offset == len(fees)
    return tuple(rows)


def original(log, name):
    rows = [row for row in log.rows if row["name"] == name]
    assert len(rows) == 1
    return rows[0]["raw"]


def emit_fixture(table_trace, session, states, work):
    build = table_trace.get("grid_build", {})
    calls = build.get("calls_raw")
    table = build.get("provisional")
    if calls is not None:
        print("SHARED_TABLE_H1_ORIGINAL "+calls.decode("ascii"), flush=True)
    if table is not None:
        print("SHARED_TABLE_GRID_ORIGINAL "+table.raw.decode("ascii"), flush=True)
    points = [] if not states else [
        dict(point=p.point_digest, weights=[[w.numerator, w.denominator] for w in p.weights],
             tick_value=[p.tick_value.lo, p.tick_value.hi], raw_upper=p.raw_upper_units,
             policy_count=len(p.complete_policy), path_slots=len(p.current_path))
        for p in states[-1].points]
    summary = dict(schema="hepta.shared-table-ordinary-summary.v1",
        session=None if session is None else session.digest, points=points,
        h1_attempts=build.get("solve_attempts", 0), h1_returns=build.get("solve_returns", 0),
        grid_returned=build.get("returned", False), session_returned=session is not None,
        two_point_setup_completed=len(states) == 3,
        work=work.snapshot(), scope="ordinary properties; full point Journal checked in memory",
        full_point_journal_delivered=False, models=0, owners=0)
    print("SHARED_TABLE_ORDINARY "+json.dumps(summary, sort_keys=True, separators=(",", ":")),
          flush=True)
