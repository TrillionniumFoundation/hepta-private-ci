# Prospective finite cost-state Bellman envelope

This is a new, zero-forward arithmetic analysis of all already exposed
TRAIN64 graphs. It optimizes a policy by dynamic programming; it is not
described as zero optimization. No new sample, model, gradient, LP, encoder
evaluation, terminal-label inference, or physical-law fit will be invoked.

## Immutable inputs

Copy the prior SCIENCE_PROTOCOL.json unchanged (SHA256
89b723cecf76720ae061482c9091f9d48aa43a7c5c8247f8c97ad461bb303162).
Its 32 `old_graph_calls` bind all request and response bytes and public
worlds. Its prior RESULT.json binds all 64 exact NDU root intervals, fixed
actions and graph/fee/score digests (SHA256
71fa3d4f2cf6638cdf159a0f0c9ade65f633e760d1ce024b593e9ea0d285f9c9).
Original trained checkpoint 608e, joint91 1baf, and fixed environment 776d
are identities only; none is loaded into a model runtime or modified.

The unchanged independent_all_cost.py parser (5179d11dc5341d3e1c0b23de41d3c3cd6d389facc73c624378bd683eb17592d4)
and exact primitives (19cc4348ec76466f1ceb364d64d3dcf4081f8b946357789671fb4b621fbde49c)
may be imported. Only `parse_graph` and exact arithmetic helpers are called;
neither existing `evaluate` function is invoked. Prior native and independent
law qualifications are inherited, not rerun or silently strengthened.

## Fixed computation and diagnostics

Process all 32 pairs in prior order and both members in recorded ordinal
order. Seed every native state at C=0, extend under every legal continuation
and exact Q32 fee, without merging costs. Reject a missing legal branch,
non-increasing tick, out-of-domain cost, impossible simplex, duplicate or
misbound world, or mismatch to the prior world's finite closure count.

Compute the lower/upper Bellman envelopes, fixed lower lookup policy and
original-policy interval exactly as THEOREM.md specifies. The exact original
root interval must equal the pinned prior in every world. Read joint91's
root interval from that prior; no selected policy forward is performed.
Record all root bands and sample means, both optimality-gap intervals and
the selected lower-policy untruncated guarantee relative to each fixed
policy. Record cost-dependent chosen-action counts and strict contradictory
action witnesses for every state, without selecting states from quality.

Full Fraction certificates are streamed to deterministic gzip, one file per
world, with compressed and uncompressed SHA256 and exact row counts. A
separate diagnostic gzip contains all native states. A future independently
sealed checker will use a different exact simplex algorithm. This producer
does not claim that independent check has already happened.

## Resource and execution contract

Use the new owned scope
`/home/qian-qi/.local/state/wsp-ndu-bellman-envelope-20261205-v1` on ROG.
Use /usr/bin/python3, one CPU / 100% quota, nice 19, 1 GiB memory limit, no
GPU, no extra dependency installation. Coordinate with the T compiler before
execution; it has priority. Require fresh available memory >=2 GiB and disk
free >=256 MiB. Admit no second science run under a different identity after
an unknown launch. Preserve an actual partial/failed result instead of
changing the mathematical menu or caps from observed outcomes.

Prospectively cap scientific CPU at 150 seconds, reserving 15 CPU seconds
for closing files, final identity reads and failure evidence. Scientific
wall deadline is 165 seconds, final cleanup 15 seconds, outer supervisor
210 seconds. Limits apply to this process; there are no child computations.
Cap all owned output plus frozen source files at 64 MiB, reserving 8 MiB for
the final report. Stream compressed evidence without retaining expanded
certificates. No individual output may exceed the aggregate remaining cap.
Each world has <=65536 augmented states and the cohort <=199931; successful
completion must equal 199931 augmented and 29215 native states exactly.

Read every source and input hash before processing and again in `finally`.
All identities must match before a completed-result flag may be true. A
late source/input/resource failure clears every completion/eligibility flag.
No online artifact, owner guard, model pointer, or pre-existing evidence is
written. Actual counters distinguish started/completed world policy DPs;
model_forwards, gradient_steps, LP_calls and new_draws must stay zero.

## Interpretation fixed in advance

All results concern the original finite legal-cost closure, unit discount,
endpoint-at-deadline6 realized utility and declared reference law. They do
not prove all continuous extra costs, external environment correctness,
population generalization, live NDU behavior, or market net returns. The
lookup policy has enriched world/state/cost observations; it is not asserted
to be representable by the current encoder/Q head. A negative untruncated
lower-policy guarantee is retained. No root-only bound will relax the
existing all-state or all-cost guard.
