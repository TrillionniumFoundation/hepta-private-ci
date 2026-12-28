# Width and refusal derivations, full-update v1

These derivations precede any full-update model or native measurement.

## Canonical mask and widths

Input weights contribute 2,048; the two layers contribute `2*4*4096=32,768`; seven heads contribute `7*4*64=1,792`: total 36,608. Six drive/time/gate bias blocks contribute `6*64=384` writable coordinates. Frozen biases are `64+2*64+7*4=220`. Writable total = 36,992; ambient total = 37,212; active blocks = 22; frozen blocks = 10. The design generator verifies their disjoint partition of the exact canonical layout.

Admitted old words satisfy `|theta_i|<=8Q`. The unchanged accumulated-gradient guard and final positive division by T imply `|G_i|<=65536Q`. For `0<=r<=Q`,

\[
|\operatorname{qmul}(r,G_i)|\le65536Q,\qquad
|\theta'_i|\le65544Q<2^{57}<2^{63}.
\]

No operand of absolute value is INT64_MIN. Frozen qmul splits magnitudes into whole-Q parts and two 20-bit fractional limbs. Each limb product is below 2^40; the two cross products sum below 2^41; the low carry numerator is below 2^41. Here `whole(r)` is zero or one, `whole(|G|)<=65536`, `whole(r)*|G|<=2^56`, and `remainder(r)*whole(|G|)<2^56`. Even the loose sum plus fractional terms is below 2^58; the exact final magnitude is at most 2^56. No floating-point multiplication or wider-format gradient substitution is used.

A hypothetical 64-term sum before candidate admission is bounded by `64*65544Q=4,194,816Q<2^63`. In the actual frozen admission, the complete scalar parameter check branches to refusal before any matrix absolute-value sum when it fails. Actual matrix row sums are therefore at most `64*8Q=512Q=2^49`. Original cap constants and their exact source quantization remain unchanged.

Head error is guarded by 64Q. A half-square is at most 2048Q; 28 heads times at most 16 events total at most `917504Q<2^60`. The mean objective is at most 57344Q. Loss subtraction is safe, and the changed count is at most 36,992. The three owned buffers and both foreign extents are the exact sizes recorded in the protocol; no individual range exceeds 1 MiB.

## Derivative meaning versus endpoint proof

The restricted continuous objective has gradient `M grad L`. If g is its true ambient gradient, G/Q the existing numerical approximation and eta=r/Q, each actual writable displacement differs from eta*g_i by at most `eta*|G_i/Q-g_i|+1/Q`. This identifies the gradient rule; it does not promote a local finite-precision comparison into a finite-step global theorem.

For a concrete endpoint pair, directed intervals `L(theta) in [a,b]` and `L(theta') in [c,d]` with `a-d>0` prove strict continuous decrease. The unchanged precision-80 outward objective, eight binary64 constants and 64-term remainder method must certify every native-accepted positive proposal and follow-up. Native decrease of 32 Q40 units alone is insufficient.

## Refusal witnesses

Every unspecified parameter is zero. Each witness has one event, reset zero, half initial state, and exactly frozen sparse assignments. They use the original update entry, not a test-only scoring entry.

### Before reverse: status 3

Input weight (0,0)=6; every head row's column-zero weight=7; feature zero=1; targets=-1; rate=0. Zero output projections leave hidden coordinate zero at 6, each error is 43 and hidden adjoint is `28*7*43=8428>4096`. The original full-credit guard rejects before the update even at zero rate.

### Candidate admission: status 4

Input weight (0,0)=1; every head row's column-zero weight=1; feature zero=1; targets=0; rate=1. Hidden coordinate zero is exactly 1. Zero output matrices make the input-weight gradient exactly 28. The proposal is `1-28=-27`, outside scalar and input-row admission. The before reverse is guarded and valid; candidate admission refuses before post evaluation.

### No change: status 5

All parameters, features and targets are zero; rate=1. All head errors and full gradients are exactly zero. The proposal changes no coordinate and retains zero objective. The positive-rate rule declines it.

### Post reverse: status 6

Input weight (0,0)=Q40(7/50). In both layers, each gate row has column-zero weight `-Q40(1.1)` and bias `-Q40(2.501)`, using exactly the existing binary64 cap quantization. Every head row's column-zero weight=5; feature zero=1; targets=0; rate=1/16. Output matrices, drive/time matrices and their biases remain zero.

Before updating, hidden value is 0.14 up to declared Q40 rounding, head error is 0.7 and hidden adjoint is 98. Output matrices are zero, so normalized-input, drive/time/gate pullbacks are exactly zero. Input-weight gradient is 98 and each head-weight gradient is 0.098 up to the bounded Q40 truncations. Proposed input weight is near -5.985 and head weight near 4.993875, inside their original caps. Large ambient input/output/head bias gradients cannot be written because those coordinates are frozen.

The before normalized coordinate exceeds 7.98, so gate preactivation is below `-1.1*7.98-2.501=-11.279`. Frozen forward scalar bounds put the gate below 1.3e-5 including Q40 error. At drive/time zero and half initial state, dt is near 0.525, db is between 0.674 and 0.675, steady state is at most 5/6, and the coupling correction is below 0.013. Channel state is below 0.623 and nonnegative by native clipping; absolute boundary is at most 2.25. Before mixed-feature magnitude is therefore below 2.925e-5.

The changed output row has L1 at most

\[
64(1/16)(0.708)(98)(2.925\cdot10^{-5})<0.0082<0.009.
\]

All candidate matrices remain admitted. After the sign change, normalized coordinates still have magnitude at most eight; gate preactivations remain primal-valid; drive/time are unchanged and hence the same channel-state bound applies. The total of the two residual output perturbations is below `2*0.708*0.0082*2.25<0.0262`, so final hidden magnitude exceeds 5.9588. Every head weight exceeds 4.9938. Therefore hidden-adjoint magnitude exceeds

\[
28(4.9938)^2(5.9588)>4096.
\]

The inequality margins dominate frozen one-event Q40 scalar/RMS errors. The complete integer oracle must still independently check this witness when measurement is authorized. The post full pipeline must refuse its hidden adjoint; the update maps that refusal to status 6 and publishes nothing. Any disagreement is retained for derivation/implementation review, never resolved by relaxing the guard or rewriting a measured witness.
