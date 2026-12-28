"""One legal mask per site, no binding arguments in the broadcast."""
from collections import defaultdict
from kernel import matching
from policy import History, state


def receive(frame,n):
    if len(frame)!=4 or any(not b or b>>n for b in frame):
        raise ValueError('bad availability mask')
    return [[a for a in range(n) if b>>a&1] for b in frame]


def clone(h):
    out = History()
    out.last = list(h.last)
    out.pairs.update(h.pairs)
    out.count.update(h.count)
    return out


def assign(h,allowed,order,mode,native):
    staged = clone(h)
    owners = defaultdict(list)
    for j in order:
        owners[h.last[j]].append(j)
    chosen,inputs = {},[]
    if mode=='optimal':
        for prev,rows in owners.items():
            cols = sorted({a for j in rows for a in allowed[j]},key=lambda k:(h.count[k],k))
            word = sum(1<<(4*i+t) for i,j in enumerate(rows) for t,a in enumerate(cols)
                       if a in allowed[j] and not h.pairs[prev,a])
            x = native(word)
            inputs.append(word)
            for i,j in enumerate(rows):
                for t,a in enumerate(cols):
                    if (x>>(4*i+t))&1:
                        assert j not in chosen and a in allowed[j]
                        chosen[j] = a
                        staged.observe(j,a)
    for j in order:
        if j not in chosen:
            owner = h if mode=='blind' else staged
            a = min(allowed[j],key=lambda a:(owner.priority(j,a),a))
            chosen[j] = a
            staged.observe(j,a)
    return chosen,inputs,len(staged.pairs)-len(h.pairs)


def propose(world,rep,mode,native):
    h = History()
    peers = [History() for _ in range(4)]
    current = list(world.initial)
    rng = state(world,rep)
    ids = {a:i for i,a in enumerate(world.symbols)}
    assert 1<=len(ids)<=4
    for t in range(16):
        order = [(j+t+rep)%4 for j in range(4)]
        options = [world.menu(j,s) for j,s in enumerate(current)]
        direct = [sorted({ids[e[0][0]] for e in menu}) for menu in options]
        frame = bytes(sum(1<<a for a in names) for names in direct)
        allowed = receive(frame,len(ids))
        assert allowed==direct
        bound = matching([{(h.last[j],a) for a in names if h.priority(j,a)[0]==0}
                          for j,names in enumerate(direct)])
        trials = [assign(peer,receive(frame,len(ids)),order,mode,native) for peer in peers]
        assert all(x==trials[0] for x in trials)
        chosen,inputs,gain = trials[0]
        greedy = assign(h,direct,order,'greedy',None)[2]
        assert greedy<=bound<=2*greedy and gain<=bound
        assert mode!='optimal' or gain==bound
        events = []
        for j in range(4):
            legal = [e for e in options[j] if ids[e[0][0]]==chosen[j]]
            e = rng[j].choice(legal)
            current[j] = e[2]
            h.observe(j,ids[e[0][0]])
            for peer,trial in zip(peers,trials,strict=True):
                peer.observe(j,trial[0][j])
            events.append((j,e,len(options[j])))
        yield events,gain,bound,greedy,inputs
