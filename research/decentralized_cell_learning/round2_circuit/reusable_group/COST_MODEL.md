# What ownership reuse can and cannot remove

Let P be the number of policies (1–32), N the number of requests, E the cost
of checking the policy-count bound and complete router equality for those P
policies, B the additional cost of converting the owned vector into a boxed
slice, and R(x) the common numerical routing/decision work for request x.
Ignoring measurement overhead and ordinary implementation effects:

\[
T_{\mathrm{one\ shot}} = \sum_{n=1}^{N} R(x_n) + NE,
\qquad
T_{\mathrm{group}} = \sum_{n=1}^{N} R(x_n) + E + B.
\]

The removable work is therefore (N−1)E−B. This identity is an accounting
model, not a timing guarantee. E depends on equality's actual implementation:
the fixture's 441 router weights and seven biases are held by shared immutable
Arc allocations, which permit pointer-equality short circuits. The experiment
retains this construction. The constructor accepts independent equal values
for correctness, but that more expensive comparison is not substituted into
the measured baseline.

Both variants still perform N native router forwards, 4N per-policy decision
constructions, N shared-encoder driver calls and 4N selected child evaluations
in learned-lazy mode. Learned-eager also performs 16N unselected child
evaluations. Static pooled mode performs N encoder and 4N direct child calls.
The group's validation is construction work, not a router forward or a
training operation. The counters keep those categories separate.

Encoding, model parsing/validation, common policy construction, route
journaling, file/directory synchronization, selected inference, serialization
and process startup remain in full process wall/CPU measurements. A small
inner-loop saving can be dominated by these costs or by scheduling noise.
The predeclared finite-sample break-even calculation is conditional on the
observed median route delta, and is withheld when that delta is nonpositive.
Even a positive calculation does not prove a complete service speedup.

Every paired output must retain the original complete 60-class numerical
decision. There is no accuracy-versus-latency trade made by this optimization,
and it cannot repair the learned router's retained quality deficit relative
to the pooled baseline. Development adoption remains pooled.
