"""Official archive split. Only complete structural windows leave the projection."""
from collections import Counter
from itertools import chain

from host.native_cell.utility.windows import project
from prefix import read, split, task_root
from stream_owner import require


TEACHERS = ("gpt", "claude", "o4")
EMPTY = "empty"
STUDENTS = (*TEACHERS, "equal", "pool")


def paired(windows, x):
    # Two disjoint bins (4, X) and (8, 2X). Take the first solution in stream order.
    target = (4, x, 8, 2*x)
    seen = {(0, 0, 0, 0): ((), ())}
    for i, window in enumerate(windows):
        length = len(window)
        for state, current in list(seen.items()):
            for side in (0, 1):
                a = 2*side
                if state[a] == target[a] or state[a+1]+length > target[a+1]:
                    continue
                key = list(state)
                key[a] += 1
                key[a+1] += length
                candidate = list(current)
                candidate[side] += (i,)
                seen.setdefault(tuple(key), tuple(candidate))
                if tuple(key) == target:
                    return seen[target]
    return None


def select(sources):
    upper = min(sum(sorted(map(len, feed), reverse=True)[:4]) for feed in sources.values())
    for x in sorted(range(upper+1), key=lambda j: (abs(j-4), j)):
        matches = {k: paired(v, x) for k, v in sources.items()}
        if all(matches.values()):
            break
    else:
        raise ValueError("no matched design")
    students, mix = {}, []
    for teacher in TEACHERS:
        a, b = matches[teacher]
        require(len(set(a+b)) == 12, "window reuse within source")
        students[teacher] = [(teacher, sources[teacher][i]) for i in sorted(a+b)]
        mix.extend((teacher, sources[teacher][i]) for i in a)
    students["equal"] = mix
    students["pool"] = list(chain.from_iterable(students[t] for t in TEACHERS))
    students[EMPTY] = []
    for student, rows in students.items():
        n = 3 if student == "pool" else int(student != EMPTY)
        require(len(rows) == n*12 and sum(len(w) for _, w in rows) == n*3*x, "matched count")
    return x, students


def load(archive, domain):
    roster = None
    sources, held, reports = {}, {}, {}
    for teacher in TEACHERS:
        tasks, episodes = read(archive, domain, teacher)
        require(roster is None or roster == tasks, "unmatched public task sets")
        roster = tasks
        early, late = split(tasks)
        require(not set(early).intersection(late), "held task leakage")
        by_task = {}
        for ep in episodes:
            k = task_root(domain, ep["task_id"])
            if k not in by_task or ep["trial"] < by_task[k]["trial"]:
                by_task[k] = ep
        fit = Counter(tasks=len(early))
        score = Counter(tasks=len(late))
        reports[teacher] = dict(teaching=fit, service=score)
        sources[teacher] = []
        held[teacher] = []
        for k in early:
            if by_task[k]["reward_info"]["reward"] != 1:
                fit.update(unsuccessful=1)
                continue
            windows = list(project(by_task[k]["messages"], fit))
            fit.update(empty=int(not windows))
            sources[teacher].extend(windows)
        for k in late:
            windows = tuple(project(by_task[k]["messages"], score))
            score.update(empty=int(not windows))
            held[teacher].append(windows)
    x, students = select(sources)
    return dict(summary=reports, x=x), students, held


def schedule(size, rotation):
    previous = None
    for i in range(size):
        block = 3*i//size
        if previous != block:
            entered = i
            previous = block
        teacher = TEACHERS[(rotation+block) % 3]
        phase = "first" if block == 0 else "switch" if i-entered < 2 else "later"
        yield i, teacher, phase
