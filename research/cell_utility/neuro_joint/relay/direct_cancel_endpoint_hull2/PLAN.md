# Can one fixed mixture cover both directions and both update orders?

Reuse the four exact endpoint forecasts in direct_cancel_ring_guard.
Each endpoint has the same paid local observations. Its initial
counts are ring or dense and its subsequent updates are local
alone or local plus all external increments every eight rounds.
Keep the original clock, evidence and independent labels.
This follow-up uses an already scored archive. Its purpose is to
bound attainable performance after seeing the earlier failures.
No held outcomes will be used to claim an online deployment.

For every nonempty subset of the four endpoints, install only
the required priors and pay the ongoing exchange once whenever
any included endpoint needs it. The candidate may choose one
common simplex vector of forecast weights in that subset.
A subset pays for every included endpoint even if some weights
are zero. Enumerating every subset also covers dropping unused
endpoints. Candidate and comparator pay for one panel on full
and each individual unseen direction, two on combined unseen.
Test prices zero and 1/100000 per application byte.

First compare against the best separately priced pure endpoint
among all four in each panel and order. Also compare with the
best of the two purely local-update endpoints from the earlier
study. Use total net Brier gain. The primary demand is a strictly
positive minimum over full, combined unseen, direction 0 and
direction 1 in both orders. Separately measure the effect of
dropping the disaggregated constraints. Never select the mix
separately on each scenario as a deployable control.

Compute exact rational residual Gram matrices from forecasts
matching the previous commitment, cross-check earlier endpoint
and midpoint losses, and verify the fee ledger. Supply a feasible
mixture and an upper bound from a distribution on scenarios for
each subset. Verify bounds by rational arithmetic independently
of floating point search. Report unresolved intervals if a
certificate spans the strict threshold. Include a counterexample
for winner selection using only aggregate scores and tests for
degenerate or coincident controls. The result concerns these
four forecasts, a shared fixed mixing rule and a trusted clock.
It cannot rule out context-dependent or trained routes.