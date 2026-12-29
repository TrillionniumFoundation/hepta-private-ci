# Exact encoder-transfer reference

This fixed finite reference accompanies
[RELATIVE_ENCODER_TRANSFER.md](../RELATIVE_ENCODER_TRANSFER.md).
It compares a four-state public process with a two-state encoded model.
It uses reduced BigInt fractions and known transition probabilities.

## Entry format

The .body.js file is a JavaScript Function body with a top-level return.
Read its exact UTF-8 text into sourceText, then call:

```javascript
const result = Function(sourceText)();
console.log(JSON.stringify(result, null, 2));
```

The recorded elapsed time identifies the original execution. It is not
a runtime, model-training or inference-performance measurement.

## Fixed comparisons

Four true transition profiles, four surrogate profiles, three true clock
profiles, three surrogate clock profiles and three terminal pairs give
432 models. The map H(s)=s%2 merges four public states into two encoded states.
True rows have four successors; their pushforward is explicitly checked.
Every model has two stages and two legal actions at each nonterminal state.

The reference solves the full-state optimum and the encoded optimum.
It also evaluates all 16 encoded deterministic Markov policies and their
actual lifts, for 6,912 policy comparisons. Transfer is checked at every
stage and full public state. Deployment regret is checked using both direct
endpoints and the B-squared-A multiplicative relation. Every encoded greedy
policy is checked against its solved encoded optimum.

A scalar grid covers 2,475 row/clock comparisons. Fourteen pairs with
incompatible supports return unavailable. Simultaneous positive probability
enclosures give 55 valid relative bounds; 20 zero-lower-bound cases are
unavailable. The source also checks the sharp row/clock example and eight
fixed-TV examples approaching the utility endpoint.

The original run completed all 1,184,144 checks and 176,256 dynamic-programming
rows, using 5,172,653 fraction operations. The largest reduced numerator or
denominator had 155 bits. Predeclared caps are 432 models, 6,912 policies,
200,000 rows, 2,500,000 checks, 15,000,000 fraction operations, 4,096 bits and
45 seconds. A failed assertion or cap returns complete=false with its prefix.

## Provenance and scope

Program: 8,442 bytes, SHA-256
`88f3a76c59d9b589409a04309e61068e5f388a439f47fa47bafd87f754e81889`.
Result: 2,877 bytes, SHA-256
`e77aced87fb2b61fbbc3428dbef5d203a75faeefd19578de5a4bd1e2851d73c8`.
Source envelope: Git blob
`9b688b8baeb82e3eac6d18456a5af42d9039542b`.
Original execution envelope: Git blob
`b47ea58c777245ac011af35310f13d0cf198d40c`.

Independent symbolic review: Git blob
`9cbfc225ec34c48ab075da4c5138d74d34564823`.

The exact source was sealed and fully read back before one V8 execution.
The peer reviewed the theorem and did not rerun the reference.
The recorded result is retained unchanged. No retry, H job, random transition
sampling, encoder training, neural model load or deployment is part of this
reference. The finite known-law grid does not estimate population support,
model accuracy, a learned representation's sufficiency or training benefit.
