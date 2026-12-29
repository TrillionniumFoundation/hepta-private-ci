"""Actor-local ordering and conditional ideal single-core quota envelopes."""
P, Q = 100_000, 25_000   # microseconds


def check(ok):
    if not ok:
        raise ValueError("window model")


def max_cpu(duration):
    k, r = divmod(duration, P)
    return min(duration, 2*Q) if k == 0 else k*Q + max(Q, min(r, 2*Q))


def one_placement(timestamps, workers, total, period_count, tail_min):
    # This is only a feasibility test in the stated aggregate relaxation.
    # Use whole microseconds strictly inside each interval. The phase is
    # illustrative, not an inferred kernel period origin.
    needs = [50]
    for budget in workers:
        needs.extend((budget + 1000, 50))
    needs[-1] += tail_min
    check(len(timestamps) == len(needs)+1 and total >= sum(needs))
    pieces = {}
    quota = {}
    for cut, (a, b) in enumerate(zip(timestamps[:-1], timestamps[1:], strict=True)):
        lo, hi = (a+999)//1000, b//1000
        for index in range(lo//P, 1+hi//P):
            n = max(0, min(hi, (index+1)*P) - max(lo, index*P))
            if n:
                pieces[cut,index] = n
                quota[index] = min(Q, quota.get(index, 0) + n)
    allocated = dict.fromkeys(pieces, 0)
    used = dict.fromkeys(quota, 0)
    for phase, demand in enumerate(needs):
        for (cut, index), width in pieces.items():
            if cut != phase:
                continue
            take = min(demand, width, quota[index]-used[index])
            demand -= take
            allocated[cut,index] += take
            used[index] += take
        check(demand == 0)
    left = total - sum(used.values())
    # Fill active windows first. Keep the pre-assignment interval last.
    for group in ((1,3,5,7), (2,4,6,8), (0,)):
        order = sorted(quota, key=lambda i:(used[i] == 0, -quota[i], i))
        for index in order:
            for (cut, bucket), width in pieces.items():
                if bucket != index or cut not in group:
                    continue
                take = min(left, width - allocated[cut,index], quota[index]-used[index])
                allocated[cut,index] += take
                used[index] += take
                left -= take
    check(left == 0 and all(0 <= x <= Q for x in used.values()))
    check(all(0 <= allocated[k] <= pieces[k] for k in allocated))
    check(sum(n > 0 for n in used.values()) <= 1+period_count)
    spent = [sum(n for (k, j), n in allocated.items() if k == i) for i in range(len(needs))]
    check(all(x >= y for x,y in zip(spent, needs, strict=True)) and sum(spent) == total)
    return dict(constructed_service_us=spent, same_stage_worker_us=workers,
                periods_used=sum(n > 0 for n in used.values()))


def cut_bounds(record, paths, total):
    rows = record["actor"]
    times = [x[0] for x in rows]
    check([x[2][0] for x in rows] == "ready batch B B B2 B2 C C done end".split())
    check(times == sorted(times))
    status = record["relay"]["status"]["actor"]
    check(total == status["after"]["usage_usec"]-status["before"][1]["usage_usec"])
    out = {}
    for k,i in ((18,2),(23,4),(32,6)):
        # Every request line comes after the complete batch of all worker
        # predictions. The next "label" marker follows the actual reply.
        lower_head = sum(10_000 * path[k] for path in paths)
        lower_tail = sum(max((path[-1] - path[k+1])*10_000 - 9_999, 0) for path in paths)
        duration_ns = times[-1]-times[i]
        capacity = max_cpu((duration_ns+999)//1000)
        lo, hi = max(lower_head, total-capacity), total-lower_tail
        check(lo <= hi)
        out[rows[i][2][0]] = dict(head_worker_floor_us=lower_head,
            tail_worker_floor_us=lower_tail, actor_tail_ns=duration_ns,
            tail_quota_ceiling_us=capacity, conditional_head_lower_us=lo,
            conditional_head_upper_us=hi, conditional_tail_upper_us=total-lo)
    return out


def grid_test():
    # Exhaust phases on a millisecond grid. For grid durations an
    # extremum exists on the same grid because breakpoints are integral.
    cases = 0
    for ms in range(401):
        span = ms * 1000
        exact = 0
        for phase in range(0, P, 1000):
            exact = max(exact, sum(min(Q, max(0, min(span, (i+1)*P-phase) - max(0, i*P-phase)))
                                   for i in range(6)))
            cases += 1
        check(exact == max_cpu(span))
    return cases


def placement(timestamps, workers, total, period_count, tail_min):
    choices = []
    for ms in range(100):
        try:
            record = one_placement([t + ms*1_000_000 for t in timestamps], workers, total, period_count, tail_min)
        except ValueError:
            continue
        record["example_offset_ms"] = ms
        choices.append(record)
    check(choices)
    def priority(record):
        pieces = record["constructed_service_us"]
        return pieces[0], sum(pieces[::2]), record["example_offset_ms"]
    return min(choices, key=priority)
