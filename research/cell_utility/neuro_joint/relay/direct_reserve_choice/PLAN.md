# A training-only fallback and a pathwise loss budget

Use the same six simulated archives and task roles as the
[queue replay](../direct_queue/PLAN.md). Its scores are already visible.
The following is an exploratory audit after inspecting the archive,
even though each selector uses training information only. No new
independent deployment or additional label collection is claimed.

Fix a fallback teacher by maximizing the worse of the two domain
training success rates. Also compare per-domain training leaders,
the complete fixed-teacher table, pooled and domain-balanced mean
training rates, and minimization of worst domain regret relative
to each domain leader. Break ties by GPT, Claude, o4. Check how
often the worst-domain choice survives leaving out any one complete
training task and a domain-stratified task bootstrap (20,000 draws,
seed 91307). Include disjoint splits of the existing training tasks
by even versus odd sorted positions, estimating a single fallback
on one half and scoring it on the other. Compare the fallback
under all mixtures of the two domain rates. Retain all held-out
outcomes, switches, and archive cost fields. Report paired held
task resampling descriptively, never as independent evidence.

Use the prior queue releases and the same global or keyed warm
proposals with lag 0, 60, 600, 3600 seconds or every response missing.
Observe only the chosen response as it arrives. At a different
proposal, reserve 1+2c units before allowing the override, where c=0.1
per switch. Otherwise use the fallback. Recover one unit after a
selected override reports success. Never reuse a missing or late
success, double-credit a report or spend a future reimbursement.
Test initial reserves 0, 1.2, 2.4, 6 and uncapped, separately in
each domain. Compare an equal-reserve nonrefunding control. Prove
the finite-horizon loss limit against the same fallback including
entry and return switches. Include a zero-reserve counterexample
against universal strict improvement and bounds for transport and
other separately priced resources. Retain logged prices, request
and receipt bytes, outstanding calls, risk spent and approval
counts. Static fallback without an update service is an explicit
control.

Freeze actions and consumed receipts before scoring. Contrast the
best fixed teacher after the same switch fee on the held tasks.
Used training priors can contain records from a later archive time.
Publish a separate local timing replay of the sequence containing
actual updates for both unrestricted warm arms with no artificial
lag. Compare scalar closed and normalized gradient readouts on
the same forced actions and check the original exact rational
decision sequence. Count preparations separately. No neural speed
advantage follows from an empty update stream.
