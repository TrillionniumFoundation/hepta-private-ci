# Exact interval-cotangent parameter-direction reference

This fixed reference accompanies
[INTERVAL_COTANGENT_PARAMETER_DIRECTION.md](../INTERVAL_COTANGENT_PARAMETER_DIRECTION.md).
It uses reduced BigInt fractions and known two-dimensional Jacobians.

## Entry and fixed grid

The .body.js file is a JavaScript Function body with a top-level return.
Read its exact UTF-8 contents into sourceText and call Function(sourceText)().
RESULT.json preserves the original successful execution unchanged.

The 81 matrices with entries in {-2,0,2} are paired with 36 cotangent
boxes, giving 2,916 models. For each image parallelogram, the reference
computes a minimum-norm point and checks its variational inequality at
all four vertices. Rank-deficient and zero-containing cases are included.

Seven unit-ball directions give 20,412 directional comparisons.
Two fixed JVP enclosure radii give 40,824 rectangle support comparisons.
Five step sizes, rounded to the nearest sixteenth with ties to even,
give 14,580 actual-payload comparisons. Each objective in that comparison
is q dot Delta minus one half of its squared norm, so its gradient
has a globally valid Lipschitz constant L=1.

The original run completed 118,009 checks and 4,325,276 fraction operations.
The largest reduced numerator or denominator had ten bits.
It retained 1,604 zero projections, 9,332 zero payloads and
10,644 nonpositive finite-step bounds; only 3,936 step bounds were positive.
These are finite grid counts, not population success rates.

Predeclared limits are 2,916 models and projections, 20,412 directions,
40,824 enclosures, 14,580 steps, 2,000,000 checks, 15,000,000 fraction
operations, 4,096 bits and 45 seconds. Failure preserves a prefix with
complete=false. The original elapsed field is provenance, not a
training or inference performance measurement.

## Source, original result and independent review

Source: 6,866 bytes, SHA-256
`4e383fe7ff6820568138bd8f9622777f4e9109517548ae3ebb116d2c3463a83a`.
Result: 1,430 bytes, SHA-256
`0fd38fe34ac35514eb74ac12382f6c47ba1feeac571323e1dd0aa08e7894f28e`.
Source envelope: Git blob
`86d5654d3f978293173ee6fda61f2ad8d4767f40`.
Original actual envelope: Git blob
`f93fb7b80d2a07413e8a307eccf048e3f6280d4c`.
Independent theorem review and retained predecessor: Git blob
`eaec2795e865cb8b9401745cc123f4bdfac992ee`.

The source was sealed and fully read back before one V8 execution.
The peer subsequently found that the finite-step theorem must require L
on the actual represented segment, not just the planned segment. The note
now states that premise and retains the peer's exact hand counterexample.
The grid already uses globally L=1 objectives. Its original source/result
were neither rerun nor changed to conceal the missing theoretical premise.

This reference executes no body tape, autodiff library, H job, native
training, learned encoder or population evaluation. A practical body
adapter still needs the correct total objective cotangent, a common
forward state and justified numerical JVP enclosures.
