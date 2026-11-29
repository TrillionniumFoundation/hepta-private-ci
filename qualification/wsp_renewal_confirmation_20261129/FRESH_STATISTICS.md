# Fixed paired confirmation statistics

This stage implements the inference already specified in `PROTOCOL_DESIGN.json`. It does not draw entropy, build a world, read a private checkpoint or choose a candidate.

The input must contain all five fixed checkpoints, both fixed domains and all sixteen scheduled worlds per checkpoint and domain. Missing or duplicate identities stop aggregation. The reported per-checkpoint quality gate remains mean improvement greater than 1e-8 and worst-world change at least -0.05; KEEP has no improvement gate.

For each domain, the two primary contrasts are routed strict V2 versus routed BP and routed active-set versus routed BP. Bootstrap sampling stays within each checkpoint and uses paired world indices for both arms. The same 10,000 resampling arrays serve the two contrasts in a domain. The seed depends only on the preregistered namespace and the completed cohort digest. A linear percentile at 0.0125 supplies each one-sided 98.75% lower bound, with the four-contrast Bonferroni family target of 0.05. These are approximate sampling intervals, conditional on the five fixed checkpoints and the declared own-law domains.

Failed raw candidates are descriptive diagnostics. They cannot replace the routed arm or change a primary comparison. A zero-spanning lower bound is unresolved; it is not an equivalence or noninferiority result. R2 Belief is secondary. No sample-size increase or new candidate is chosen by this module.

The bounded CI controls use public synthetic paired outcomes: common shocks cancel, an unsafe raw baseline cannot replace routed KEEP, a zero lower bound remains unresolved, and missing or duplicated worlds are rejected. They test inference mechanics rather than actual model quality.

Actual generation and complete graph evaluation are a separate source-frozen stage. No real confirmation observation exists at this commit.
