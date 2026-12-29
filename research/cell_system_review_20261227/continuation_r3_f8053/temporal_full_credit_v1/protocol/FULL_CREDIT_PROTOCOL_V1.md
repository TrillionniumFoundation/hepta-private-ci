# FULL_CREDIT_PROTOCOL_V1 — frozen before any full-credit or head-slice measurement

## Scope and model identity

Profile: hcsn-all-parameters-continuous-bptt-q40-v1. This is reverse-adjoint/BPTT over one finite window of 1–16 events in the complete two-layer, D=64, input=32, 28-output HCSN smoke model. All 37,212 parameter coordinates receive an ambient continuous derivative. It is not online RTRL, unbounded-history learning, a parameter update, or RSI.

The model source and compiler remain a09f6a410113eea200c5d4651d1c61d8dc7e0fea and e8e4620c38ddad64a57a8fc54aed027fb85b82b7. The original F32 parameter identity is retained separately. The continuous reference here evaluates the exact Q40 parameter integers divided by 2^40, original binary64 source constants interpreted as real constants, and epsilon=the exact binary64 value of 1e-6. Native Q40 derivatives approximate that continuous model; integer truncation is not differentiated.

All existing forward, eligibility and update sources/protocols/results are preserved. New work is isolated in full_credit_v1.

## Gradient and byte layout

Canonical parameter order is exactly profile.layout(): input affine; for layer 0 then 1, drive/time/gate/out affine; PERC/MEM/PRED/CTRL/VERIFY/ACT/LEARN affine. Each affine contributes a row-major weight block then its bias block. There are 16 affine modules, 32 blocks and 37,212 coordinates. No compressed parameter subset substitutes for these blocks.

All wire words are little-endian signed i64. Header is [5,T,64,2,32,28,37212,40]. Input contains parameters at [8,37220), initial b/ready state at [37220,37476), T event rows (reset then 32 features) at 37476, followed by T×28 targets. Input extent is 37476+61T words: 307,616 bytes at T=16.

Output begins with the complete frozen forward trace and final state, 42,696 words. Full canonical gradient is [42696,79908), initial-state adjoint [79908,80164), event-major feature adjoints [80164,80676), and mean loss at 80676. Output extent is 80,677 words = 645,416 bytes, below the unchanged 1 MiB per foreign range limit. Unused feature slots and unused forward event slots are zero.

The gradient, initial-state and feature adjoints all refer to the same scalar loss L=sum_{t,h}(y-th)^2/(2T). There is no terminal state loss. Parameters remain fixed throughout this window. Initial state is an independent argument, not a function of parameters. Reset replaces both states of both layers by 1/2 independently of parameters and pre-reset state; its pre-reset cotangent is exactly zero.

Original admission requires input/out/head biases to be zero. Their ambient continuous derivatives remain meaningful, and finite differences may perturb them in the continuous reference. Such a perturbation is not claimed to be an admissible native parameter update. Broadening the update domain requires a separate future profile.

## Native arithmetic and reverse numerical domain

The exact wide Q80 RMS/root, Q40 scalar forward and matrix operations are reused unchanged. Local drive/time partials use the verified continuous partial formulas, evaluated natively at the native primal trace. RMS pullback is (u - n*mean(n*u))/r, n=x/r, with r recomputed by the same exact wide square/root path. No host numeric tape, adjoint, gradient or matrix product enters the native entrypoint.

All error, derivative and gradient arithmetic uses signed Q40, products truncate toward zero, division truncates toward zero, and source constants are nearest-even quantized. Contributions are accumulated for the unnormalized sum loss, then gradients and feature/initial-state adjoints are divided by T once. Loss uses the same native per-head half-square and final division by T as preceding stages.

Forward admission is unchanged. Targets must be in [-1,1]. Additional reverse guards are fixed before measurement: head error at most 64; every affine primal vector at most 16; stored reverse adjoints at most 4096; accumulated parameter gradients at most 65536; local state partials at most 32. Before any RMS divide, require |numerator| <= trunc(4096*r), so its quotient cannot overflow before the output guard. Each accumulation and state pullback is checked before storing. These guards define a conditional reverse numerical domain; not every forward-admitted input is promised to pass them.

Status 0 publishes all output; status 1 rejects malformed/header/admission input, 2 reports forward numerical refusal, 3 reports reverse numerical refusal. Every refusal preserves caller output, and all calls preserve input. No guard is relaxed after observing a failure.

## Independent references and acceptance

