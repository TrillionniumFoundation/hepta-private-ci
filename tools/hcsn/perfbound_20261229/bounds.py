"""Exact extrema in a conditional tick-quantization model. No fabricated service data."""
import itertools
from cuts import cut_bounds, placement, grid_test
import json
from pathlib import Path
import sys

TICK = 10_000
TARGET = 41 * 25_000
REMOVED = ("prepared", "fixture", "memory")


def check(ok):
    if not ok:
        raise ValueError("model check")


def value(path, selected):
    return sum(int(on) * (v - u) for on, u, v in zip(selected, [0]+path[:-1], path, strict=True))


def runs(series):
    return [list(group) for _, group in itertools.groupby(range(len(series)), key=series.__getitem__)]


def bounds(paths, selected, total, tick=TICK):
    """Exact integer-microsecond extrema given monotonicity, floor bins and the terminal cap."""
    step = tick - 1
    end = observed = up = down = eligible = 0
    for path in paths:
        check(path == sorted(path) and path[0] >= 0 and len(path) == len(selected))
        end += path[-1] * tick
        observed += value(path, selected) * tick
        for segment in runs(path):
            last = segment[-1]
            marks = [selected[t] for t in segment]
            if last == len(path)-1:
                eligible += int(any(marks))
            elif selected[last+1]:
                down += int(not all(marks))
            else:
                up += int(any(marks))
    spare = total - end
    check(spare >= 0)
    lo = observed - down*step
    hi = observed + up*step + min(spare, eligible*step)
    check(0 <= lo <= observed <= hi <= total)
    return dict(worker_ticks_us=end, observed_selected_us=observed, nonfinal_up=up,
                nonfinal_down=down, final_eligible=eligible, cgroup_less_worker_ticks_us=spare,
                selected_min_us=lo, selected_max_us=hi, remaining_min_us=total-hi,
                remaining_max_us=total-lo, remaining_point_us=total-observed)


def exhaustive():
    """Exhaust the smaller state space, independent of the block formula."""
    tested = 0
    samples = list(map(list, itertools.combinations_with_replacement(range(2), 3)))
    for p, q in itertools.product(samples, repeat=2):
        for tick in (2, 3):
            def possibilities(path):
                choices = [range(tick*v, tick*(v+1)) for v in path]
                return [list(row) for row in itertools.product(*choices) if sorted(row) == list(row)]
            pairs = list(itertools.product(possibilities(p), possibilities(q)))
            for mask in itertools.product((0, 1), repeat=3):
                for extra in range(2*tick):
                    cap = tick*(p[-1]+q[-1]) + extra
                    options = [value(a, mask)+value(b, mask) for a, b in pairs if a[-1]+b[-1] <= cap]
                    report = bounds([p, q], mask, cap, tick)
                    check(min(options) == report["selected_min_us"] and max(options) == report["selected_max_us"])
                    tested += 1
    return tested


