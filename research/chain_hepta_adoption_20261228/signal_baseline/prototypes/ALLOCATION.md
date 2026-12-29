# Fixed allocation bounds after the compact readout

P234 matches earlier joint counts against new predictions. For each held
person, class and original row position modulo four, the 16-bin counts
record correct predictions with bits B=4 (baseline), M=2 (frozen mixture),
S=1 (spectral) and N=8 (compact signal). All 16 counts are nonnegative.
Summing across N recovers the earlier eight bins exactly. The DSADS
comparison fixes 1,186 previously wrong windows and loses 818 previously
right ones. The MHEALTH figures are 512 and 117. No new samples enter.

Here is an *exploratory* stricter decision criterion, separate from the
original checks of the two minima. A common, input-independent allocation
across B, S, M and N should increase the two subject-mean scores by at
least a target amount t. Minimize the maximum expected decrease across
all 49 individual subject or class scores. A single expected score is
not a realized trajectory.

Write x for the probabilities on S,M,N with the remainder assigned to B.
Let g be the vector of DSADS subject-mean gains, a and b the DSADS
recall losses for classes 1 and 11. The data give

* g = (-181, 262, 368) / 9120
* a = (266, 122, 82) / 480
* b = (-88, -19, 120) / 480

All three entries of a are positive, so a universal no-decrease rule
precludes any nonzero alternative share. More strongly, use
alpha=9608/15461 and r=153881/30922. The vector
alpha a + (1-alpha) b - r g equals (5547247/14842560, 0, 0).
Thus the worst loss is at least r times t. For a target of one percentage
point, the exact optimal maximum loss is 4.9764245521 percentage points.
The distribution (B,S,M,N)=(56899,0,4332,16074)/77305 meets both mean
constraints and attains the bound for all 49 groups. By scaling the
alternative shares linearly, equality holds from zero to a target
of 15461/408120 expressed as a fraction. The threshold was chosen for
sensitivity analysis. This calculation does not recommend deployment or
constrain input-aware policies or newly trained models.
