# Whole-curve native QVI bounds and retained-policy update rule

SOURCE_ONLY_NOT_EXECUTED. This is a complete proof and independent bound candidate,
not results. No bound propagation, model, jet, scalar update routine, training,
sampling, or provider was executed for this package.

Read [WHOLE_CURVE_QVI_ZH.md](../../../docs/research/ndu_closure_r360/WHOLE_CURVE_QVI_ZH.md)
and [POLICY_RETENTION_S23_ZH.md](../../../docs/research/ndu_closure_r360/POLICY_RETENTION_S23_ZH.md) first. The latter's original
blob is 3be1a5bfbecdf85657e08dd7c3ea4ec31fd1b559. Original native forward and fixed
qualification menu are unchanged; point jets are never inputs to this program.

## Fixed independent candidate

BOUND_FIXED_NATIVE_MENU.py reads exactly six existing bases and 196 quadratic
curves, radius 1/16. It forms exact rational bounds over the entire interval and
propagates all first/second products through initialization, old-boundary
observations/messages, new-boundary reset, FIFO, all states and the head.
The planned 15040 bound ticks are not native forward/JVP calls.
The first eight updates have a provably zero FIFO release term.

Each curve retains seven aggregate bounds: final 426-vector L1 value/first/second,
full 448*T+26 trace L1 value/first/second, and optional fixed-label cross-entropy
second derivative. Internal envelope nodes are not saved. Their complete
propagation is explicit in the source; this does not claim per-node saved-data
reverification or that cross-entropy equals the intended global NDU objective.

After Root review and normal authorization, an intended real-spec invocation is:

    python BOUND_FIXED_NATIVE_MENU.py \
      --execute-reviewed-bound-menu \
      --source-root /path/to/adopted/native/source \
      --source-manifest-bytes 8642 \
      --source-manifest-sha256 31fbfd0edc0b14462ea7d91a2e46b254ea3b0b1f3b6ed6120d2fe775e0bb31bc \
      --intended-real-spec \
      --output /work/qvi_whole_curve_intended_real_v1

The shown manifest pin is v1.2.1, not a prediction of later reviewed build-entry
changes. Supply the actually adopted pin. Portable and exact ordinary repository
layouts are both supported by the pinned upstream map.

The other explicit mode uses --frozen-fields FILE plus required
--frozen-fields-sha256 SHA --frozen-fields-bytes BYTES instead of the real-spec
flag. FILE must be an actual externally pinned native field snapshot from Root's
normal collection. FROZEN_FIELD_INPUT_CONTRACT.json describes the missing
interface; it is not a snapshot and must be rejected as one. None was obtained
here. Missing data does not trigger an automatic mode fallback.

Intended rational constants and frozen binary-field real lift are distinct
targets. Floating/libm error remains open in both. No guessed constant, self-pin,
or point jet supplies that missing certificate.

## Update rule and finite artifacts

retained_step_rule.py implements the policy paper's exact scalar rule. Inputs
are already certified a, curvature, epsilon_eff and radius. It finds the
truncated maximum without square roots, rejects nonpositive margins, and can
check an actual represented scalar step. It does not verify upstream provenance,
evaluate a policy, or modify parameters.

Direction-curve bounds are distinct from operator/bilinear bounds, even though
the propagation inequalities share algebra. A general encoder and anchored
p(theta) require their own true full-region first/second input bounds.

The inspected rational numerator/denominator cap is 16384 bits. Exceeding it
produces an unqualified row, never a fake zero or finite result. This is not a
measurement of all transient operands. Each full row is at most 64 KiB and each
physical file at most 2 MiB. The 196 success rows are at most 12845056 bytes:
at most seven row parts plus summary. Each completed row is flushed to disk.
All failures, actual counters and pins are produced only by a future authorized
run; no earlier output or original data is overwritten.

These byte bounds do not assert that all provider/profile gates have accepted
the new task. No profile is raised or bypassed.

## Open contracts

Native states specify eight marginal laws, not joint output covariance. A true
controlled joint law, full neural encoder/anchor map, actual outer NDU/driver,
calibrated credit, old gap or the independent direct-deployment comparison,
feasibility and deployment/numerical errors remain necessary.
Policy retention removes external optimal-policy sup smoothness, not internal
STOP/first-passage conditions. No native PASS or all-blockers-closed claim follows.
