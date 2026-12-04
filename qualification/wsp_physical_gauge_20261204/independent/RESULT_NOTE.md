# Observed independent result

The single sealed run completed successfully: 238/238 checks, 1.199933950 seconds
elapsed and 1.196098902 CPU seconds (supervised elapsed1.389427337). No optimizer,
neural/policy forward, scenario draw, checkpoint change or candidate-pool change
occurred. A syntax bracket found by the pre-seal AST check was corrected before
any scientific run; PREFLIGHT_NOTE.json records it. There was no scientific rerun.

The checker uses 80-digit mpmath erfc/exp/tanh and a separately implemented
32-term Taylor matrix exponential with scaling and squaring. It imports neither
the primary audit nor either original law, SciPy or Torch. It reproduced all
seven invariant discrepancies, six scale samples, and all48 hybrid cases and
three prior distributions. The maximum difference from the primary reported
intervention scalars was7.268062020282517e-13, below the fixed2e-11 comparison
threshold. This is a numerical independent diagnostic, not a full outward
floating-point error certificate.

| Active block / Reset block | Maximum normalized row TV vs reference |
|---|---:|
| Learned / learned | 0.09068483203123769 |
| Learned / reference | 0.010240556628535728 |
| Reference / learned | 0.09292387547587304 |
| Reference / reference | 5.888150210464627e-14 |

The final row is numerical cross-implementation residue; it is not a physical
mismatch. Identical active rows gave identical absorbing first-hit arrays, while
the endpoint and event-count diagnostics retained the Reset dependence.

Exact Fraction addition of the actual stored learned-generator F64 words gives
a nonzero maximum row residue
`18405050699638379787/664613997892457936451903530140172288`, approximately
2.7692842398749065e-17. The independently reconstructed reference matrices also
have a nonzero exact residue, approximately3.527791887363582e-18, even though
NumPy's rounded row sum reports zero for those arrays. This supports the review's
explicit distinction between an ideal conservative generator and literal
floating-point arrays. No generator diagonal or source artifact was modified.

Plan SHA256:96bfa743ade0e96ad4522136e09ea202db9fb7fa425ca9859b794481b906c769.
Result SHA256:0e7aa7a5c4253823a6f21a4d7d1b8c153cf39bc6aea2981dff3a4bc151a195c5.
Receipt SHA256:5db319a7a50525da3fea9ece3070b899a2ef522b929d8caa4e49640f8d5542f5.
The primary result remains unchanged at
6c935b5894f0a0cc405cd05796a247550210ee223972b0ae419bf2662cd27516.

These results support a mechanism diagnosis. They do not demonstrate that a
hybrid generator repairs a frozen neural policy, improves a new-schedule score,
or satisfies the production NDU objective.
