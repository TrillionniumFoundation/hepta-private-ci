"""Choice is local. A shared update carries only the selected action ID."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'active'))
from replay import cases, domain, problem, central, streams
from solver import ground, applicable, env_step


class World:
    def __init__(self,root,d):
        self.name,self.files = d,cases(root,d)
        self.env = domain(self.files[0][1].parent/'domain.pddl')
        self.tasks = [problem(p) for _,p in self.files[:4]]
        self.initial = [s for _,s,_ in self.tasks]
        self.symbols = sorted(self.env)
        assert len(self.symbols)<=256
        pool = [list(ground(self.env,obj,s)) for obj,s,_ in self.tasks]

        @lru_cache(maxsize=4096)
        def menu(j,s):
            valid = []
            for key,rule in pool[j]:
                if applicable(rule,s):
                    end = env_step(rule,s)
                    if end!=s:
                        valid.append((key,s,end))
            assert valid
            return valid
        self.menu = menu


class History:
    def __init__(self):
        self.count,self.pairs = Counter(),Counter()
        self.last = [None]*4

    def observe(self,j,token):
        self.pairs[self.last[j],token] += 1
        self.last[j] = token
        self.count[token] += 1

    def priority(self,j,token):
        return self.pairs[self.last[j],token],self.count[token]


def matching(offers):
    """Maximum number of distinct unseen pairs obtainable in one four-source round."""
    owner = {}

    def seek(j,visited):
        for edge in offers[j]:
            if edge in visited:
                continue
            visited.add(edge)
            if edge not in owner or seek(owner[edge],visited):
                owner[edge] = j
                return True
        return False
    return sum(seek(j,set()) for j in range(len(offers)))


def state(world,rep):
    return [random.Random(f'r15/{world.name}/active/{rep}/{j}') for j in range(4)]


def local(world,rep,mode):
    rng = state(world,rep)
    for j,start in enumerate(world.initial):
        log,hist = [],History()
        s = start
        for _ in range(64):
            choices = world.menu(j,s)
            def score(e):
                a = e[0][0]
                if mode=='random':
                    return 0
                return hist.priority(j,a) if mode=='local' else hist.count[a]
            best = min(map(score,choices))
            event = rng[j].choice([e for e in choices if score(e)==best])
            s = event[2]
            hist.observe(j,event[0][0])
            log.append((j,event,len(choices)))
        yield log


def share(world,rep,batch,scramble=False):
    assert batch in (1,2,4)
    peers = [History() for _ in range(4)]
    direct = History()
    order = [(j+rep)%4 for j in range(4)]
    wire = [{name:(t+(j if scramble else 0))%len(world.symbols)
             for t,name in enumerate(world.symbols)} for j in range(4)]
    current,rng = list(world.initial),state(world,rep)
    for _ in range(16):
        menus = {j:world.menu(j,current[j]) for j in order}
        offers = [{(direct.last[j],wire[j][e[0][0]]) for e in menus[j]
                   if direct.priority(j,wire[j][e[0][0]])[0]==0} for j in order]
        bound = matching(offers)
        start = len(direct.pairs)
        turns = []
        for i in range(0,4,batch):
            messages = []
            for j in order[i:i+batch]:
                choices = menus[j]
                ids = [wire[j][e[0][0]] for e in choices]
                scores = [peers[j].priority(j,a) for a in ids]
                assert scores==[direct.priority(j,a) for a in ids]
                best = min(scores)
                index = rng[j].choice([k for k,x in enumerate(scores) if x==best])
                event = choices[index]
                current[j] = event[2]
                messages.append((j,bytes([ids[index]])))
                turns.append((j,event,len(choices)))
            for j,msg in messages:
                for peer in peers:
                    peer.observe(j,msg[0])
                direct.observe(j,msg[0])
        gained = len(direct.pairs)-start
        assert gained<=bound<=min(4,batch+1)*gained
        yield turns,gained,bound


def privileged(world,rep):
    """Reuse the active/central selection order and inspect every site's current options."""
    current = list(world.initial)
    h,used = History(),Counter()
    rng = random.Random(f'menu/{world.name}/{rep}')
    for _ in range(64):
        all_choices = [(j,e) for j in range(4) for e in world.menu(j,current[j])]
        def score(x):
            j,e = x
            return (*h.priority(j,e[0][0]),used[j])
        best = min(map(score,all_choices))
        j,event = rng.choice([x for x in all_choices if score(x)==best])
        h.observe(j,event[0][0])
        used[j] += 1
        current[j] = event[2]
        yield j,event,len(all_choices)
