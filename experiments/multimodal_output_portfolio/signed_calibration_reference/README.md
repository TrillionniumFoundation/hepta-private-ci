# Exact signed-calibration reference

This directory preserves the source and result of one finite algebraic run.
It checks the recursion in [SIGNED_CALIBRATION_ENCLOSURES.md](../SIGNED_CALIBRATION_ENCLOSURES.md).

## Execution format

The source is deliberately a JavaScript **Function body**, with a top-level
return statement. It is not an importable module. With a runtime that provides
BigInt, load its exact UTF-8 contents and call:

```javascript
const result = Function(sourceText)();
console.log(JSON.stringify(result, null, 2));
```

The source requires no model, network, filesystem, external library or random
number generator. It uses reduced BigInt fractions. Its wall-time field is
execution metadata and will differ on a later run.

## Fixed grid and limits

The grid contains six frozen critics, three terminal profiles, three clock
profiles, four transition laws and three interval radii: 648 models.
Each model has two stages, two states, two actions and all 16 deterministic
Markov policies. The finite conditional means are known; the interval inputs
were constructed to contain those exact means. This is not transition sampling
and does not estimate coverage on an unknown population.

Limits are 648 models, 10,368 policies, 100,000 propagated rows,
10,000,000 fraction operations, 2,000,000 checks and 45 seconds.
An exceeded limit throws; a partially executed grid is not a successful run.

The recorded run completed 88,128 propagated rows, 3,661,693 fraction
operations and 944,257 checks. It verified all value and regret enclosures,
the note's explicit rational example, and selection from the simultaneous
action table. Of 22,032 root-state intervals, 5,698 are strictly narrower
than the clipped symmetric construction. All 106 separated comparisons with
policy zero have a positive exact difference. These counts describe this
predeclared grid, not empirical model-quality improvement.

## Original identities

Source UTF-8: 5,661 bytes, SHA-256
`7ff106ca1ff37f1b51985bf8cc7020a6eb08b78934d6a2677addb961c27e674d`.
Original result UTF-8: 789 bytes, SHA-256
`dc5b3e0e19b41d266ca1050fa4564e18bdf1057adddc9687346742de204e9d15`.

The source was sealed and read back before its one V8 execution.
Source envelope: Git blob
`8962fc7bb2be49a2c3dbb5d7d0622d7b4d5b77aa`.
Original execution envelope: Git blob
`b48f5aabcf877898be6048bfbb4aac48f2fb661a`.

This reference uses known terminal values. It does not execute the note's
external unknown-terminal branch, invoke CLIP, update a head or encoder,
launch an H job, establish an end-to-end portfolio advantage, or qualify a
production implementation.
