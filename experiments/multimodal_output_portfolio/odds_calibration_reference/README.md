# Exact odds-coordinate reference

This is one finite algebraic execution of the bounds in
[ODDS_COORDINATE_ENCLOSURES.md](../ODDS_COORDINATE_ENCLOSURES.md).
The source uses reduced BigInt fractions and has no model, network,
filesystem, external-library or random-sampling entry.

## Entry format

The .body.js file is a JavaScript Function body with a top-level return.
It is not a standalone importable module. Load the exact UTF-8 source and call:

```javascript
const result = Function(sourceText)();
console.log(JSON.stringify(result, null, 2));
```

The elapsed-time field is provenance and is not a performance benchmark.

## Fixed coverage

Six interior critics, three terminal profiles, three clock profiles, four
transition laws and three interval radii give 648 models. Every model has two
stages, two states, two actions and all 16 deterministic Markov policies.
The means are known; intervals are constructed around those means and
intersected with the complete frozen critic range. No transitions are sampled.

A separate closed-range grid checks 4,860 mixture/flow and 1,620 optimal
Bellman comparisons and rejects 972 incompatible endpoint vector pairs.
It also checks boundary relation composition and the explicit chain example
for horizons zero through eight. The main grid compares signed and odds
bounds, their same-event intersections, regret and post-table policy selection.

The original run completed 1,577,333 checks, 88,128 propagated rows and
5,887,562 fraction operations; the largest reduced numerator/denominator
bit length was 68. Fixed caps are 100,000 rows, 15,000,000 fraction operations,
3,000,000 checks, 4,096 bits per reduced numerator/denominator,
25,000 mixture rows and 45 seconds. A cap or failed assertion returns
complete=false with the original prefix. No retry is included here.

## Immutable provenance

Source: 9,110 bytes; SHA-256
`e5c1d730652cd39901eda8b25106d755cc74e4a6d56b519b727f0919d22e9e78`.
Result: 1,012 bytes; SHA-256
`7def2cff1505451bf64ab9c524962a2d019c7c22bbe879633b32ffc92d336680`.
Source envelope: Git blob
`1602f80cea4976fbaa824f90d8cc6b5111fc68cc`.
Original execution envelope: Git blob
`85eee3f88b6ccf69a29689b66addc629ff855cdd`.
Independent symbolic review: Git blob
`1457ce0346d1a76056614e4363f97db9e811acb1`.

The source was fully read back before its one V8 execution. The peer review
did not rerun the reference. The final note adds numerical-domain guidance
and reports the recorded result; the executable source is unchanged.
No H job, CLIP call, head/body update, physical-clock identification,
population experiment or production qualification is part of this reference.