def pair_witnesses(paths, selected, total, record, test_windows, profile):
    # Construct two *mathematical* refinements. No raw or synthetic clocks
    # are emitted, only sums. Every interval uses positive parent CPU. Child
    # CPU is positive only at recovery. Even each exact terminal value matches.
    first, second = [], []
    moves = 0
    for i, path in enumerate(paths):
        check(len(path) == 39)
        if i % 4 < 2:
            start = [t*TICK + 4300 + (j+1)*2
                     - 2000*int(j > 18 and t > path[18]) - 2000*int(j > 24 and t > path[24])
                     for j,t in enumerate(path)]
        else:
            check(not any(path))
            start = [0]*38 + [1500]
        alternative = list(start)
        if i % 4 < 2:
            for indices in runs(path)[:-1]:
                last = indices[-1]
                if selected[last+1]:
                    continue
                active = [j for j in indices if selected[j]]
                if active and not set(range(active[0],last+1)).intersection((18,19,23,24,32,33,38)):
                    for j in range(active[0], last+1):
                        alternative[j] += 3500
                    moves += 1
        for x in (start, alternative):
            check([v//TICK for v in x] == path and x == sorted(x))
            if i % 4 < 2:
                check(all(b > a for a,b in zip([0]+x[:-1], x, strict=True)))
        check(all(start[k] == alternative[k] for k in (18,19,23,24,32,33,38)))
        first.append(start)
        second.append(alternative)
    spent = sum(path[-1] for path in first)
    check(spent == sum(path[-1] for path in second) <= total)
    left = [total - sum(value(path, selected) for path in group) for group in (first, second)]
    check(left[0]-left[1] == moves*3500)
    status = record["relay"]["status"]["actor"]
    before, after = status["before"][1], status["after"]
    end = {k: int(v) for k,v in map(str.split, profile["end"]["cpu.stat"].splitlines())}
    tail = after["usage_usec"] - end["usage_usec"]
    check(tail >= 0 and abs(end["usage_usec"] - end["user_usec"] - end["system_usec"]) <= 2)
    split = [sum(path[-1] for i,path in enumerate(first) if i%2 == j) for j in (0,1)]
    headroom = [end[k] - before["usage_usec"] - amount
                for k, amount in zip(("user_usec", "system_usec"), split, strict=True)]
    check(min(headroom) >= 0 and sum(split)==spent <= total-tail)
    model = None
    if test_windows:
        times = [r[0] for r in record["actor"]]
        periods = status["after"]["nr_periods"] - status["before"][1]["nr_periods"]
        totals = [0]+[sum(path[j] for path in first) for j in (18,23,32,38)]
        workers = [v-u for u,v in zip(totals[:-1],totals[1:], strict=True)]
        model = placement(times, workers, total, periods, tail)
    return dict(aggregate_placement=model, same_terminal_worker_us=spent, same_unassigned_us=total-spent,
                worker_final_user_system_us=split, conservative_split_headroom_us=headroom,
                end_gap_us=tail, suffix_moves=moves, hypothetical_remaining_A_us=left[0],
                hypothetical_remaining_B_us=left[1],
                straddles_budget=(left[1] < TARGET < left[0]))


def audit(root, previous):
    sys.path.insert(0, str(previous))
    from history import audit as historical, PREFIX, raw
    master = historical(root)
    clocks = [g for half in ("a","b")
              for g in json.loads(raw(root, PREFIX + "reg96_clocks_" + half + ".json"))]
    out = []
    for i,(clock, old) in enumerate(zip(clocks, master["batches"], strict=True)):
        tags = [k[0] for k in clock["groups"][0][2]]
        check(len(tags) == 39 and tags[0:2] == ["preparing","prepared"] and tags[-1] == "recovered")
        records = [series for _,_,series in clock["groups"]]
        check(all([k[0] for k in seq] == tags for seq in records))
        paths = [[x[j] for x in seq] for seq in records for j in (1,2,3,4)]
        check(len(paths) == 64 and clock["hz"]*TICK == 1_000_000)
        total = old["cpu_us"]
        mask = [tag in REMOVED for tag in tags]
        check(sum(mask) == 9)
        initial = bounds(paths, [tag == "prepared" for tag in tags], total)
        # Extra assumption: no previously waited child before the final cold reader.
        # This narrower model gives prepared only the two parent CPU columns.
        self_only = bounds([x for j,x in enumerate(paths) if j%4 < 2],
                           [tag == "prepared" for tag in tags], total)
        check(self_only["remaining_min_us"] >= initial["remaining_min_us"])
        composite = bounds(paths, mask, total)
        check(initial["remaining_point_us"] == old["without_prepared_us"])
        coarse = initial["remaining_point_us"] - len(paths)*(TICK-1)
        check(initial["remaining_min_us"] >= coarse)
        record = json.loads(raw(root, PREFIX+f"reg96_batch{i}_actor.json"))
        cuts = cut_bounds(record, paths, total)
        witness = pair_witnesses(paths, mask, total, record, old["variant"]=="T", clock["profiles"])
        if old["variant"] == "T":
            check(witness["straddles_budget"] and coarse > TARGET)
        out.append(dict(index=i, arm=old["variant"], CPU_us=total,
                        cuts=cuts, prepared=initial, prepared_if_no_waited_child=self_only, prepared_only_remaining_coarse_floor_us=coarse,
                        three_intervals=composite, nonidentifiability=witness))
    group = [r for r in out if r["arm"]=="T"]
    return dict(commit=master["source"], conditional_integer_rounddown_model=True,
                real_service_measurement=False, target_cpu_us=TARGET,
                candidate_prepared_only_lowest_us=min(r["prepared"]["remaining_min_us"] for r in group),
                candidate_prepared_without_earlier_child_lowest_us=
                    min(r["prepared_if_no_waited_child"]["remaining_min_us"] for r in group),
                candidate_minimum_coarse_us=min(r["prepared_only_remaining_coarse_floor_us"] for r in group),
                candidate_witness_pairs_crossing=sum(r["nonidentifiability"]["straddles_budget"]
                                                    for r in group),
                tests_against_brute_force=exhaustive(), period_grid_checks=grid_test(), batches=out)


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv)>2
                           else Path(__file__).resolve().parent.parent/"perf130_20261229"),
                     sort_keys=True, indent=2))