1. Arbitrary-precision integer reference reproduces the declared Q40 operation order. Every returned active trace word, final state, all 37,212 gradient words, all 256 initial-state adjoints, all 32T feature adjoints and loss must agree exactly.
2. Independent continuous F64 reverse calculus uses real full-model primal values. Coordinate-wise native/F64 adjoint and gradient error must be <= 2e-6 + 2e-4*abs(reference).
3. For each of the 32 parameter blocks in each ordinary 16-event episode with reference L2 norm >1e-10, native L2 must be nonzero and relative L2 error <=1e-3. Below that norm, retain all measured norms and errors, apply the coordinate-wise gate, and do not invent nontriviality.
4. Central finite differences use the actual complete continuous objective and independent perturbations. Ordinary steps are 1e-3,3e-4,1e-4; finest-step error for both analytic and native directional derivatives must be <=2e-9 + 2e-4*abs(FD). Zero-RMS steps are 1e-5,3e-6,1e-6 with finest absolute floor 2e-8 and the same relative coefficient. All steps and their errors are retained. These are preregistered empirical qualification gates, not a uniform gradient error theorem.
5. The continuous last-layer drive/time subset must agree with the preceding forward-eligibility calculus to 1e-12 + 1e-10*abs(reference). This does not repeat its old native/480-FD qualification.
6. Exact reset consequences are checked: initial cotangent zero after event-0 reset; a four-event all-reset gradient/loss equals the correctly T-weighted composition of its four single-event integer results. No addition of unweighted segment means is allowed.

## Frozen data and finite-difference selection

Source parameters are the unchanged direct smoke parameter set. Ordinary features are nearest-even Q40 of .7*sin((t+1)*(j+3)*.37)+.15*sin((j+1)*.91). Targets are nearest-even Q40 of .6*sin(.31*(h+1)+.19*(t+1)). All ordinary initial states are 1/2.

Primary cases are mixed_1, mixed_4, mixed_16_reset (reset at t=8), mixed_16_no_reset, zero_4 (all features zero, no reset), low_energy_16 (features alternating +/-2^-24, no reset), first_reset_4 (mixed features, reset only at t=0), and every_reset_4 (mixed features, all reset). Time and feature indices are zero based. All initial states are 1/2; first_reset_4 is also replayed from alternating 1/4 and 3/4 initial states to verify identical primal/gradient and zero initial cotangent.

Ordinary finite differences run on the two 16-event mixed episodes:
- For each weight block of length m, coordinates 0, floor(m/2), m-1; for each bias block, coordinates 0,m-1: 80 distinct coordinates total.
- One dense direction in each of the 32 blocks. At local index j in canonical block number b, its sign is +1 when (17*j+13*b+5)%19 <9, otherwise -1, normalized by sqrt(block length).
- Eight dense directions across all 37,212 parameters. Direction k uses sign +1 when (j*(2*k+3)+11*k+7)%101 <50, otherwise -1, normalized by sqrt(37212).
- Eight initial-state coordinates: 0,17,63,64,127,128,191,255.
- Eight feature coordinates (t,j): (0,0),(0,31),(3,7),(7,19),(8,0),(8,31),(15,11),(15,31).
This is 136 directions ×3 steps ×2 episodes =816 central-difference comparisons, each using two full objective evaluations. Zero_4 adds the 32 block directions ×3 low-RMS steps =96 comparisons. All 912 rows are retained.

The first implementation slice has a distinct export event_head_credit and profile hcsn-heads-native-gradient-slice-q40-v1. It publishes only the 1,820 head-parameter gradients in the canonical full-size layout; other parameter, initial-state and feature adjoint words are exactly zero. Its qualification uses the seven head modules' 14 blocks: 35 coordinates,14 block directions,8 dense directions restricted to the 1,820 head coordinates, on both ordinary episodes and the 14 low-RMS block directions. This yields 342+42=384 comparisons. It never counts as full-credit success. The full export event_full_credit is qualified separately against all blocks after its implementation exists.

## Guard cases, costs and retained attempts

Malformed checks cover version, T=0, T=17, targets outside [-1,1], state outside [0,1], short input, long input and short output. Each must refuse with unchanged output.

A priori reverse-guard witness: one event, all parameters zero except input.weight[0,0]=6 and every head row's column 0=7; first feature=1, others=0; targets=-1. All original matrix row caps hold. Hidden coordinate 0 is 6, every head is 42 and error is 43, so the head-to-hidden cotangent is 28*7*43=8428>4096. The reverse entry must reject with status 3 before publishing; this is expected qualification success, not a discarded failed sample.

Report source/ELF/protocol/data hashes, each actual dispatch's wall and CPU time, reference and FD time, full primal tape, gradient and scratch bytes, caller input/output bytes, native code bytes and allocation count. Every build/execution attempt uses a new directory and retains errors and all raw requests/outputs. No test thresholds, selected directions or data are adjusted after results. Official HeptaRuntime Colab/Kaggle is preferred; runtime readiness failures and any operator fallback are recorded accurately, never relabeled.
