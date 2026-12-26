"""Exact finite deterministic lookup diagnostics. Inputs are sequences of observable keys and labels."""
from collections import Counter, defaultdict
from hashlib import sha256


def need(ok):
    if not ok:
        raise ValueError("invalid ceiling evidence")


def bits(mask):
    while mask:
        x = mask & -mask
        yield x.bit_length()-1
        mask -= x


def conflict(episodes):
    seen = defaultdict(lambda:defaultdict(int))
    freq = defaultdict(Counter)
    invalid = 0
    graph = [0]*len(episodes)
    splits = []
    for i,row in enumerate(episodes):
        need(len(row)>0)
        labels = {}
        for x,y in row:
            if x in labels and labels[x]!=y:
                invalid |= 1<<i
            labels[x] = y
            freq[x][y] += 1
        for x,y in labels.items():
            seen[x][y] |= 1<<i
    allowed = ((1<<len(episodes))-1) ^ invalid
    for classes in seen.values():
        groups = [g&allowed for g in classes.values() if g&allowed]
        if len(groups)<2:
            continue
        union = sum(groups)
        for g in groups:
            for i in bits(g):
                graph[i] |= union^g
        splits.append((union,groups))
    lookup = {x:min(c,key=lambda y:(-c[y],y)) for x,c in freq.items()}
    majority = sum(all(lookup[x]==y for x,y in row) for row in episodes)
    return allowed,graph,splits,majority


def components(mask, graph):
    while mask:
        frontier = mask & -mask
        part = 0
        while frontier:
            part |= frontier
            mask &= ~frontier
            adjacent = 0
            for j in bits(frontier):
                adjacent |= graph[j]
            frontier = adjacent & mask
        yield part


def witness(mask, graph):
    chosen = 0
    while mask:
        i = min(bits(mask),key=lambda j:(mask&graph[j]).bit_count())
        chosen |= 1<<i
        mask &= ~(graph[i]|(1<<i))
    return chosen


def cover(mask, graph):
    # Partition by mutually inconsistent demonstrations, with scarce vertices first.
    order = sorted(bits(mask),key=lambda i:(mask&graph[i]).bit_count())
    for i in order:
        if not (1<<i)&mask:
            continue
        clique = 1<<i
        options = mask&graph[i]
        while options:
            j = max(bits(options),key=lambda k:(graph[k]&options).bit_count())
            clique |= 1<<j
            options &= graph[j]
        mask &= ~clique
        yield clique


def separate(mask,graph,splits):
    parts = list(components(mask,graph))
    if len(parts)>1:
        return "sum",parts
    best,key = None,None
    for union,groups in splits:
        found = [mask&g for g in groups if mask&g]
        if len(found)<2:
            continue
        total = (union&mask).bit_count()
        weight = (total-max(g.bit_count() for g in found),total,-len(found))
        if key is None or weight>key:
            best,key = (mask&~union,found),weight
    if key is not None and key[0]>1:
        rest,found = best
        return "max",[rest|v for v in found]
    i = max(bits(mask),key=lambda j:(graph[j]&mask).bit_count())
    return "max",[mask&~graph[i], mask&~(1<<i)]


def certify(episodes,budget=30000):
    mask,graph,splits,majority = conflict(episodes)
    cache = {}
    trace = sha256()
    actions = Counter()
    for i in bits(mask):
        for j in bits(mask):
            need(bool(graph[i]&(1<<j))==bool(graph[j]&(1<<i)))
    visits = 0

    def node(m):
        nonlocal visits
        if m in cache:
            return cache[m]
        visits += 1
        lower = witness(m,graph)
        groups = list(cover(m,graph))
        need(sum(groups)==m and sum(g.bit_count() for g in groups)==m.bit_count())
        for g in groups:
            for i in bits(g):
                need(((1<<i)|graph[i])&g==g)
        cap = len(groups)
        op = "pack"
        if cap>lower.bit_count() and visits<budget:
            op,children = separate(m,graph,splits)
            need(len(children)>1 and all(c and c!=m and c&m==c for c in children))
            common,union = m,0
            for c in children:
                common &= c
                union |= c
            need(union==m)
            # Check the branch inference using only edges, independently of the keys.
            previous = 0
            for c in children:
                current = c^common
                need(current and not current&previous)
                for i in bits(current):
                    need((graph[i]&previous)==(0 if op=="sum" else previous))
                previous |= current
            answers = [node(c) for c in children]
            if op=="sum":
                need(common==0)
                pick = sum(s for s,_ in answers)
                ceiling = sum(u for _,u in answers)
            else:
                need(op=="max")
                pick = max((s for s,_ in answers),key=int.bit_count)
                ceiling = max(u for _,u in answers)
            if pick.bit_count()>lower.bit_count():
                lower = pick
            cap = min(cap,ceiling)
        need(lower.bit_count()<=cap and lower&m==lower and all(not graph[i]&lower for i in bits(lower)))
        actions[op] += 1
        trace.update(repr((op,m,groups,lower,cap)).encode()+b"\n")
        cache[m] = lower,cap
        return lower,cap

    chosen,upper = node(mask)
    # Re-evaluate a feasible assignment directly against every original trace.
    table = {}
    for i in bits(chosen):
        for x,y in episodes[i]:
            need(table.setdefault(x,y)==y)
    replay = sum(all(table.get(x,-1)==y for x,y in row) for row in episodes)
    lower = max(replay,majority)
    need(chosen.bit_count()<=replay<=upper and lower<=upper)
    return dict(trials=len(episodes),internal=len(episodes)-mask.bit_count(),majority=majority,
                lower=lower,upper=upper,edges=sum(z.bit_count() for z in graph)//2,
                decisions=dict(actions),proof=trace.hexdigest())


def trie(trials):
    """Each row contains pairs of current features and the action at that step."""
    def value(rows):
        ends = 0
        groups = defaultdict(lambda:defaultdict(list))
        for trial,index in rows:
            if index==len(trial):
                ends += 1
            else:
                x,y = trial[index]
                groups[x][y].append((trial,index+1))
        return ends+sum(max(value(group) for group in acts.values()) for acts in groups.values())
    return value([(trial,0) for trial in trials])


def layouts(trials):
    for kind in ("current","previous","position","history"):
        converted = []
        for row in trials:
            result = []
            history = ()
            for j,(x,y) in enumerate(row):
                last = history[-1] if j else None
                history += (x,)
                choices = dict(current=x,previous=(last,x),position=(last,x,j),history=history)
                result.append((choices[kind],y))
            converted.append(result)
        yield kind,converted
