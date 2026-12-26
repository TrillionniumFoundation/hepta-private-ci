# Cost of a previously agreed choice of two synthetic session names

All identifiers here name variants of a local simulation.
The original public context remains the same size. The ordinary
encoder, session consumer and receipt logic are imported without
modification. No application access or authentication decisions
are made by the test. Endpoint zero has a simulated spending
balance B, and one fixed response costs eleven. The setup choice
declares whether the simulation can spend that amount. It does
not prove that a balance exists.

## Information

If before a synthetic session the receiver's public input is x
and either value of the predicate e = [B >= 11] remains possible
at that x, an exact receiver must distinguish two messages. With
the same transcript and the same x it would otherwise output
one answer in both cases. Even randomized zero-error decisions
must assign disjoint transcript support to the two states.
The worst case requires one binary distinction, and the average
conditional information carried about the predicate is H(e|x).
This is zero when x already determines e. A pre-existing choice
of two allowed labels can convey one distinction within an
existing fixed-width field. This consumes the freedom to use
that choice for anything else. If the session has only one
legal name, this construction does not apply.

The synthetic fixture has a shared ordinal, version,
spending rule and naming convention configured on both sides.
The sender prepares the ordinary public name for its level.
The receiver prepares two candidate headers locally. It reads
the ordinary opening header once, selects an exact match, and
passes those same buffered bytes to the unchanged consumer.
The payer requires the ordinary response matching that name.
Only then may this fixture enter service. No read of B occurs
on the receiving side. In the two-byte appendix control the
first header is followed by a Boolean byte and its echo, requiring
a separate read at both ends. Actual read attempts including
EOF are measured. Partial receives may increase these counts.

A stale naming version has neither legal candidate. A missing
receipt leaves an incomplete session. Neither permits service.
If the peers share exactly the same two names but *interpret*
them differently, even a correct echo cannot detect that
semantic disagreement. A versioned convention and agreed
meaning therefore remain preconditions. The fixture supplies
the ordinal, convention, mode and fault schedule. It never
silently synchronizes an unconfigured receiver.

## Cost and fallback

Wire cost is payload bytes plus eight units for each application
write. The comparison changes one opening on one root link.
Let N be the net amount relative to ordinary broadcast with
consistent names across m synthetic deployments, before any
extra provisioning. Let L be the cost of a failed negotiation.
For the tested early failures this is the already transmitted
opening, with no return message. A fresh broadcast fallback
pays all ordinary costs again after discarding the sunk attempt.
A common failure probability u for each deployment, independent
of that deployment's potential gain, gives expected net

    (1−u)N − umL − R

for aggregate ex-ante provisioning cost R. This mean does not
require independence between deployments. At R=0 and N>0
the strict positive region is u < N/(N+mL). In general require
N>R and u < (N−R)/(N+mL). Pricing lost response delivery as
a spent write requires increasing L by its actual cost. Real
timeouts, connection startup, endpoint programming and delay
are additional. With deployment-specific failure tied to gain,
replace the expression by a per-deployment weighted sum.
Without permission for a fresh fallback or the necessary
reserves there is no committed equivalent service.

If both conventions work, switching from the charged two-byte
appendix saves exactly two units per deployment, so its incremental
fixed and variable costs must total less than 2m to break even
when u=0. Relative to a working appendix with disagreement risk
only for the new convention, the improvement is
2m−u(N+mL)−R. This distinction can dominate the choice even
when both variants are individually profitable.
