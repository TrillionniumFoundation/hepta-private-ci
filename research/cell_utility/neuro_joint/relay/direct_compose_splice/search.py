"""Search simulator states under an observed-call budget."""
from collections import Counter, deque
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache
from prefix import encoded
from ..direct_compose_state.simulator import delta
from ..direct_repeated.study import check

CAP = 16384
MODES = ("prune","reorder","weave","pool")


def symbols(streams):
    table = {}
    records = {}
    result = []
    for stream in streams:
        path = []
        for a in stream:
            key = encoded([a.name,a.arguments])
            identifier = table.setdefault(key,len(table))
            records[identifier] = a
            path.append(identifier)
        result.append(tuple(path))
    return tuple(result),records


def advance(streams,frontier,item):
    """A smaller source-cursor vector subsumes a larger one."""
    next_positions = set()
    for offsets in frontier:
        for i,seq in enumerate(streams):
            try:
                end = seq.index(item,offsets[i])+1
            except ValueError:
                continue
            next_positions.add(offsets[:i]+(end,)+offsets[i+1:])
    kept = []
    for pos in sorted(next_positions):
        if not any(all(a<=b for a,b in zip(p,pos,strict=True)) for p in kept):
            kept.append(pos)
    return tuple(kept)


def viable(counts,frontier,hist):
    return dict(prune=any(sum(k>0 for k in f)<=1 for f in frontier),
                reorder=any(hist<=source for source in counts),
                weave=bool(frontier),pool=True)


@dataclass(frozen=True)
class Result:
    lengths: dict
    repeats: dict
    beyond_one: dict
    candidates: int
    operations: int
    invalid: int
    cut: bool
    maximum: int


def search(engine,streams,target,maximum,cap=CAP):
    check(maximum>=0 and cap>=0 and bool(streams),"search bounds")
    streams,actions = symbols(streams)
    counts = [Counter(s) for s in streams]
    inventory = sum(counts,Counter())
    frontier = ((0,)*len(streams),)
    lengths,repeats,beyond = {},{},{}
    if target==():
        lengths = dict.fromkeys(MODES,0)
        repeats = dict.fromkeys(MODES,False)
        beyond = dict.fromkeys(MODES,False)
        return Result(lengths,repeats,beyond,0,0,0,False,maximum)

    operations = 0
    @lru_cache(maxsize=256)
    def state(word):
        nonlocal operations
        t = engine.start()
        if not word:
            return t
        parent = state(word[:-1])
        check(parent is not None,"invalid prefix")
        saved = deepcopy({name:table.local for name,table in vars(parent.db).items()})
        for name,table in vars(t.db).items():
            table.local = saved[name]
        operations += 1
        return None if engine.apply(t,actions[word[-1]]) else t

    queue = deque([((),frontier)])
    candidates = invalid = 0
    cut = False
    while queue and len(lengths)<len(MODES):
        prefix,positions = queue.popleft()
        if len(prefix)>=maximum:
            continue
        used = Counter(prefix)
        for a in sorted(inventory-used):
            word = prefix+(a,)
            newer = advance(streams,positions,a)
            hist = Counter(word)
            allowed = viable(counts,newer,hist)
            remaining = [k for k in MODES if k not in lengths and allowed[k]]
            if not remaining:
                continue
            if candidates==cap:
                cut = True
                break
            candidates += 1
            t = state(word)
            if t is None:
                invalid += 1
                continue
            if delta(engine.base,t.db)==target:
                for k in remaining:
                    lengths[k] = len(word)
                    repeats[k] = len(hist)<len(word)
                    beyond[k] = any(n>max(c[x] for c in counts) for x,n in hist.items())
            elif len(word)<maximum:
                queue.append((word,newer))
        if cut:
            break
    state.cache_clear()
    return Result(lengths,repeats,beyond,candidates,operations,invalid,cut,maximum)
