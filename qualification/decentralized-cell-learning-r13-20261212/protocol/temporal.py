"""Single-branch header arithmetic only. No work packets or execution."""
from itertools import product
from random import Random

MAX_TIME = (1<<64)-1
LIMIT = (1<<255)-1


def median(times):
    w = sorted(times[-11:])
    return w[len(w)//2]


def retarget(parent, first, last):
    return min(LIMIT, max(1, parent*max(38, min(600, last-first))//150))


def credit(t):
    return (1<<256)//(t+1)


def envelope(history, parent, clocks):
    """Input history includes genesis. Time-only upper envelope, each prefix."""
    times = list(history)
    rows = []
    total = 0
    for clock in clocks:
        x = median(times)+1
        if x > min(MAX_TIME, clock+120) or len(times)>MAX_TIME:
            break
        if len(times)%16 == 0:
            parent = retarget(parent, times[-16], times[-1])
        total += credit(parent)
        rows.append((x, parent, total))
        times.append(x)
    return rows


def examples():
    # A time-arithmetic history, then a fixed ceiling for future eligibility.
    # Inputs below are independent of receipt of any actual work.
    hist = [1000+i for i in range(16)]
    rows = []
    for extra in (0,1,4,10,30,120):
        ceiling = median(hist)+extra
        path = envelope(hist, LIMIT, [ceiling-120]*(6*extra+1))
        assert len(path) <= 6*extra
        rows.append(dict(headroom=extra, count=len(path),
                         max_added_credit=path[-1][2] if path else 0))
    # Five previous timestamps below the median followed by six at it.
    # Such a suffix occurs in the greedy time recurrence after startup.
    hist = [999]*5+[1000]*6
    for extra in range(1,41):
        assert len(envelope(hist,LIMIT,[880+extra]*(6*extra+1))) == 6*extra
    return rows


def exhaustive():
    # Local order-statistic transitions include unfilled initial windows.
    windows = 0
    for size in range(1,12):
        for h in product((1,2,9), repeat=size):
            old = median(h)
            assert old <= median(h+(old+1,)) <= old+1
            windows += 1
    # Enumerate all continuations to depth five over each declared clock cap.
    # The first partial epoch includes an inherited first timestamp.
    paths, partial, truncated = 0, 0, 0
    for width in range(1,33):
        for step in (1,3,10,45):
            h = [1000+i*step for i in range(width)]
            start = median(h)
            parent = LIMIT//8
            for diff in [(2,2,2,2,2), (1,2,3,1,3), (3,3,3,3,3)]:
                caps = [start+d for d in diff]
                best = envelope(h,parent,[x-120 for x in caps])
                observed = [0]*5
                def visit(times,t,score,n):
                    nonlocal paths,partial
                    if n == 5:
                        return
                    if len(times)%16 == 0:
                        t = retarget(t,times[-16],times[-1])
                    for x in range(median(times)+1, caps[n]+1):
                        paths += 1
                        partial += int(len(times)%16 == 0)
                        low, target, upper = best[n]
                        assert low<=x and target<=t and score+credit(t)<=upper
                        observed[n] = max(observed[n],score+credit(t))
                        visit(times+[x], t, score+credit(t), n+1)
                visit(h,parent,0,0)
                assert [z for z in observed if z] == [z for _,_,z in best]
                truncated += int(len(best)<5)
    return dict(median_windows=windows, continuation_prefixes=paths,
                mixed_retargets=partial, truncated_by_clock=truncated)


def stress(reference=None):
    # Independent time-only trajectories with several successive epochs.
    rng = Random(1703)
    counts = {"prefixes":0, "adjustments":0, "strict_credit":0,
              "nonmonotone_timestamps":0}
    for trial in range(320):
        h = [1000+trial]
        for _ in range(trial%32):
            h.append(median(h)+rng.choice([1,1,3,10,90]))
        t = rng.randint(1,LIMIT)
        initial = t
        times = h.copy()
        clocks, actual = [], []
        s = 0
        for _ in range(80):
            x = median(times)+rng.choice([1,1,9,33,181,710])
            if len(times)%16==0:
                first,last = times[-16],times[-1]
                upd = retarget(t,first,last)
                if reference:
                    assert reference.retarget(t,first,last,16,10,LIMIT)==upd
                counts["adjustments"] += 1
                t = upd
            clock = x-120+rng.randint(0,30)
            if reference:
                assert reference.timestamp_state(x,times,clock,120)=="admissible"
                assert reference.work(t)==credit(t)
            counts["nonmonotone_timestamps"] += int(x<times[-1])
            s += credit(t)
            actual.append((x,t,s))
            clocks.append(clock)
            times.append(x)
        best = envelope(h,initial,clocks)
        assert len(best)==len(actual)
        for (x,t,s),(x0,t0,s0) in zip(actual,best):
            counts["prefixes"] += 1
            assert x0<=x and t0<=t and s0>=s
            counts["strict_credit"] += int(s0>s)
    return counts


def study():
    assert credit(1)==1<<255
    assert (1<<64)*credit(1) < (1<<512)
    return dict(exhaustive=exhaustive(), stress=stress(), clock_cases=examples(),
                max_bits_with_genesis_credit=((1<<64)*credit(1)).bit_length())
