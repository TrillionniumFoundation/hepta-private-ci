# R397 sequential joint-moment qualification

Status: source definition. No candidate execution is asserted here.

## Scope and fixed calls

One bounded local run qualifies exact arithmetic and declared finite laws. It makes
154 candidate entries: 142 returned calls and 12 expected `ValueError` refusals.
Every actual return is retained before its assertions, including a failing assertion.

1. Six outward-radius edge settings check the exact probability allocation,
   minimal integer exponent, minimal outward integer square root and support clamp.
2. A fixed iid Bernoulli(1/2) law uses 128 successive radius calls. Exact integer
   dynamic programming counts all binary paths through horizon 128, including
   first and prior boundary crossings. It checks the probability of ever crossing
   against this version's finite allocated failure budget. This is a finite-law
   qualification; the unbounded-time theorem is in the mathematical proof.
3. Four joint calibrations cover an 8192-submission prefix with 4096 unresolved
   results, resolution of those same results without adding submissions, zero
   support, and a legal partial anchor with known state/discount and unknown fee.
   Completion depends on the hidden outcome in the delayed example. The
   completion-only mean differs from the submitted-law mean.
4. Two NDU error bridges use the pending and resolved prefix. Six continuation
   vectors compare direct joint atoms with mean, variance and outward risk
   bounds. The risk square root is enclosed independently at 24 fractional bits.
5. Two exact Beta(a,a) information-value calls use a=1 and a=100, observation fee
   1/24, safe mean 1/2, risk-neutral finite horizon. Identical one-step predictive
   laws require different exploration choices.
6. Twelve refusals cover alpha, zero count, boolean epoch, precision, coordinate
   count, fraction bits, empty groups, zero group count, support, a falsely
   settled interval and each of the two negative systematic bias inputs.

## Algebraic dependency and implementation bounds

The original `joint_moment_state.py` supplies its already defined `Work`, support
checks and legal finite-atom reducer. The new module is a new consumer. The old
eight-law qualifier is not loaded or replayed. All source bytes are pinned before,
at use and after this run.

Dimensions are 1..8, groups 1..64, total count/epoch/key count at most 1,000,000,
support endpoints in [0,4], precision 0..32, fraction size at most 256 bits,
integer exponent at most 256. Integer cross-products need at most 512 bits;
the temporary sum/difference of two such products can need 513 bits before the
unchanged 256-bit reduced-fraction output check refuses it.
Each `Work` instance allows at most 8192 checked fraction operations. A legal
shape can still be refused when arithmetic growth or operation budget exceeds
these limits; shape limits are not a promise that all combinations finish.

Grouped counts and interval validity are external claims. This arithmetic module
does not verify physical attempt identities, receipt provenance, the enlarged
filtration assumption, encoder fibre bias or actual fee bounds. A numerical
anchor never settles a pending fee. Zero-support coordinates use no statistical
allocation; the shared configuration validation still runs and is marked unused
for statistical coordinates.

Sampling bias around a reference law and deployment-history bias from that
reference are separate input vectors; both are added. The partial-anchor case
uses 1/64 and 1/32 and checks their sum explicitly. A single encoder-fibre bound
is not silently reused for both comparisons.

## Owner and execution

The parent launcher remains byte-identical to R395's reviewed `RUN_ONCE.py`.
The child owner changes only the operation/schema/scope, module list, qualifier
entry and fixed accounting for this new task. It loads three source modules in
order: the original algebra, the new sequential module, and the new qualifier.
It creates fresh `actual_v1` and `transport_v1` directories; an existing directory
prevents a replay. A failed or unknown run is retained with its original identity.

Limits remain CPU 10/15 seconds, address space 256 MiB, file size 64 MiB,
64 descriptors, one CPU, nice 15, child alarm 30 seconds, parent wall 45 seconds
and cleanup wait 5 seconds. The full scientific result has a 2 MiB cap. Standard
library closure is not individually pinned; the interpreter binary is pinned.

The run performs zero H, provider, cloud resubmission, model generation, training,
HIA execution, policy activation and real budget mutations. It establishes no
real multimodal encoder calibration or production Rust gate result.
