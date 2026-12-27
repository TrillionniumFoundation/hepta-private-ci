# The closest protected output on a three-label simplex

Let p be the comparator, q the proposed distribution and b the
current nonnegative Brier allowance. For observation y with unit
vector e_y, the feasible set is

    sum r_i = 1,
    ||r−e_y||² <= ||p−e_y||²+b for all y.

Minimize ||r−q||². This also minimizes expected Brier loss if
the true conditional law equals q. There is no such calibration
assumption in scoring, so it need not minimize realized loss.
Each additional step is taken using its own current balance.

## Active constraints

The intersection with the affine plane is closed, bounded and
convex. It contains p, and the strictly convex objective has a
unique minimizer. Projecting any point outside the simplex onto
the simplex shortens its distances to all unit vectors and to q.
Thus the minimizer is a probability distribution even without
explicit positivity constraints. If b=0 the only solution is p,
by averaging loss differences with weights p. If q is feasible
return q. Otherwise b>0 gives a strictly feasible point p, so the
normal stationarity condition is necessary and sufficient. Since
each gradient already sums to zero it is simply

    q−r = sum_i lambda_i (r−e_i),

with nonnegative multipliers at binding constraints and zero
elsewhere. For u=r−p the loss differences are

    ||u||²+2 p·u−2 u_i.

Active indices therefore attain min u. Three-way equality would
require u=0 and b=0, excluded here.

### One active constraint

For active i, put

    R = (||p−e_i||²+b) / ||q−e_i||²,   a = sqrt(R).
    r = e_i + a(q−e_i).

An actual projection through this constraint requires 0<R<1.
It is optimal if u_j>=u_i for all j, because the multiplier is
1/a−1. For each j different from i this is equivalent to

    a (1+q_j−q_i) >= 1+p_j−p_i.

Both sides are nonnegative. Test the inequality by squaring
without approximating a.

### Two active constraints

Let h be the remaining index. Equal smallest coordinates of u
give u_i=u_j=−s and u_h=2s with s>0. Substitution gives

    6s²+6 p_h s = b,
    s = (sqrt(p_h²+2b/3)−p_h)/2.

Stationarity in coordinate h requires q_h >= r_h. Each of the
other multipliers equals q_h r_i/r_h − q_i. Nonnegativity is
equivalent to

    q_h − p_h >= 2s,
    q_h p_i − q_i p_h >= (q_h+2q_i) s for both i unequal to h.

A feasible s obeys s<=p_i for both such i. These conditions can
all be tested as s<=t for a rational t by testing t>=0 and
6t²+6 p_h t >= b. The multipliers add to q_h/r_h−1 and satisfy
all coordinates. This exhausts the possible optima.

## Checked rational output

Set K=2^80. Floor either active scalar to its K grid with integer
square roots and exact comparisons. In the two-active case the
result lies on the segment from p to the continuous minimizer,
so is feasible. Its distance to that point is at most sqrt(6)/K.
In the one-active case flooring a keeps the output on the simplex
but can violate another constraint. If the worst loss increase w
of this approximation exceeds b, shrink it toward p by factor
b/w. Convexity makes every loss increase at most b. Verify the
final inequalities with exact rational numbers.

The uncorrected one-active point has error at most sqrt(2)/K.
On the simplex each squared distance to a vertex is Lipschitz
with constant 2 sqrt(2), hence w<=b+4/K. The additional motion
is at most sqrt(2) times 4/(Kb). Here b is a positive integer
multiple of 10^−9. Thus the one-active error is less than
10^−14, even at the smallest positive budget. Also consider the
line solution at the same balance and take it if closer to q.
This leaves the bound on the objective gap intact. The line
uses the exact same worst-label test, with K+1 weights or the
previous 257 weights. No floating-point optimizer is used.

## Prefix validity

All arms floor realized savings in units of one billionth and
wait for their own previous observation before spending again.
The direct_cancel_allowance induction therefore applies unchanged.
Improvement of the one-step distance is a same-balance statement.
A different loss on one observation changes future balances. For
example take p=(1/3,1/3,1/3), q=(1,0,0) and b=2. Choosing q
attains the minimum distance but increases loss if the second
label occurs. The experiment tests the size and direction of
these differences on the actual repeated public benchmark.