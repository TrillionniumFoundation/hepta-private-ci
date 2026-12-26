# Contrast identification and simultaneous causal replay

Assume the pinned public mock world is deterministic and unchanged by
a query. Let p be a policy path, t a request, A(p,t) its chosen action
and y(t,a) the binary lowest-feasible-price score, defined using both
responses. A score need not be known to the path. Let D be the set
of t with at least two different actions among the paths.

For any p and q,

    score(p) − score(q) = sum over t in D of
                            y(t,A(p,t)) − y(t,A(q,t)).

Outside D every summand vanishes. Inside D there are only two actions,
so two observed responses suffice. Outside D an infeasible response
certifies zero, and a feasible one with unseen alternative contributes
the same unknown bit to every path. If K_p is the sum of exact scores
on D and U the number of such unresolved rows, all totals have the
joint form K_p + h, 0 ≤ h ≤ U. These bounds are conservative given
only the inspected answers, without assuming that every completion
is realized in the same inventory. They do not identify the absolute
success rate. Exact relative differences, including the improvements
within each group, any differences in deterministic byte costs, and
all corresponding Shapley numerators survive cancellation.

## Why the replay is causal

Each endpoint and profile holds one 256-bit integer. Bit S of that
integer is the support decision in uploader coalition S. For a
request at a given cell, its active observation mask for each returned
action is the intersection of the membership mask for the cell with
the frozen set choosing that action. Set a profile bit in those columns
if its leg is usable. Clear that bit only for a complete negative
answer. The private policy keeps eight separate small tables. Actions
in a round are frozen before any requests are issued. Inductively the
full path obtains exactly its own chosen responses and every shadow
column obtains only its own selected responses. Extra observations
in the verifier never alter the selected path where the other arm was
chosen. Reversing application order preserves agreement under the
certified same-date evidence rules.

One fresh query per request is necessary in the stipulated execution.
This implementation issues one extra on D. We make no claim that
this is optimal with reuse between distinct requests or specialized
domain information. The two pair-only costs count the subset of actual
extra tool queries used by each separate comparison. They are
recoverable from the same causal paths since all columns are independent
of which other columns are present.

## Work and communication

The common decision array represents 384 × 256 bits and the private
tables 8 × 384 bits. For per-cell short-frame suppression, each touched
cell-endpoint entry carries four masks tracking the three positive
flags and the completeness flag. As the daily evidence join is bitwise
OR whenever compatible, one record is sent if any of its flags is new.
Count the bits per receiving column, and charge an overwritten endpoint
record once per changed endpoint, using the earlier 48-byte cap and
all headers and receipts. This is a logical representation size,
excluding Python object overhead, per-round temporaries and audit logs.

At byte price k/10000 and per-extra-call fee c, the relative audited
gain against reference r is

    K_full − K_r − (bytes_full − bytes_r) k/10000 − c |D|.

The same formula holds for a pair-only audit with D restricted to those
two paths. The actual cold-start and serving calls are identical in both
arms and cancel. This charges the audit entirely to full sharing.
CPU work and transfers of the verifier itself are separate; a production
budget must include them. The method supplies no proof of a real user's
counterfactual, truthful data delivery or externally enforceable reward.
