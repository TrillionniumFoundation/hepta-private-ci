"""Teaching-only negative certificate, without coordinate renaming or real outcomes."""
from functools import lru_cache


def possible(n, depth, allowance):
    """Can this depth identify all except at most allowance states?"""
    probes = [x for x in range(1 << n) if x.bit_count() in (0, 1, 2, n)]
    patterns = ((0, 1, 1, 1), (0, 1, 0, 0), (0, 1, 0, 1))
    signatures = []
    for m in range(1 << n):
        if m.bit_count() == 3:
            for b in (0, 1):
                for pattern in patterns:
                    signatures.append(tuple(b ^ pattern[(q&m).bit_count()] for q in probes))
    subsets = [sum(bit << i for i, bit in enumerate(col)) for col in zip(*signatures)]

    @lru_cache(maxsize=None)
    def feasible(state, room, missed):
        size = state.bit_count()
        if size <= 1+missed:
            return True
        if size > 2**room+missed:
            return False
        for split in subsets:
            a, b = state & split, state & ~split
            if not a or not b:
                continue
            cap = 2**(room-1)
            lower = max(0, a.bit_count()-cap)
            upper = missed-max(0, b.bit_count()-cap)
            for loss in range(lower, upper+1):
                if feasible(a, room-1, loss) and feasible(b, room-1, missed-loss):
                    return True
        return False

    answer = feasible((1 << len(signatures))-1, depth, allowance)
    return answer, feasible.cache_info().currsize
