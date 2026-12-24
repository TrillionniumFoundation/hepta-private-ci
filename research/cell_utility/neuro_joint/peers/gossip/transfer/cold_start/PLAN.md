# Passive transfer to empty receivers

Re-use only the same three exposed public simulation archives, ownership,
minute cuts, one- and five-minute versions, four independently reset streams
and two paired assignments and layouts from [calendar](../calendar/PLAN.md).
No new split or new independent claim. Keep the trusted offline roster,
strict fit / validation end < boundary and previous observed action receipt
end < next start rules. Lock each decision for the whole task.

## What can be learned without validation?

Change only the empty state of calendar. Keep its causal decision and gate
credit unchanged wherever local data exist. Empty receivers have no fit or
validation evidence. They can still use their own already settled score
actions as a local online adaptation arm. Those data never enter peer
messages, base models or any other stream. Use only the single previous
visible role bit (user or tool) for **all new forecasts**, no domain,
teacher, task ID, wall clock, workflow length or routing by time.
Report separate controls that use this bit even at nonempty receivers,
to expose gains over an unnecessarily weak fallback.

* Each endpoint with fit data counts observations and actual calls by role,
  (n,k), over its completed **fit only** trials. Pool over all active
  endpoints and set p=(k+2)/(n+4) by role. Also compare the equal-end
  average of each active endpoint's smoothed p, and a role-blind pooled
  rate with both roles collapsed. No senders gives 1/2 for learned priors.
  Compare a fixed alternating-action heuristic (.75 after user, .25 after
  tool), plus calendar's original 1/2, and report actual tie mass.
* With settled score history h=(m,s) per role, predict
  (s+4p)/(m+4). Primary is this history plus the pooled role prior.
  Compare identical adaptation with p=1/2 (no exchange), equal-end,
  role-blind pooled prior and alternating heuristic, plus static
  forecasts without history. Use h from strictly earlier settlements only.
  Report the no-exchange history-only and alternating controls on **all**
  receivers including nonempty ones, independent of the Ward tree.
* Simulate serialized reduction on the active tree plus direct delivery
  to every non-fit endpoint, irrespective of validation. No one transmits
  validation eligibility. Use two uint16 (n,k) pairs up, or two uint32
  sums of fixed-point endpoint posteriors for equal-end. Broadcast two
  uint16 priors, scale 65534 for exact ties. Charge 19-byte headers and
  directory notification, distinguish incremental and standalone costs.
  Compare all reductions with a centralized arithmetic oracle and reject
  stale headers, invalid ranges and count overflow. These frames can leak
  partial group outcomes. No anonymity or production network claim.

## Evaluation

Separate (i) no training data anywhere, (ii) empty local and no shareable
fit data despite training elsewhere, (iii) empty local with active peers,
(iv) nonempty local. Split (iii) by whether any same-domain fit donor was
present, for audit only, and split empty cases by existence of settled
history. Report all and home receivers, overall and per-domain scores,
first eight starts in each domain per stream and paired harm proportions
on (iii). Count a strict worsening when the task-mean Brier delta exceeds
1e-12. Attribute the pooled-history minus history-only effect exactly via
2d(q-y)+d^2 where q is the local control and d the forecast change.
Count trial, receiver and assignment repetitions explicitly. Keep ties
within 1e-12 as misses and additionally show half credit for ties.

The primary test requires one-minute pooled-history to beat history-only
and calendar on overall Brier in each allocation, per-domain losses <=.001
and hit losses <=.005 both overall and per domain. On (iii) alone also
require lower overall Brier than history-only in each allocation. Report
all failures and stronger baselines regardless. Five-minute cadence is a
sensitivity arm. Use no score-driven tuning or independent trial claims.
