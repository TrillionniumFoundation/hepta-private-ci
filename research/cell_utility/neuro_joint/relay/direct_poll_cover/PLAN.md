# Tight observation and cost bounds for approving a single-symbol edge

Use direct_poll_probe's same conditions, known response map, five
uniform marginal states, one prearranged ninth byte, and its prior
fee and effective class threshold. Require certainty of accepting the
shared class after the planned number of observations. Prove the
unavoidable false approval probability after N iid campaigns, even
if their receiver delay indices were visible and probe strategies
adapt to previous observations. Test whether legitimate receipt prefixes
attain the same bound without this additional information.

Use the union of all five destination states and all attainable source
symbols. At each node check whether the observed history determines if
the received symbol matches the hypothetical fully shared one for
the actual destination state. If unresolved, the probe must continue
along the existing paid proposal until an observation, budget guard
or forced termination. Check terminal-bill visibility separately.
Exhibit unresolved witness pairs when a matching history cannot be
distinguished. Exclude the terminal drain contents and hidden success
labels. Prove the earliest resolving strategy minimizes charge on each
path among controllers required to resolve every case, under the same
source, ordering and oracle response rules. Verify charge monotonicity
on all paths with a split-count bound and exhaustive size checks.
Compare local cost and every fixed-cut probe at the attained risk.
Report conditional prepaid and mean expenditures and the worst changes
against the no-edge local control.

Finally compare a plain fixed number of campaigns against ending the
test immediately on the first detected mismatch. Give exact expected
charges for all pure effective delay classes and the break-even mixtures
with each nonshared class separately. These are iid expectations and
do not assume advance knowledge of later payments. Include a synthetic
case requiring a terminal bill to resolve a mismatch, a completely
unresolvable one, and a case in which branching stops earlier than
every deterministic precommitted cut. Preserve the existing limitations
on real clocks, fixed campaign outcomes, deployment charges, and user
data. No additional labels or raw messages are released.
