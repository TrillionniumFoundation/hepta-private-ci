"""Complete trace coverage with a per-trial index into deterministic history functions."""
from collections import defaultdict
from itertools import accumulate


def need(ok):
    if not ok:
        raise ValueError("mode certificate")


def modes(trials):
    """Return disjoint blocks, optimal simultaneously for every prefix of the ordered blocks."""
    def visit(ids,depth):
        stops = []
        groups = defaultdict(lambda:defaultdict(list))
        for i in ids:
            if depth==len(trials[i]):
                stops.append(i)
                continue
            x,a = trials[i][depth]
            groups[x][a].append(i)
        bins = [stops] if stops else []
        for choices in groups.values():
            # One observed history. A mode can emit at most one of the current actions.
            alternatives = []
            for child in choices.values():
                alternatives.extend(visit(child,depth+1))
            alternatives.sort(key=len,reverse=True)
            # Different observations need no separate indices.
            while len(bins)<len(alternatives):
                bins.append([])
            for i,block in enumerate(alternatives):
                bins[i].extend(block)
        return bins

    blocks = visit(range(len(trials)),0)
    need(sorted(i for block in blocks for i in block)==list(range(len(trials))))
    need(all(len(blocks[j-1])>=len(blocks[j])>0 for j in range(1,len(blocks))))
    for block in blocks:
        table = {}
        for i in block:
            key = ()
            for x,y in trials[i]:
                key += (x,)
                need(table.setdefault(key,y)==y)
    return blocks


def dynamic(trials):
    """Allocate a finite integer budget by general max-plus convolution on each label branch."""
    finished = sum(not t for t in trials)
    xs = {t[0][0] for t in trials if t}
    total = [0,finished] if finished else [0]
    for x in xs:
        sub = defaultdict(list)
        for row in trials:
            if row and row[0][0]==x:
                sub[row[0][1]].append(row[1:])
        exact = [0]
        for tail in sub.values():
            p = dynamic(tail)
            combined = [0]*(len(exact)+len(p)-1)
            for i,a in enumerate(exact):
                for j,b in enumerate(p):
                    combined[i+j] = max(combined[i+j],a+b)
            exact = combined
        total = [total[min(i,len(total)-1)]+exact[min(i,len(exact)-1)]
                 for i in range(max(len(exact),len(total)))]
    return total


def cost(trials,tags):
    # Per-event code with the tag, the observed history and all earlier emitted actions known.
    menu = defaultdict(set)
    lookup = []
    for tag,row in zip(tags,trials,strict=True):
        prefix = (tag,)
        visitor = []
        for x,y in row:
            prefix += (x,)
            menu[prefix].add(y)
            visitor.append(prefix)
            prefix += (y,)
        lookup.append(visitor)
    bills = [[(len(menu[k])-1).bit_length() for k in states] for states in lookup]
    return dict(total=sum(map(sum,bills)),max=max(map(sum,bills),default=0),
                first=sum(b[0] for b in bills if b),traces=sum(any(b) for b in bills))


def with_tags(trials,tags):
    buckets = defaultdict(list)
    for tag,row in zip(tags,trials,strict=True):
        buckets[tag].append(row)
    return sum(len(modes(group)[0]) for group in buckets.values())


def report(trials,teachers,tasks):
    need(len(trials)>0 and len(trials)==len(teachers)==len(tasks) and all(trials))
    need(set(teachers)==set(range(4)))
    blocks = modes(trials)
    profile = [0,*accumulate(map(len,blocks))]
    need(profile==dynamic(trials) and profile[-1]==len(trials))
    single = [None]*len(trials)
    first = [(row[0][0],) for row in trials]
    need(with_tags(trials,first)==profile[1])
    by_source = with_tags(trials,teachers)
    by_task = with_tags(trials,tasks)
    # Fix the first teacher in one group and omit the constant assignment.
    binary = [with_tags(trials,[(m>>i)&1 for i in teachers]) for m in range(2,16,2)]
    need(profile[1]<=max(binary)<=profile[min(2,len(blocks))])
    need(max(binary)<=by_source<=profile[min(4,len(blocks))])
    need(profile[1]<=by_task<=profile[min(len(set(tasks)),len(blocks))])
    return dict(coverage=profile,channels=len(blocks),bits=(len(blocks)-1).bit_length(),
                teacher=by_source,task=by_task,binary=binary,
                feedback=cost(trials,single),tagged_feedback=cost(trials,teachers))
