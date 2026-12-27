"""Exhaustively sum all completions and check exact distance and multiplicity counts."""
from collections import Counter
from itertools import product
from math import prod
import random
from saved import check,quality
from text_distance import posterior


def test():
    rng = random.Random(19)
    weights = {97:2,98:5,99:3}
    completions = 0
    for trial in range(300):
        guess = bytes(rng.choices(b"abca",k=rng.randrange(9)))
        x = bytes(rng.choices(b"a_b_c",k=rng.randrange(8)))
        target = Counter()
        for w in product(weights,repeat=x.count(95)):
            it = iter(w)
            y = bytes(next(it) if c==95 else c for c in x)
            d = (1-quality(0,guess,y))*max(1,len(y),len(guess))
            target[int(d)] += prod(weights[b] for b in w)
            completions += 1
        check(target==posterior(guess,x,weights),"distance law")
    print(dict(cases=300,completions=completions))


if __name__=="__main__":
    test()
