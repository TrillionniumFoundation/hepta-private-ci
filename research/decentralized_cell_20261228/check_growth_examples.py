from fractions import Fraction as F
from itertools import product

mean = lambda values: sum(values, F(0)) / len(values)
loss = ((F(0), F(1)), (F(1), F(0)))
old = mean(loss[0])
expanded = mean([min(row[x] for row in loss) for x in range(2)])
assert (old, expanded, expanded + F(3, 4)) == (F(1, 2), F(0), F(3, 4))

eta = F(1, 4)
true, estimate = (F(0), F(1, 2)), (eta, eta)
assert max(abs(a-b) for a, b in zip(true, estimate)) == eta
assert true[1] - min(true) == 2 * eta

reference, perturbed, bound = F(0), F(1, 20), F(1, 20)
for gain, error in ((F(2), F(1, 10)), (F(3), F(1, 5))):
    reference = gain * reference
    perturbed = gain * perturbed + error
    bound = gain * bound + error
assert abs(perturbed-reference) == bound == F(4, 5)

state = (F(1), F(1))
for _ in range(4):
    state = (state[0]/2 + 3*state[1]/4,
             3*state[0]/4 + state[1]/2)
assert state == (F(625, 256),) * 2
A, w, q = ((F(0), F(2)), (F(1, 8), F(0))), (F(4), F(1)), F(1, 2)
assert all(sum(A[i][j]*w[j] for j in range(2)) == q*w[i] for i in range(2))

candidate = F(1, 4)
assert [mean([loss[k][x]-candidate for x in range(2)]) for k in range(2)] == [F(1, 4)]*2
assert mean([min(loss[k][x]-candidate for k in range(2)) for x in range(2)]) == F(-1, 4)
checked = 0
for entries in product((F(0), F(1)), repeat=4):
    table = (entries[:2], entries[2:])
    fixed = min(mean(row) for row in table)
    selectors = [mean([table[s[x]][x] for x in range(2)])
                 for s in product(range(2), repeat=2)]
    oracle = mean([min(table[k][x] for k in range(2)) for x in range(2)])
    assert min(selectors) == oracle <= fixed
    checked += 1
assert checked == 16
print("All exact checks passed; 16 loss tables and 64 selectors enumerated.")
