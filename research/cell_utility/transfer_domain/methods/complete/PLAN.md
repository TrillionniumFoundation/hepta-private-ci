# Remove all three teacher hints at the current decision

The [value experiment](../arguments/README.md) gave the predictor the true
service, method and key set. Here the visible input is the prefix, including
previous teacher events, plus the full development catalogue. No current call
label, current service, parameter names selected for this turn, values, tool
result, response or future history is a predictor input. No execution. The
current utterance belongs to the user. Reuse the same 2,482 previously exposed
development dialogues. The test service catalogue is outside this run.

Retain the frozen interaction timer, transition cosine with unseen winners
preserved, and the independently trained 95 key readouts. Use a complete
prediction for every position, including positions that will be scored
against replies. Apply the provider preference only as a secondary policy.
Evaluate (a) required arguments only, (b) all required and optional names,
(c) required plus optional fields whose matching dictionary value occurs in
a user message since the most recent service invocation, and (d) required
plus an optional field when at least half of training calls with the same
method name contained this key. Treat absent training support as no evidence.
Do not remove a required argument because its value is unknown.
Use both the [five-stage comparison's](../arguments/READOUT_PLAN.md)
literal and primary value policies on every key set. In (c) use a literal
token match, no learned score or teacher key support from this evaluation.
All thresholds and fields are fixed here. Report any actual teacher
object outside the declared required/optional profile. Count value outcomes
separately for known key and frequent pair, known key but rare or absent
pair, and unknown key.

An exact normalized call requires an actual call, correct service and method,
the exact set of keys, and every normalized value correct. Wrong service or
method, key mismatch, missing value and wrong proposed value are disjoint
in that order for true calls proposed as calls. An incomplete proposal is
an abstention, never a correct reply. Count extra proposed calls on reply
positions even if filling abstains. Report exact steps, full dialogues with
no error under teacher forcing, empty and nonempty true calls, and exact
calls divided by all complete proposals. No inference about raw API validity.
Replicate the ancestor gate and service totals and report the ceiling from
the frozen map conditional on correct service and method. Verify the staged
oracle requirements directly on common rows, without multiplying rates.

Primary is the protected transition winner without the provider preference,
rule (c), and primary values. Compare with (a) and (b) under the same values,
and with (c) under literal selection. Require strictly positive paired
dialogue-macro exact decision improvements for all three contrasts
(10,000 paired resamples, seed 24122689, Bonferroni for 3). For a separate
quality diagnostic require correct normalized nonempty calls at least
10 percent of all actual nonempty calls and at least 80 percent precision
across all complete proposals including those made when no call was needed.
These are research diagnostics and cannot authorize tools or payments.
Only aggregate measurements, no actual content or selected actions.
