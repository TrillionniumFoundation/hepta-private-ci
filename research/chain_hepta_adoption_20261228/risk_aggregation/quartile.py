"""Exact upper-quarter mean from disjoint, equally weighted article partitions."""
from fractions import Fraction
import heapq
import json


def _check(test, message):
    if not test:
        raise ValueError(message)


def _rank(row):
    return -row[1], row[0]


def _wire(message):
    return (json.dumps(message, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def _rational(value):
    return {"numerator": value.numerator, "denominator": value.denominator}


def _summary(ordered):
    total = sum(score for _, score in ordered)
    return dict(ids=[article for article, _ in ordered], sum=total,
                mean_numerator=total, mean_denominator=len(ordered))


class _Owner:
    """Simulate one stable snapshot at an article owner."""

    def __init__(self, name, rows):
        self.name = name
        self.rows = sorted(rows, key=_rank)

    def respond(self, message):
        kind, owner, start, count = json.loads(message)
        _check(owner == self.name, "owner")
        page = self.rows[start:start + count]
        _check(len(page) == count, "range")
        if kind == "rows":
            return _wire([owner, start, page])
        _check(kind == "sum", "operation")
        return _wire([owner, start, sum(v for _, v in page)])


class _Transport:
    """One call to wave is one round of parallel requests and responses."""

    def __init__(self, owners):
        self.owners = owners
        self.trace = []

    def wave(self, requests):
        messages = []
        answers = []
        for kind, name, offset, count in requests:
            request = _wire([kind, name, offset, count])
            response = self.owners[name].respond(request)
            owner, begin, values = json.loads(response)
            _check((owner, begin) == (name, offset), "response range")
            messages.append(dict(owner=name, offset=offset, count=count,
                                 rows=count if kind == "rows" else 0,
                                 request_bytes=len(request), response_bytes=len(response)))
            answers.append((owner, values))
        self.trace.append(messages)
        return answers

    def stats(self):
        events = [event for wave in self.trace for event in wave]
        totals = {key: sum(e[key] for e in events)
                  for key in ("rows", "request_bytes", "response_bytes")}
        return dict(**totals, rounds=len(self.trace), requests=len(events), responses=len(events),
                    wire_bytes=totals["request_bytes"] + totals["response_bytes"], trace=self.trace)


def _prepare(shards):
    """Simulation preflight. ID ownership and shard sizes are protocol inputs."""
    _check(shards and len({type(s) for s in shards}) == 1, "nonempty homogeneous owners")
    ids = set()
    owners = {}
    sizes = {}
    for name in sorted(shards):
        _check(type(name) in (int, str), "integer or string owner")
        rows = list(shards[name])
        _check(len(rows) > 0 and len(rows) % 4 == 0, "positive multiple of four per owner")
        for article, score in rows:
            _check(type(article) in (int, str) and type(score) is int, "ID and integer delta")
            _check(article not in ids, "single owner per article")
            ids.add(article)
        owners[name] = _Owner(name, rows)
        sizes[name] = len(rows)
    _check(len({type(article) for article in ids}) == 1, "uniform article ID type")
    return owners, sizes


def _merge(sizes, k, batch_size, wave):
    """Coordinator. Inputs are counts and the page transport, never the owner arrays."""
    pending = []
    buffers = {}
    offsets = {owner: 0 for owner in sizes}
    limits = {owner: min(count, k) for owner, count in sizes.items()}
    selected = []

    def fetch(names):
        jobs = [("rows", name, offsets[name], min(batch_size, limits[name] - offsets[name]))
                for name in names]
        for name, page in wave(jobs):
            offsets[name] += len(page)
            buffers[name] = iter(page)
            push(name)

    def push(name):
        item = next(buffers[name], None)
        if item is not None:
            heapq.heappush(pending, (*_rank(item), name))
        elif offsets[name] < limits[name]:
            fetch([name])

    fetch(sizes)
    while len(selected) < k:
        negative, article, name = heapq.heappop(pending)
        selected.append((article, -negative))
        if len(selected) < k:
            push(name)
    return selected


def report(shards, batch_size=2):
    """Return JSON-compatible results. Main fractions use the common denominator N/4."""
    _check(type(batch_size) is int and batch_size > 0, "positive integer page size")
    owners, sizes = _prepare(shards)
    n = sum(sizes.values())
    k = n // 4
    transport = _Transport(owners)
    exact = _merge(sizes, k, batch_size, transport.wave)
    traffic = {"merge": transport.stats()}
    summaries = {}
    for label in ("local", "full", "capped"):
        comparison = _Transport(owners)
        jobs = []
        for name, size in sizes.items():
            count = {"local": size // 4, "full": size, "capped": min(size, k)}[label]
            jobs.append(("rows", name, 0, count))
        rows = [row for _, page in comparison.wave(jobs) for row in page]
        summaries[label] = _summary(sorted(rows, key=_rank)[:k])
        traffic[label] = comparison.stats()
    top = _summary(exact)
    _check(top == summaries["full"] == summaries["capped"], "exact ranking")
    local = summaries["local"]
    sums = _Transport(owners)
    local_sums = sums.wave([("sum", name, 0, sizes[name] // 4) for name in sizes])
    traffic["local_sums"] = sums.stats()
    _check(sum(value for _, value in local_sums) == local["sum"], "local sums")
    unweighted = sum(Fraction(value, sizes[name] // 4) for name, value in local_sums) / len(sizes)
    gap = top["sum"] - local["sum"]
    _check(gap >= 0, "top K dominates any K rows")
    return dict(n=n, k=k, batch_size=batch_size, **{"global": top, "local": local},
                bias_numerator=gap, bias_denominator=k,
                unweighted_owner_mean=_rational(unweighted),
                global_minus_unweighted=_rational(Fraction(top["sum"], k) - unweighted),
                traffic=traffic)
