# Fixed schedules for releasing training aggregates

Predeclare before the new fit. Earlier retail A and teacher scores are public.
This is defensive analysis of public simulations and fair synthetic bits.
No private deployment, individual identification or evaluation on B.
Training is limited to the two archival demonstration sets already pinned in
[registration](../registration.json). Do not use on-policy corrections. Their
future selection can change when one source changes. Use the original exposed A
simulator only for measuring utility, with the existing account roster fixed.

## Unit, timing, and recipient

One unit is all retained demonstration rows from both teachers for one of the
76 fixed training task slots, including a zero contribution if necessary.
The adjacent data set zeroes one complete slot. The task universe, exposure
filter, queries, release times, group assignment and expiration schedule are
public and fixed independently of the private contribution in this model.
This does not protect membership in that public universe, a changed schedule,
or a person with multiple tasks. Rank slots by the canonical digest of
`["release-v1", task_key]`. Expire the first 16 in order and retain 60.

The receiver obtains only the indicated sums, never individual rows, task
digests, separate teacher blocks, withheld labels, exact population statistics
or unnoised derivative updates. The trusted training owner has full access.
Each sum concatenates the three upper triangular Gram matrices and the three
right-hand sides of the frozen profile, with 7,995 scalar coordinates.
Compare six schedules at the same final retained inventory.

| Schedule | Exact inventory of released vectors |
| --- | --- |
| global_1 | Global initial snapshot and after each removal |
| global_4 | Global initial snapshot and after each four removals |
| global_16 | Global initial and final snapshots |
| fixed_8 | All eight original task buckets both at start and at finish |
| disjoint | Four independent cohorts of four expiring together and one retained cohort, all sent once |
| final | Only the final global snapshot |

Disjoint cohorts require the expiration plan in advance. Final-only offers
no initial readout. Report release count, arithmetic update count, logical
bytes, delay in removal events, and which submitted vectors are combined
for the last model. A receiver may retain any previous message.

## Exact disclosure bounds

Let A be the schedule matrix with one binary row per released sum. A scalar
coordinate of the receiver's observations is A x. An individual coordinate
is determined for every unrestricted x exactly when its unit row belongs to
the row space of A. Membership gives a linear combination. Otherwise there
is a vector in the null space with a nonzero entry at that slot, so two inputs
are observationally identical with different values at that slot. Rank
tests are over rational numbers. Failure of this test offers no anonymity
guarantee under additional knowledge or constraints.

For independent fair synthetic bits, group equal nonzero columns. Check
that the distinct columns are independent. Then the transcript determines
the sum of each group, and vice versa. A group of m bits contributes the
entropy H(m) of Binomial(m, 1/2) to the transcript. This gives a lower bound
in bits on the mean length of any exact prefix code for that transcript.
For one member the information is H(m) - H(m-1), by conditioning on its
value. An all-zero column contributes no information. Report average and
maximum per-slot information, including omitted slots in the average.
These bits characterize only this synthetic prior.

## Noisy release bound

Clip each complete task vector u to u min(1, C / ||u||₂), leaving zero fixed.
Use independent Gaussian noise of standard deviation σ on every transmitted
coordinate of every scheduled vector. Under zeroing adjacency, a single
task shifts each affected sum by norm at most C and affects at most K
messages. Concatenated sensitivity is at most C sqrt(K), including the
initial release. Replacement by a different nonzero task has bound 2 C sqrt(K).

For two fixed means with normalized distance d, the log likelihood ratio
under the first Gaussian has distribution d²/2 + d Z for standard normal Z,
by expanding both squared distances. Set z = sqrt(2 log(1/δ)). Outside an
event of probability at most δ the ratio in log units is at most
d²/2 + d z, using the Gaussian moment bound. Integration over any event
and interchange of the means gives the two directional approximate
differential privacy inequalities. For one entire schedule set
t = sqrt(z² + 2 ε) - z and σ = C sqrt(K) / t. If independent schedules or
repetitions are all released, add the squared normalized distances before
applying the same bound. Releasing an exact aggregate alongside a noisy one
invalidates this protection. The numerical simulation uses public seeds
and published references. It offers no actual secrecy.

## Utility and cost

Use C in {16, 64, 256}, ε in {2, 8}, δ = 10^-6 and 32 independent replicates
per schedule and pair. Use a NumPy generator seeded 24122711, schedules
in table order, then C, ε and replicate. For every replicate simulate each
message's independent noise, combining only the prescribed latest messages.
Compare an exact unclipped baseline and clipping alone. For noisy readouts
mirror the noisy upper triangle, set negative Gram eigenvalues to zero,
and compare ridge 4 with ridge 4 + 2 sqrt(65) σ_final where σ_final includes
summation across the final messages. Limit coefficients to [-8,8] before
Q24 rounding. The two readouts are postprocessing of the same realization.

Score every A task by the first incorrect visited action, using the same
2,156 cases, eligible approved writes and wrong proposal definition as the
[original simulator](../../student/RESULTS_A.md). A correct-path cache is
allowed only with exact checks against independent full execution of the
unclipped final model and at least one noisy model. Report means and
replicate dispersion. A predeclared descriptive utility pass requires mean
completion no more than 5 percentage points below the exact final model,
mean eligible approved write completion at least 90%, and wrong proposal
rate no more than 5 points above the exact final model. Report failures.
This is a weak retention threshold on an exposed proxy, not a deployment
criterion. Report logical arithmetic and wire costs, separating noiseless
uint16 from float64 messages. No claims about wall time or wide-area traffic.
