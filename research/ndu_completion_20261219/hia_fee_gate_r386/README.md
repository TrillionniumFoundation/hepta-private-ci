# HIA NDU fee-aware switch gate

## Exact operation

The single total function accepts three unsigned 64-bit integers and returns whether the candidate's lower value bound exceeds the baseline's upper value bound plus an upper bound on incremental execution fees. Equality keeps the baseline.

The HIA program uses four pure instructions and no allocation, foreign call, loop or mutable state. It deliberately avoids an overflowing unsigned addition. The subtraction wraps, but its result is used only together with `candidate_lower > baseline_upper`.

## Integer correctness

Let L, U and C be in [0, 2^64-1]. If L <= U, the function returns false and L > U + C is false because C >= 0. If L > U, unsigned L-U is an exact positive integer without underflow. The returned second comparison is then L-U > C, equivalent to L > U+C over mathematical integers. Hence the function implements the strict net-margin predicate for every input, including sums U+C beyond the machine word range. This mathematical argument is distinct from the HIA checker receipt for exact native bytes.

## Connection to NDU bounds

For common scale S>0 and shift M, supply L=floor(S*lower_candidate+M), U=ceil(S*upper_baseline+M), C=ceil(S*extra_cost_upper). When all conversions fit u64 and C bounds nonnegative incremental cost, a true result implies lower_candidate > upper_baseline + extra_cost_upper. The common shift cancels. Conversion must use outward rounding; the caller must reject overflow, inconsistent scales, negative fees and unsupported identities. This function does not perform these conversions or prove that the caller's statistical/value bounds and cost model are valid.

The existing finite-history theorem additionally requires the same frozen model, information, history and continuation semantics. This native primitive can enforce its final strict-margin decision; it does not establish those hypotheses, train an encoder, execute an output generator or optimize an unbounded portfolio.

## Frozen qualification workload

Exactly 512 ordered triples form the Cartesian product of 0, 1, 2, 2^40-1, 2^40, 2^40+1, 2^63 and 2^64-1. The independent expected predicate uses unbounded integer addition/comparison, not wrapping subtraction. Workload JSON preserves large integer literals exactly. Each case has one repetition and no warmup. No adaptive retry or extra training run is specified.

## HIA contract and pending actual status

The retained tool catalog is e2f7a2377812edd8fe500e27da70aa702ca5be16fe9510f7feb405b6e5ec84a9. Exact program-v8 catalog SHA256 is 1919cdb0d4d55dc392ab3c97baa446260e140eedb1f41988740c068a1de11c81. The selected target is x86-64 Linux; its selected compiler service is hosted, with direct native emission and a separately identified linker. This is not a claim of whole-runtime self-hosting.

Before native execution, require Core admission, exact emitted encoding checking and independent supplied-ELF lowering refinement within the selected unsigned scalar acyclic validation profile. Any unsupported or rejected receipt remains open. The baseline and candidate evaluation will use the same emitted artifact to qualify behavior, without a performance-improvement claim. Unknown external optimization costs remain null and incomplete; no net-benefit or slot-adoption claim is requested.

Status at source freeze: native emission, machine validation and execution UNRUN. Subsequent actual receipts must be retained separately without rewriting this source-time status.
