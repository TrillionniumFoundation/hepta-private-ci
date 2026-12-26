# Root-only conservative acceptance after line statistics

Revisit all 24 public training arms, eight owner rotations, and all five
[matched metrics](../direct_roots/PLAN.md) at the same C' caps. Keep
structural rho=1 as primary and rho=0 as its equal-cost diagonal control.
Bind source before training and state digests before scoring. Preserve
all earlier outcomes, packet counts and failed allocations.

## Claim to check

After the root receives every owner's directional derivative, curvature
and upper current loss, bound the actual change at the rounded candidate
without asking for a second remote loss computation. The first two
statistics were rounded to binary64. Enclose each by one ULP, allowing
an exact zero only when the dyadic lattice proves it. Use each owner's
already known count and the verified row bound squared norm <= 67.
For the transmitted step and direction compute the exact dyadic error
of the final binary32 candidate relative to the ideal line. Use a
Cauchy-Schwarz enclosure for the missing correction, sum in integers,
and add the exact ridge change. Accept only a strictly negative upper
endpoint. Keep the previous gradient and objective-gap certificates.
Independently recompute the true integer loss change on every owner,
checking each enclosure and every decision out of band. Time the shadow
auditor separately. Missing any required input statistic blocks a
proposal. An absent final receipt cannot certify consumption.

## Paid comparisons

Replace the scalar-step downlink, loss-change return and decision
downlink by one joint step-and-decision packet. Account for two separate
schedules. In the first, finish after sending the decision, with no
claim that any external consumer installed it. In the second, reserve
and send a one-byte state acknowledgement in its own frame from each
remote owner. Distinguish mathematical acceptance, observed local
state acknowledgement and outside application use. Enumerate all 128
terminal receipt masks. Mark any incomplete set unconfirmed and stop
further progress for that hypothetical branch, without reallocating
missing bytes. The actual replay uses the complete ordered links.
A state acknowledgement remains an assertion by an honest simulator.
It cannot show external consumption or authorize rewards.

For both schedules compare the same number of steps as before and the
maximum complete count under the original per-root C' limit. A single
run may share the identical arithmetic prefixes. Serialize and decode
the actual messages for each distinct schedule, check equal models
at equal prefixes, charge each hypothetical run its complete setup
and its own messages, and disclose computation sharing. Compare every
old prefix's candidate, decision and integer loss where identical, and
report any divergence, extra conservative rejection, bound width,
cost, timing and terminal state. Do not substitute extra rounds for
the matched-count controls.

## Outcomes

Test coverage of all exact losses, absence of false descent claims,
byte reductions, opportunity to add steps, and the effect on external
quality. Report per-arm and worst rotation metrics, task-weighted
Brier and hit, exact threshold changes, terminal certificate and
absolute drift from central Brier at most .001. Compare to the same
root and metric on the previous schedule. All comparisons are offline,
with no raw exports, external clients or token issuance.
