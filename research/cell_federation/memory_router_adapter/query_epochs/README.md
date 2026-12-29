# Query-context epochs for the fixed four-cell Memory router

[QUERY_EPOCHS_V2.md](QUERY_EPOCHS_V2.md) is the current conditional convergence proof and lifecycle specification. The original [V1](QUERY_EPOCHS_V1.md) and independent [V1](INDEPENDENT_REVIEW_V1.md) and [V2](INDEPENDENT_REVIEW_V2.md) reviews remain unchanged. [SOURCE_REVIEW.json](SOURCE_REVIEW.json) binds their exact bytes.

A new query may change Memory drive even when weights are unchanged. A small weight-edit budget cannot replace query admission. The proposed query epoch initializes its own state while preserving global ownership, grants, revocations, costs and statistical trial identity.

Under the stated fixed external-drive map, contraction is 27/32 and per-update arithmetic error is 5/(4Q), Q=2^24. Center initialization gives the envelope M_k = 8/Q + (1/2 - 8/Q)(27/32)^k. Context-local coverage H and age D give completion by kH+(k-1)D transitions; the looser k(H+D) budget also suffices. Thirteen blocks make the envelope smaller than 1/16; twelve do not. These are sufficient mathematical bounds, not measured convergence time or task-quality results.

The frozen serial H=4,D=2 conservative budget is 78 transitions, 78 Cell updates and 156 local scalar updates. Batched H=2,D=2 uses 52 transitions but 104 Cell updates and 208 scalar updates. Scheduling, source checks, initialization, Memory readout, evidence and failures add actual cost; fewer transitions alone establish no speed advantage.

The context clock embeds strictly increasingly into the continuing global event sequence. Other contexts cannot satisfy its coverage obligation. Worker reuse requires joined completion or confirmed termination with all governed use quiescent. A failed return alone is insufficient.

This documentation change runs no numerical, Memory, Cell, HIA or native experiment and changes no existing sixteen-case adapter protocol. A production query-epoch owner and its execution evidence remain to be implemented.
