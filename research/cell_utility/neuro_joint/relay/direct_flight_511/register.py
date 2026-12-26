"""Only local quotas and the already delivered same-date price table."""
from ..direct_flight.simulator import check
from ..direct_flight_witness.price import INF

ARMS = ("free", "publish", "buyer", "both", "remote")
CAPPED = ("both", "remote")
LOCAL = 32768
HOLD = 511
CAPS = (0, 510, 511, 1534, 1547, 1607, 9534, 9547, 9607, 20000)
TIMES = ("instant", "close")


def publishers(frames, limited):
    registered = {}
    used = [0]*8
    for t in sorted(frames):
        rows = []
        for i, row in enumerate(frames[t]):
            if not limited:
                out = dict(row)
            elif row and not used[i]:
                k = min(row)
                out = {k: row[k]}
            else:
                out = {}
            used[i] += len(out)
            rows.append(out)
        registered[t] = rows
    check(not limited or max(used) <= 1, "publisher quota")
    return registered, used


def prices(frames, subset=255):
    """After each barrier. No prior-date value applies to the first four batches."""
    public, table, previous = {}, {}, None
    for t in sorted(frames):
        if t//12 != previous:
            public = {}
        for i, row in enumerate(frames[t]):
            if subset >> i & 1:
                for k, v in row.items():
                    public[k] = min(public.get(k, INF), v)
        table[t] = public.copy()
        previous = t//12
    return table


def candidates(rows, table):
    return [(j, k, p) for j, k, p in rows if k & LOCAL or table.get(j//4, {}).get(k, INF) < p]


def buyers(notices, table, limit, skip_local):
    registered, counts = [], []
    for rows in notices:
        check(list(rows) == sorted(rows) and len(rows) == len({j//48 for j, _, _ in rows}), "buyer calendar")
        options = candidates(rows, table)
        scoped = [x for x in options if not skip_local or not x[1] & LOCAL]
        chosen = scoped[:1] if limit else scoped
        registered.append(chosen)
        local = sum(bool(k & LOCAL) for _, k, _ in rows)
        kept = sum(bool(k & LOCAL) for _, k, _ in chosen)
        counts.append([local, len(rows)-local, len(rows)-len(options), local-kept,
                       len(options)-local-(len(chosen)-kept), kept, len(chosen)-kept])
    return registered, counts


def register(frames, notices, arm):
    check(arm in ARMS, "arm")
    registered, used = publishers(frames, arm in (*CAPPED, "publish"))
    selected, counts = buyers(notices, prices(registered), arm in (*CAPPED, "buyer"), arm == "remote")
    check(arm != "free" or (registered == frames and selected == notices), "old records")
    return registered, selected, used, counts


BUYERS = ("local", "incremental", "publication_loss", "omitted_local", "notice_loss",
          "registered_local", "registered_incremental")
