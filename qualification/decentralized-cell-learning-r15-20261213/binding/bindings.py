"""Keep the action name. Only local current facts and legal arguments rank its bindings."""
from functools import lru_cache
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/'joint'),str(HERE.parent/'local')]
from assign import assign, receive
from policy import World,History,state
from solver import problem, ground, applicable, env_step, lift


def world(root,d,alternate):
    w = World(root,d)
    if alternate:
        w.tasks = [problem(p) for _,p in w.files[4:8]]
        w.initial = [s for _,s,_ in w.tasks]
        all_rules = [list(ground(w.env,obj,s)) for obj,s,_ in w.tasks]

        @lru_cache(maxsize=1024)
        def menu(j,s):
            return [(k,s,x) for k,g in all_rules[j] if applicable(g,s)
                    and (x:=env_step(g,s))!=s]
        w.menu = menu
    return w


class Binding:
    def __init__(self,w,r,j,rule):
        self.seen = {}
        self.rule = rule
        self.rng = random.Random(f'bind/{w.name}/{r}/{j}')

    def choose(self,s,actions,base):
        if self.rule=='random':
            return base
        name = actions[base][0]
        rows = {i:lift(s,args) for i,(a,args) in enumerate(actions) if a==name}
        previous = self.seen.get(name)
        def score(i):
            facts = rows[i]
            if self.rule=='max':
                return -len(facts)
            if self.rule=='drop' and previous is not None:
                return len(facts & previous),len(facts)
            return len(facts)
        m = min(map(score,rows))
        choices = [i for i in rows if score(i)==m]
        k = base if base in choices else self.rng.choice(choices)
        self.seen[name] = rows[k] if previous is None else rows[k]&previous
        return k


def local_walks(w,r,rule):
    rng = state(w,r)
    for j,s in enumerate(w.initial):
        chooser,h,seq = Binding(w,r,j,rule),History(),[]
        for _ in range(32):
            opts = w.menu(j,s)
            keys = [e[0] for e in opts]
            scores = [h.priority(j,a) for a,_ in keys]
            limit = min(scores)
            base = rng[j].choice([i for i,x in enumerate(scores) if x==limit])
            ix = chooser.choose(s,keys,base)
            assert keys[ix][0]==keys[base][0]
            seq.append(opts[ix])
            s = opts[ix][2]
            h.observe(j,keys[ix][0])
        yield seq


def coordinated(w,r,mode,rule,native):
    h,current,rng = History(),list(w.initial),state(w,r)
    ids = {a:i for i,a in enumerate(w.symbols)}
    assert 1<=len(ids)<=4
    local = [Binding(w,r,j,rule) for j in range(4)]
    for t in range(8):
        opts = [w.menu(j,s) for j,s in enumerate(current)]
        keys = [[e[0] for e in s] for s in opts]
        frame = bytes(sum(1<<a for a in {ids[k] for k,_ in s}) for s in keys)
        allowed = receive(frame,len(ids))
        order = [(r+t+j)%4 for j in range(4)]
        name = 'optimal' if mode=='stable' else mode
        picks,_,gain = assign(h,allowed,order,name,native)
        if mode=='stable':
            old,_,count = assign(h,allowed,order,'greedy',None)
            assert count<=gain
            if count==gain:
                picks = old
        for j,group in enumerate(keys):
            ix = rng[j].choice([i for i,(a,_) in enumerate(group) if ids[a]==picks[j]])
            k = local[j].choose(current[j],group,ix)
            assert ids[group[k][0]]==picks[j]
            current[j] = opts[j][k][2]
            h.observe(j,picks[j])
            yield opts[j][k]
