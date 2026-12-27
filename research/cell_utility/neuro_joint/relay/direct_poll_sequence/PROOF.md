# From one-campaign constraints to an exact schedule length

Use milli-success units. At the warm purchase boundary t=144/151,
the lower-power action W collects 7 in the shared class and -144
in each nonshared class. Its probability of seeing a transcript
compatible with the shared class is x=748/755 in a law mixing t
shared mass and the rest in any nonshared classes. A higher-power
action H earns -5 in every class and has compatibility y=741/755
in each of these boundary laws. H runs the local policy but also
pays to monitor the signal. The most permissive test with perfect
acceptance at the shared class may reject every incompatible sample.

Every deterministic action belongs to one of two groups proved by
the previous subset calculation. If it cannot detect the missed
mismatch at destination index zero, it can detect at most one of the
two disagreements in each nonshared class. W matches or improves
both its shared payoff and its power in every class. If it detects
this mismatch, its shared payoff is at most -5 and H detects both
possible disagreements in every nonshared class. This domination
applies to shared payoff and support testing. It does not optimize
task performance under other laws. Skipping the signal entirely
cannot detect any mismatches and has shared contribution at most
zero over the no-signal optimum. With preinstalled rules W dominates
that option for this criterion.

For a predetermined N and a weak count a, every sequence compatible
with shared delay must pass. Under independent campaigns their joint
probability at the least favorable boundary is at least

    R(a) = x^a y^(N-a).

The two stated actions attain equality by rejecting incompatible
records. Laws farther below t have smaller compatibility. Shared
payoff before setup is 7a-5(N-a). Optimize the deterministic count
by taking the largest a satisfying R(a)<=alpha. For a randomized
schedule choose the complete plan once at the start and keep its
identity in the observation history. Perfect approval is required
for almost every such draw at the shared class. The mean compatibility
is therefore at least the expectation of R(a). Since x/y>1, the
linear interpolation between integer samples of R is strictly
convex at the knots. For a given mean count the cheapest compatibility
is achieved by randomizing between its neighboring counts. Equivalently,
with k the largest feasible integer, choose k+1 with probability

    (alpha-R(k))/(R(k+1)-R(k))

unless k=N, in which case no draw is required. This constraint holds
on average over the draw. A contract requiring the risk limit even
conditional on the realized schedule must use a deterministic bound.
A fixed schedule of a given count can use W first and H second since
ordering does not affect the tested quantities. The implementation
checks every smaller positive N for strict shared profitability. Its
optimality claim excludes adaptive rescheduling, stopping upon failure,
unknown changes in the outcome map or marginal laws, and different
perfect-acceptance requirements.

For any effective shared class mass p, the mounted schedules give
expected incremental net

    (151p-144)a - 5(N-a) - C,

where a can be the random count's expectation and C is the total
fixed installation charge. The contract compares against an already
installed local policy. We separately price preloaded, four explicit
length bytes only, and always installing W plus four length bytes.
The last scenario charges for this transfer before use independently
of the draw. Lengths are unsigned big-endian 16-bit counts. The local
monitor, caller, reference support and receiving order are assumed
available at both relevant parties. No entropy generation fee is
assigned. The gross upper bound uses observed maxima of each deployed
policy and does not use expected gains to fund acquisition.
