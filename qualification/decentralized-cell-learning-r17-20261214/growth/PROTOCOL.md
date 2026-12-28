# R17 growth conditions: algebra and scope protocol

Date: 2026-12-14. This independent package does not modify earlier frozen files
and performs no model training, task sampling, cloud experiment or publication.
The results are elementary linear algebra and telescoping consequences, not new
probability theorems or an assertion that an existing R17 certificate satisfies
all their assumptions.

Write exact derivations for: (1) union-only fixed-feature ridge statistics,
de-duplication, and Hessian-weighted shard combination; (2) known linear feature
transport and failure of old statistics for general re-encoding; (3) conditional
monotone adoption given a SINGLE simultaneous lower-bound event, current parent
identity at the atomic adoption point, fixed full-cost utility and all deployment
transitions accounted for; (4) drift penalties, including the limits of a finite-
adoption conclusion; (5) finite-observation parameter non-identifiability and a
hidden-context two-teacher Bayes error example.

Before any calculation, fix the following small exact checks, using only Python
Fraction arithmetic. They corroborate the written reasoning; they are not new
data or performance experiments.

- Two scalar ridge shards: lambda_1=lambda_2=1, observations (phi,y)=(1,1)
  and (2,0). Check pooled W=1/7, naive mean=1/4, correct Hessian-weighted mean.
  Replicated nodes with identical event IDs leave the de-duplicated union fixed.
- Linear feature rescaling A=2 with phi=y=lambda=lambda'=1: check the formula
  for G'/T', and distinguish isotropic new ridge from transported regularization.
- Lost old features: old phi=0 and data (x,y)=(1,1) versus (2,1). Check same old
  G/T, different new G'/T' for phi'=x. Also check a strict nonlinear feature map
  phi=x -> phi'=x^2 on [(1,0),(7,0),(2,1)] versus [(5,0),(5,0),(2,1)], with distinct
  event IDs even for repeated feature values and ridge 1.
- Stale parent: utility path 0 -> 2 -> 1, while both candidates cite parent 0.
  Check why positive old-parent bounds cannot be telescoped on the actual path.
- Two drift steps: improvements 1/4,1/2 and drift 1/10,1/5; check the exact
  telescoping value. Include one positive adoption followed by larger drift.
- Rank-deficient X=[1,0], W=[1,0]^T versus [1,1]^T: same observed output,
  different output on [0,1].
- Hidden equiprobable context: one observed input, desired labels 0 and 1.
  Verify accuracy 1/2 for deterministic and a few rational randomized rules,
  and accuracy 1 after revealing context. The argument for all rules is symbolic.

Do not count clones, repeated trajectory identifiers, selected historical panels
or a new filename as independent information. State separately which algebraic
conditions are proven, and which real sampling, ownership, currentness, feature
coadaptation and full lifecycle cost conditions remain implementation obligations.
