# V3 review obligations and evidence boundary

The following separates structural checks from sampled arithmetic evidence and scientific assumptions. It is not a full compiler or full-filter proof.

## A. Numeric representation and rounding

For a finite binary64 word, let `e=max(raw_exponent,1)` and `m=fraction+2^52*(raw_exponent!=0)`. Its exact magnitude is `m*2^(e-1075)`. Zero is handled separately when normalizing multiplication inputs.

The exact product of two normalized significands is below `2^106`, within `u128`. Addition sorts the magnitudes, aligns using a right-shift with a sticky bit, and retains three low rounding bits. The common pack operation normalizes, shifts into the subnormal range when necessary, and rounds nearest with ties to an even retained significand. Overflow is rejected rather than converted to an accepted infinity. Cancellation gives positive zero, except addition of two negative zeros; multiplication uses the XOR zero sign.

These are the intended invariants of the implementation. Their finite sampled checks are the 480 independently generated Fraction expectations, including midpoint, cancellation, gradual-underflow, extreme exponent, nonfinite, overflow and first-error priority cases. No assertion here upgrades those tests into exhaustive verification.

The five-parameter consumer pads both inputs to 53 terms and uses the same ordered, separately rounded product then sum. It must not replace this with `mul_add`, an unordered SIMD reduction, or a host floating-point loop. All 64 actual native drift cases and six native refusal cases are included in the 70-case fixture; 16 actual Fisher candidates also traverse the full artifact publication/cold-consumer route.

## B. Adaptive completion semantics

The current method has a known accepted-update protocol: Fisher evaluation, one or more objective trials, and the next Fisher evaluation. An outcome that stops at stationarity after `U` accepted updates therefore requires at least `2U+1` filter attempts. The typed handoff accepts only its explicitly encoded method and stop code. It rejects attempts beyond the admitted limit and updates beyond the admitted limit.

This check does not parse JSON traces into a proof of execution. It binds the actual retained solver/evaluation/cost bytes and expects a separately admitted request. A valid hash over false evidence would remain false evidence; the owner and source workflow are still responsible for establishing provenance.

The stop-at-iterate claim concerns the iterate evaluated by the source solver's stop condition. Candidate bytes are the source solver's separately selected best feasible point. Their recorded projected gradients must not be substituted for each other. Nine of the sixteen saved points exceed the `1e-7` stopping threshold; this negative distinction is retained, not repaired by relabeling the stored result.

## C. Source and authority preservation

The fixed schema binds feature order, dynamics and normalization. Source/runtime/data/objective/base/clock hashes bind the concrete request, and four separate evidence identities bind solver trace, selected-point evaluation, actual cost and native parity.

The existing owner remains the sole publication implementation. The consumer uses existing signed CURRENT, registry, withdrawal and file pin machinery. It takes its cache before each use and restores it only after complete success, so failure cannot leave a reusable stale cache. Source withdrawal and failed current/frontier/clock checks therefore terminate that consumer instance.

No new signing authority, activation rule, Memory Replay grant or production admission is introduced. Test identities and signing material are deliberately synthetic fixtures. Feature values alone do not authenticate their origin.

## D. Preserved evidence and remaining work

The original persistent source and results, original Fisher source panel, native qualification capsule, all V1/V2 Rust files/fixtures and prior 202-test validation remain unchanged. The new validation records the one compilation failure, the successful 217-test run, and fix/fmt hashes in order.

Complete persistent-filter native execution still requires the supported transition operations and propagation machinery. Fisher construction and bounded QP need their own source, numerical domain, error accounting and actual execution evidence. Full-network or multimodal learning claims require new tasks and controlled evidence beyond these fixed five-parameter synthetic candidates.
