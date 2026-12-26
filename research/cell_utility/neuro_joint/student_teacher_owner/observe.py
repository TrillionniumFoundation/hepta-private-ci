"""Local observation diagrams. The finite world is only read by the evaluator."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product

from ..student_teacher_guard import law
from . import power

p,d,s,check = law.p,law.d,law.panel.s,power.check
BOTH = ("needed","always")
DISCLOSURES = ("needed","always","reward")


def intent(device,mode,added_permission):
    # Freeze the action before asking an extra question. No new submission is chosen from the answer.
    check(mode in BOTH)
    state = device.start()
    for _ in range(8):
        action = d.i.c.choose(state,d.i.c.FAMILY[p.BASE])
        if action>=0:
            visible = any(r[4] or r[5] for r in state.rows)
            extra = int(state.query<0 and (mode=="always" or not visible))
            if extra:
                check(added_permission)
                color = device.call(s.z.QUERY)
            else:
                color = state.query if state.query>=0 else int(visible)
            ok,answer,bill = device.finish(action)
            check(answer is None and bill==2*state.j+sum(state.bought)+extra)
            return color,action,extra,100*ok-bill
        state = state.advance(action,device.call(action))
    raise ArithmeticError("failed to finish")


def categories(lookup):
    roles = defaultdict(set)
    for world,row in lookup.items():
        roles[row[:p.n.ARMS]].add(world.kind)
    table = {row:0 if kinds=={"blind"} else 2 if kinds=={"color"} else 1 for row,kinds in roles.items()}
    check(len(table)==32 and sum(k==1 for k in table.values())==2)
    return table


def collision(table):
    vectors = tuple(sorted(table))
    edges = defaultdict(list)
    def minus(i,j):
        return tuple(u-v for u,v in zip(vectors[i],vectors[j],strict=True))
    for i,j in product(range(len(vectors)),repeat=2):
        if i!=j:
            edges[minus(i,j)].append((i,j))
    for v,choices in edges.items():
        for i,j in edges.get(tuple(50*u for u in v),()):
            for k,l in choices:
                left,right = (i,)+(l,)*50,(j,)+(k,)*50
                def code(side):
                    return Counter(table[vectors[x]] for x in side)
                if code(left)==code(right):
                    continue
                score = p.n.reference([vectors[x] for x in left])
                check(score==p.n.reference([vectors[x] for x in right]))
                return dict(left=[i,l],right=[j,k],counts=[1,50],
                            labels=[[code(side)[i] for i in range(3)] for side in (left,right)],
                            digest=p.n.root(score))
    raise ArithmeticError("missing cumulative-score collision")


class Audit:
    def __init__(self):
        self.pop = law.Population()
        self.labels = categories(self.pop.lookup)
        self.data = {}
        model = d.frozen()
        for world,row in self.pop.lookup.items():
            answers = [intent(s.Device(world,False),mode,True) for mode in BOTH]
            for color,action,extra,points in answers:
                check(color==int(world.kind=="color") and points+extra==row[p.BASE])
            check(answers[0][1]==answers[1][1] and answers[0][2]<=answers[1][2])
            vector,(ok,reads,q,item) = d.op.interact(s.Device(world,False),model[0],"binary",model[1])
            check(vector==row)
            label = self.labels[vector[:p.n.ARMS]]
            loss = row[p.BASE]-(100*ok-2*reads-q-item)
            self.data[world] = (label,answers[0][2],answers[1][2],loss)
        self.units = {k:self.profile(k) for k in (None,0,1,2,3)}
        self.evidence = self.verify()

    def profile(self,size):
        scores = [0]*6
        mass = 0
        for world,(label,*costs) in self.data.items():
            if (world.kind=="blind")!=(size is None):
                continue
            w = law.weights(world,(size,)*4)
            mass += w
            scores[label] += w
            for j,value in enumerate(costs,3):
                scores[j] += w*value
        check(mass==24*law.z.DEN**3)
        return tuple(F(total,mass) for total in scores)

    def verify(self):
        blind,color = Counter(),Counter()
        for world,row in self.pop.lookup.items():
            source = blind if world.kind=="blind" else color
            source[row[:p.n.ARMS]] += law.weights(world,(1,)*4)
        check(blind.total()==color.total())
        for v,k in self.labels.items():
            if k==0:
                check(blind[v]>0 and color[v]==0)
            if k==1:
                check(color[v]*12==25*blind[v] and blind[v]>0)
            if k==2:
                check(blind[v]==0)
        check(self.units[None][:3]==power.probabilities(F(1),"reward"))
        check(self.units[1][:3]==power.probabilities(F(0),"reward"))
        # Prove C >= (47/495) * (1 + 47*h/2) on each conditional item-count vertex.
        values = []
        for sizes in product((1,2,3),repeat=4):
            x = sum(law.weights(world,sizes) for world,(label,*_) in self.data.items()
                    if world.kind=="color" and label==2)
            exclusive = F(x,color.total())
            h = F(1,2**sum(sizes[:2]))
            margin = exclusive-F(47,495)*(1+F(47,2)*h)
            check(margin>=0)
            values.append(margin)
        check(min(values)==0)
        return dict(vertices=len(values),tight=values.count(0),minimum_margin=str(min(values)),
                    maximum_margin=str(max(values)),worlds=len(self.data),roles=Counter(self.labels.values()),
                    witness=collision(self.labels),
                    costs={str(k):list(map(str,row)) for k,row in self.units.items()})

    def model(self,rate,size):
        check(0<=rate<=256 and size in range(4))
        fraction = F(rate,256)
        mixed = tuple((1-fraction)*a+fraction*b for a,b in zip(self.units[None],self.units[size],strict=True))
        return mixed[:3],dict(zip(DISCLOSURES,(v/100 for v in mixed[3:]),strict=True))
