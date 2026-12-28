# Student-controlled retail tasks, version 1

Freeze before fitting or running a student on the new tasks. As of registration
the investigators have inspected the six prior simulation archives, including
aggregate outcomes and teacher action counts, the retail tool implementations
and the inventory of 500 simulated accounts and 1,000 orders. A preliminary
substring scan left 385 accounts with orders. This is a **new proxy
environment** using the original offline database and tool method bodies.
It is not an official τ² score, an external blind trial, a live user or an
authorization to execute a real transaction. No challenge may be used for pay.

## Split and environment

Use Sierra Research tau2-bench commit 9daa383b5fe51615248e320759c86a9e100ba5fa.
Reject a user whose identifier, email or any order ID occurs case-insensitively
in any of the three previous retail archives in inputs.json. Use a single order
per remaining account with orders. Sort by the SHA-256 of compact JSON
["retail-order-v1",order_id] and take the first within each account. Sort
accounts similarly with "retail-account-v1" and the user ID. The first fifth
(floor) is feedback, the next two fifths (to floor 3N/5) is evaluation A,
and the rest is sealed B. One account is one unit. No product, item or address
disjointness claim. The database, including order status frequencies, is public.

Each account gets four requests, in both email and name plus zip modes. Ask
for status, cancellation, a shipping address change, or return of all items.
For each proposed write task include both a confirming and a refusing user.
Always start from a clean database snapshot. No order is shared between
accounts. Handle pending versus delivered versus other status explicitly.
A user supplies the order ID, contact fields and request-specific slots.
A deterministic binder prepares arguments from visible slots and current
tool returns. The student chooses authentication, reading the order, and
the operation or a non-mutating answer. A wrong or unavailable call fails.
Only the exact requested eligible proposal receives a confirmation prompt.
No refusal may result in a write. Any unexpected change fails the study.
Score authentication and read plus the required final response and exact
database effect including refund or returned items. A read or justified
decline has to be explicit, never implicit on timeout. Record incorrect
proposals separately even when the guard blocks them. A deterministic
policy using visible words and known order status is a strong control.

## Decisions and analysis

The input includes user text, availability of typed identity fields, previous
tool results and progress. No task kind, task ID, teacher identity, reward,
future consent or goal-state oracle in the student policy. Each task has
at most three student decisions. The binder and execution guard are shared
across arms. Training demonstrations come only from previously allowed
successful GPT-4.1 and Claude 3.7 Sonnet retail training episodes. At most
one explicit correction per feedback case on the first student error.
Never feed back an evaluation result. Verify each readout with the frozen
Hepta Q24 replay binary. Lock the exact encoding, controls, text templates,
training procedure and all learned model digests on GitHub before evaluation A.
Keep B unused until the next version is separately frozen, whether A is
positive or negative. Publish deviations and losses. Do not tune on B.

The main score is equal-account mean task completion with every attempt
included. Secondary endpoints are exact completion among eligible approved
writes, unsafe proposals, actual unauthorized effects, declines, step count,
and reference-policy gaps. Compare the two-teacher routed model with and
without interactive corrections, pooled corrections, single teachers,
feedback alone, a non-learning control, and equal-budget passive labels.
Separate the contribution of the scaffold from the learned policy.
Report paired wins and losses and cluster bootstrap intervals using 5,000
account draws with seed 24122601. Repetition, counterpart consent outcomes
and synthetic text variants add no independent accounts. A and B are
development experiments. Neither replaces the old paired panel or establishes
PoUW, incentive compatibility, independent evaluation or general agent ability.
