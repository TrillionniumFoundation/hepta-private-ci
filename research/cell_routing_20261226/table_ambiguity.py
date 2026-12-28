"""Exhaust the permutation prior and all alternative last targets on six symbols."""
from itertools import permutations
from table_run import finish, sequence


def verify(v=6):
    patterns = 0
    fits = 0
    mismatches = 0
    for order in permutations(range(v)):
        path = tuple(zip(order[:-1],order[1:],strict=True))
        completed = finish(v,path)
        assert completed==path+((order[-1],order[0]),)
        patterns += 1
        for y in range(v):
            world = path+((order[-1],y),)
            for start in order:
                a = sequence(completed, start, v)
                b = sequence(world, start, v)
                assert (a==b)==(y==order[0])
                fits += int(a==b)
                mismatches += int(a!=b)
    return patterns, fits, mismatches


if __name__=="__main__":
    print(verify())
