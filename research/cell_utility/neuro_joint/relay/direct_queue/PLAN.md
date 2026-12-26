# A chronological replay with only one teacher outcome per request

Reuse the predeclared τ² tasks and price conventions from the
[calendar audit](../direct_calendar_teacher/README.md). This is
a new replay of previously analyzed logs. Use no input from
unpublished runs or live services. No case is an exact substitute
for another user's prompt.

For each task and trial let release be the earliest logged start
among the three possible teachers. Sort releases per domain by
time, task digest and trial number. The dispatcher sees a release,
domain and optionally recurring task key, without individual
candidate times, identities of future requests, text, future
outcomes, test vocabularies or agent costs. Only the selected
teacher sends one completed reward report at the end of its logged
episode. A later recorded start implies a wait charged in the
elapsed time proxy. No reward can be read until the actual
completion clock and artificial extra delay have elapsed.
At a tie process already-issued reports ending at this same
time before new requests. Record tie handling and first-three versus fourth coverage.
Include a cold-start regime that processes all requests and
reports each held-out task after updating only from previous
completion messages, and a regime with explicit domain training
priors. Do not treat task order as an independent sample.

Compare fixed teachers, training leader, cumulative count-based
policy updates without keys, keyed updates and the corresponding greedy order with all reports suppressed.
Switching costs apply on changes within task, including the initial
call compared with the declared training leader, as in the prior
replay. The result of an earlier call in the same task is optional,
never required before placing another recorded request. Preserve a half squared loss scalar readout
with exact normalized gradient and full closed-form count updates,
checking the equivalence on every unmasked step. Report over all
training and held-out calls separately, with incoming messages,
pending state, per-task switching, late utility and token or price
availability. Model zero, 60-second, 600-second, 3600-second and
permanently missing feedback as distinct conditions. Distinguish
uncertainty due to recorded timestamps from actual request timing.

For the cold regime initialize one success and one failure at each
teacher. The no-key rate is (1+s)/(2+n), using only completed
selected calls. The keyed predictor adds the same task's completed
counts one extra time as a fixed doubling diagnostic, recording
both global and local contributions. Training-prior evaluation starts
at the previously computed domain rates with effective sample mass one
and updates only over held-out calls. This second regime can include
training records from later calendar times. Separate it from the cold
regime. Tie-break by GPT, Claude then o4. A useful improvement must
beat the best fixed teacher on held-out outcomes after all charges.
Use 20,000 paired task bootstrap resamples with seed 91307,
stratified for the union, and report them only descriptively since
the temporal policy couples different task records.

Freeze ordered actions and consumed reward digests before computing
outcome totals. Some fourth rewards legitimately arrive before a
later task in this replay. Do not describe them as globally sealed.
Use full archived agent and simulated user costs where present.
Report waiting to recorded start and time to recorded completion
separately from each feedback delay. No actual latency or additional
API purchase is implied. For update cost include
matched numeric replay of scalar updates on the frozen action stream.
Count feature preparation and timing independently, with exact
rational verification before any speed comparison. Clock results
are local implementation diagnostics only.

The sequential one-byte receipt from the earlier study is not
sufficient when several calls to the same teacher overlap. Use an
explicit request ordinal with teacher id and return the ordinal,
teacher and reward. Verify the width for the observed call counts
before assigning bytes. Report selection and confirmation fields
separately and disclose the cost of an additional task key.

All timestamps lack explicit timezones. In addition to the direct
as-recorded comparison, apply offsets of minus one hour, zero or
plus one hour independently to each of the three logs, regenerating
all releases, completions and decisions. Report the full 27-case
range on the zero artificial delay arms. Their overlaps do not
represent independent tests or measured synchronization. Also
count at each dispatch the already-completed chosen reports from
this replay stream, and new receipts in the interval since the
previous dispatch. Keep aggregate counts of late and pending reports.
