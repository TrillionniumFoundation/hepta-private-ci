"""Synthetic single-target stream with a response bit after a valid terminal action."""
from random import Random

from . import client as c

z,check = c.z,c.check
CASES = {"original":(8,0),"sparse":(1,1),"dense":(15,3)}


def sample(rng,condition):
    rate,size = CASES[condition]
    target,peer = rng.sample(range(4),2)
    before = rng.randrange(2)
    color = rng.randrange(16)<rate
    data = []
    for i in range(4):
        n = size or rng.randrange(1,4)
        goods = [(rng.randrange(4),rng.randrange(3)) for _ in range(n)]
        if i==target:
            # Condition on a uniformly chosen item's particular name and color by symmetry.
            goods[rng.randrange(n)] = (0,0)
        title = int(color and any(name==0 for name,_ in goods))
        hit = int(color and any(value==0 for _,value in goods))
        same = int(color and (0,0) in goods)
        pending = int((i in (target,peer))==before)
        data.append((0,pending,1-pending,title,title,hit,same))
    return z.p.World("color" if color else "blind",before,(False,)*4,tuple(data),1<<target)


class Device:
    def __init__(self,world,permission):
        self.world = world
        self.permission = permission
        self.state = z.start(world)
        self.done = False

    def start(self):
        check(not self.done and self.state.j==0)
        return self.state

    def call(self,action):
        check(not self.done and action in self.state.available(c.CAP,"both"))
        result = z.observe(self.world,self.state.j,action)
        self.state = self.state.advance(action,result)
        return result

    def finish(self,choice):
        check(not self.done and 0<=choice<1<<self.state.j)
        self.done = True
        return (int(choice==self.world.truth),self.world.truth if self.permission else None,
                2*self.state.j+sum(self.state.bought))


def stream(seed,condition,index,n):
    rng = Random(f"teacher-feedback-v1/{seed}/{condition}/{index}")
    for _ in range(n):
        yield sample(rng,condition)
