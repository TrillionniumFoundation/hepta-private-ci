"""Exact interaction/depth control and a single dispatcher for the original focus procedure."""
from collections import Counter
from functools import lru_cache
from itertools import combinations_with_replacement, product
from pathlib import Path
import hashlib
import json
import random
import subprocess
import sys
import tempfile

from frontier import Pool,limits,minimum,HERE,DOMAINS,PIN,fit,collect,env_step
from actors import controller,plan,models,History,positions
from proof import choose,episode,receive,state,certify


def serial(w,ids,seed,fn):
    # Only current legal keys and one-byte menus are visible to the policy.
    h,cap = History(),{}
    previous = now = [w.start[j] for j in ids]
    rng = state(w.w,seed)
    extra = [random.Random(f'bind/{w.d}/{seed}/{j}') for j in range(4)]
    trace = []
    for t in range(6):
        frame = bytes(w.wire(j,s) for j,s in zip(ids,now,strict=True))
        rows = receive(frame,len(w.ids))
        actions = choose(rows,h,[(seed+t+j)%4 for j in range(4)],'past',cap,fn)[0]
        ends = []
        for i,v in enumerate(actions):
            s = now[i]
            legal = w.legal(ids[i],s)
            keys = list(legal)
            a = w.w.symbols[v]
            pool = [k for k,(name,_) in enumerate(keys) if name==a]
            k = rng[i].choice(pool)
            best = list(positions(previous[i],s,keys,a,t==0))
            code = keys[k if k in best else extra[i].choice(best)]
            end = env_step(legal[code],s)
            ends.append(end)
            trace.append((code,s,end))
            if rows[i][v]:
                cap[v] = min(cap.get(v,7),rows[i][v])
            h.observe(i,v)
        previous,now = now,ends
    return trace


def matched(w,fn):
    counts,sha = Counter(),hashlib.sha256()
    for j,ids in enumerate(combinations_with_replacement(range(8),4)):
        seed = 9185+j
        original = episode(w.w,ids,seed,fn,w.menu,w.wire)
        shadow = serial(w,ids,seed,fn)
        assert original==shadow[:16] and len(shadow)==24
        sha.update(repr([k for k,s,t in shadow]).encode())
        for n in (16,24):
            if fit(collect(shadow[:n]))==w.target:
                counts[n] += 1
    assert counts[24]==330
    return dict(exact=counts,digest=sha.hexdigest())


def domain(root,d,fn):
    w = Pool(root,d)
    tables,single,hist = limits(w)
    walk = controller(w)
    good = models(w,walk)
    generic = {}
    for method in ('first','active'):
        first = []
        for j in range(8):
            hits = [n for n in range(1,25) if good(((j,method,n),))]
            assert not hits or hits==list(range(hits[0],25))
            first.append(hits[0] if hits else None)
        generic[method] = first
    assert all(n and n<=12 for n in generic['active'])
    frames = [w.wire(j,s) for j,s in enumerate(w.start)]
    solo = []
    options = {()}
    for j,b in enumerate(frames):
        row = receive(bytes([b]*4),len(w.ids))[0]
        local = {w.w.symbols[k]:v for k,v in row.items()}
        script = plan(d,[local]*4,False)[0]
        assert len(script)==single[j] and good(((j,script,len(script)),))
        solo.append(script)
        options.add(script)

    @lru_cache(None)
    def bound(group,t):
        return minimum(tables,group,(t,)*4,w.full)

    counts = Counter()
    for ids in product(range(8),repeat=4):
        group = tuple(sorted(ids))
        decoded = receive(bytes(frames[j] for j in ids),len(w.ids))
        rows = [{w.w.symbols[k]:v for k,v in row.items()} for row in decoded]
        for fast in (False,True):
            seq = plan(d,rows,fast)
            options.update(seq)
            t = max(map(len,seq))
            b = sum(map(len,seq))
            assert good(tuple((j,a,len(a)) for j,a in zip(ids,seq) if a))
            assert b==bound(group,t)
            if fast:
                assert bound(group,t-1) is None
            else:
                assert b==min(single[j] for j in ids)
        # Execute exactly the charged number of real transitions in each slot.
        for budget in [(4,4,4,4),(6,6,6,6),(5,5,5,1),(7,7,7,3),(8,8,7,1)]:
            use = [solo[j] for j in ids]
            if budget==(5,5,5,1) and d=='blocks' and all('unstack' not in r for r in rows[:3]):
                use[1] = ('pick-up','put-down')
            run = tuple(sorted(zip(ids,use,budget,strict=True)))
            ok = good(run)
            counts['-'.join(map(str,budget))] += int(ok)
            if budget==(4,4,4,4):
                assert ok==(bound(group,4) is not None)
            else:
                assert ok
    dictionary = sorted(options)
    assert len(dictionary)*25<=256
    for i in range(len(dictionary)):
        for n in range(25):
            assert divmod(bytes([25*i+n])[0],25)==(i,n)
    return dict(frontier=hist,one=single,adaptive=generic,fixed=counts,
                common={a:sorted(v) for a,v in w.common.items()},checked=w.visits,
                local=tables,commands=dictionary,shadow=matched(w,fn))


def main(root,repo):
    git = ['git','-C',root]
    assert subprocess.check_output(git+['rev-parse','HEAD'],text=True).strip()==PIN
    subprocess.run(git+['diff','--exit-code','HEAD','--',*['classical/'+d for d in DOMAINS]],check=True)
    with tempfile.TemporaryDirectory() as folder:
        fn,meta = certify(repo,Path(folder))
        return dict(native=meta,domains={d:domain(root,d,fn) for d in DOMAINS})


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    out = json.dumps(main(*sys.argv[1:3]),sort_keys=True,separators=(',',':'))+'\n'
    if '--verify' in sys.argv:
        assert (HERE/'results.json').read_text()==out
        print('ok')
    else:
        print(out,end='')
