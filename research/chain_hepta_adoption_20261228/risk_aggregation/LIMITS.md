# Why the owner layout can move the reported tail

Use n equally weighted items, m disjoint equal-size shards of size s, with
s a positive multiple of four. Each shard retains its largest r=s/4 changes
and the local estimator pools the mr selected changes. Write a_i for the
global losses sorted in descending order with ties resolved by index.

For a prefix of t ordered items let c_j count its items on shard j. The number
selected within the prefix is F(t) = sum_j min(c_j,r). For any pair of
partial counts 0 < a <= b < s, move min(a,s-b) units from a to b. Since
the increments of min(c,r) are nonincreasing, this operation cannot increase
F. Repeating leaves full shards and at most one partially filled shard.
Consequently F(t) >= floor(t/s) r + min(t mod s,r). Also F(t) <= min(t,mr).
One partition into successive blocks of sorted values attains every lower
bound at once, and cyclic rank assignment attains every upper bound.

The sum retained equals mr times the last value plus the sum over t from
1 to n-1 of F(t) times (a_t-a_{t+1}). All increments are nonnegative.
The two partitions thus attain the exact minimum and maximum even for
negative changes and ties. Dividing by mr gives bounds on the local estimate.
The maximum equals the true upper-quarter mean, so local pooling can
understate it. These are descriptive bounds for the given numbers.
The equal-size assumption matters. This calculation does not identify
statistical uncertainty in a new population.

Run python3 -ISBO limits.py to enumerate small signed and tied cases.
Supply the JSON from paired.py as an optional argument to verify both
extrema for the observed scores, including a separate dynamic program
that checks every feasible prefix length.
