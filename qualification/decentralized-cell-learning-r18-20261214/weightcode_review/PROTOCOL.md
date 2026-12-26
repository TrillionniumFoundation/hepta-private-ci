# Independent mathematical review of the R18 WeightCode mechanism

This package reviews fixed bytes identified in INPUTS.json: R18 theory, the
replay driver, released program, public forward/layout, and author metadata.
All source-specific assertions require matching the full pinned identities.
No existing source is modified.

It does not import the WeightCode project, run its update/forward, load a
checkpoint, score test data, or start a provider task. The public paper test
is previously published evidence. At assignment time the root reported the
first Kaggle execution in progress; this review assumes no successful replay
and incorporates no provider numerical output.

## Questions

1. Prove the first-index argmax rule after replacing one output row, assuming
   unchanged other logits, including old-winner J and exact ties.
2. Prove finite-set strict bias feasibility, its target/order assumptions,
   and conservative interval contraction for bounded numerical errors.
3. Check the two-position primitive-floor counterexample for excluded END.
4. Check the three-ReLU example and the conditional output-margin error bound.
5. Specify the domain of function conjugacy needed for coordinate equivariance
   of the real-arithmetic construction, distinct from floating-point behavior,
   arbitrary delta copying, or budget/admission preservation.
6. Derive grammar counts and logical probe costs from the fixed program.

## Declared small checks

Use standard-library integer/Fraction arithmetic only. For K=2,3,4,5, check
all original logit vectors over {-1,0,1}, all replaced classes J, and each new
J score in {-1,0,1}. This finite sanity check supplements the real-number
proof. Evaluate the rational counterexamples and an A=B tie-feasible endpoint.

Enumerate grammar strings using a local pure-string generator, whose normalized
AST and primitive vocabulary must match the pinned program's generator. Do
not execute any other upstream function. Check 34/102/20910, 27/81/13203, and
7706 -> 964 counts. These strings are combinatorial objects, not new samples.
Read the layout and author metadata as JSON, and calculate conditional
forward/chunk counts for the declared 64 experience rows. These counts are
not observed model execution or evidence of provider success.

Freeze protocol, input identities, and check source before execution. Save
results and final manifest create-only. Separate algebraic implications from
finite checks, model construction from discovery/pretraining, and original
author metadata from this task's still separately adjudicated reproduction.
No model speed, BP superiority, new empirical sample, or adoption claim is
an outcome of this review.
