"""Exhaustive four-way matching checks and independent replay at two public starts."""
from itertools import product
import sys
from policy import matching, World, local, privileged, share, streams, central


def greedy(groups,b):
    selected = set()
    for p in range(0,len(groups),b):
        picks = [min(opts-selected) for opts in groups[p:p+b] if opts-selected]
        selected.update(picks)
    return len(selected)


def check_bound():
    subsets = [{k for k in range(3) if mask>>k&1} for mask in range(8)]
    for groups in product(subsets,repeat=4):
        expected = max(len(set(chosen)-{None}) for chosen in product(*(x|{None} for x in groups)))
        assert matching(groups)==expected
        for b in (1,2,4):
            n = greedy(groups,b)
            assert n<=expected<=min(4,b+1)*n
    for b in (1,2,4):
        groups = [{0,j+1} for j in range(b)]+[{0}]+[set()]*4
        assert matching(groups[:4])==min(4,b+1) and greedy(groups[:4],b)==1


def check_walks(root):
    for d in ('blocks','ferry','gripper','miconic'):
        w = World(root,d)
        for r in (1,51):
            obs = [[e for _,e,_ in source] for source in local(w,r,'random')]
            assert obs==streams(d,r,w.tasks,w.env)
            assert [(j,e) for j,e,x in privileged(w,r)]==list(central(d,r,w.tasks,w.env,True))
            for batch in (1,2,4):
                before = list(w.initial)
                for chunk,benefit,opt in share(w,r,batch):
                    assert {j for j,_,_ in chunk}==set(range(4))
                    for j,event,size in chunk:
                        menu = w.menu(j,before[j])
                        assert event in menu and len(menu)==size
                        before[j] = event[2]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check_bound()
    check_walks(sys.argv[1])
    print('ok')
