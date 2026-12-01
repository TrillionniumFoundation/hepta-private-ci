# Native exact fixed-endpoint reserve primitive

This standalone Rust research crate evaluates the new sufficient certificate in
hepta-private-ci@39d46f4e2d95e74d8f26cdc04819df682c89dea8 without a forward,
gradient, matrix-vector multiplication, policy DP or general rational division.

It is a proposed companion to HeptaRuntime's fixed-B source compiler at
72782bc224f14bf827adf6d6b06ae28bfe91282b. It does not alter the registered compiler,
its original acceptance flags, transaction state or model parameters. The Runtime
integration location is qualification/renewal_dyadic_endpoint_reserve_20261201.
The implementation is kept as a separately reviewable research patch: Runtime's
AGENTS.md reserves local git add/commit and the production gates to its maintainer
workflow. No Runtime release/all-feature/1.95 qualification is claimed.

## Exact proof implemented

Let K=2^53-98>0, B0=||parent_Q147||1/2, D=max|endpoint_Q147-parent_Q147|,
s=min(original657 exact inner slacks), gamma98=98/K.

With 0<=D<=B0, the original new certificate R=s+gamma98(B0-D)>0 is equivalent to

    N = K*s + 98*(B0-D) > 0.

All three input scalars and N are dyadic, so sign comparison needs only signed
integer addition, multiplication, scaling and comparison. The denominator never
needs to be represented as a floating value or divided out.

For T=51B0 and the same gradual-underflow constant, the sufficient finite-range
test is equivalently

    G = K*MAX_F64 - 2^53*(T+98*2^-1074) > 0.

Both inequalities are strict. R=0 fails. N>0 with G<=0 also fails. D>B0 is a
distinct out-of-domain result, not a negative-policy-value statement.

The complete policy/known-law theorem and its external premises remain in the
previous source. Arithmetic positivity is not authentication of H, legal masks,
terminal words, the complete657 row audit, source RN49 dispatch, graph law, or
whole evaluator acceptance. An opaque ArithmeticCertificate therefore always
reports external_premises_authenticated=false and original_acceptance_modified=false.

## API

- derive_endpoint_bounds reads exactly147 parent and147 final finite F64 words
  as exact real constants. It derives B0 and D without applying parameters.
- EndpointBounds::inspect_saved_minimum accepts a separately retained minimum
  slack and returns the exact arithmetic result. It does not read the rows.
- inspect_saved_scalars performs the cheaper aggregate-only check. The scope tag
  distinguishes it from endpoint-word derivation.
- Work belongs to the caller and retains attempted/completed arithmetic and limb
  counters after a refusal. Resource refusal gives no feasibility certificate.

A production owner must bind the whole original checkpoint, endpoint, complete
row audit and semantic premises before using this arithmetic evidence in a new
proof attempt. It must preserve the original failed inner/R0 attempts. This crate
alone cannot authorize a parameter write, rollout, deployment or success label.

## Independent public checks authored before qualification

1. Strict zero and +/-one minimum-subnormal slack at a large cancellation point;
   outside-coordinate and negative scalar refusals; positive gap with failed
   finite bound; complete manufactured294-word derivation, signed zeros;
   a nonfinite last parent word and a zero-operation-budget failure prefix.
2. The already public B0/D/s aggregates from the original COMPLETE Python
   certificate, interpreted exactly. This is a cross-implementation arithmetic
   check using three public scalars, not a private-model replay.

No old controls or private neural computations are planned. At this authoring
stage the new Rust code has not been compiled or run.

## Reuse and qualification boundary

wide_dyadic.rs reuses the bounded signed integer algorithm from the independently
qualified Hepta33 public core (original source 5b84f3e460e8deb3810e4d2e6a9668fcc90cfe55,
original file13026 B/19d87f70a9148b5b0fb0ed01cd8a5348758aa622fd480c612a325118d7b23aaa).
Only an Apache header and its historical source-only module comment are adjusted;
the algorithm body is unchanged. The new crate and composition still require their
own source admission and public execution. No dependency is added; the Runtime
already has num-bigint available, but this small reference composition reuses the
previously reviewed bounded implementation to make the qualification closure
independent of Cargo downloads.

The eventual Runtime 1.95 formatting, locked checks, clippy, both feature sets,
tests and shipped-binary gates remain separate. The public reference qualification
may use an explicitly pinned installed Rust compiler; its version must be reported.

## Preserved first compile failure

The first public qualification at execution886f33e / run46695284025 returned compiler exit1 and ran no controls. Its original4195-byte ENVELOPE_FAILURE and official artifact are retained. A subsequently identified unescaped closing brace in the test-only scalar log format is corrected in this source revision. The absent original compiler stderr prevents naming it as the sole observed exit cause. Core arithmetic, fixtures and all operations are unchanged. This revision has not yet been compiled or executed; the first failure is not relabelled or replayed.
