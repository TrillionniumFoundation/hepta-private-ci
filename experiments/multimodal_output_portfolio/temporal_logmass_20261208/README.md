# Temporal proper-kernel fitting with a log-complement numerical extension

This isolated study addresses a concrete numerical rejection in the previously
frozen temporal fitting experiment. It preserves the earlier experiment and all
its successes and failures; it does not import its 23 trained endpoints.

## Original failure and scope

The original source was published at commit
`7047a01fba128d9ce5b5b3002ea5a397629217e5`, with source manifest
`584493e73331fd028c8a2568abacf56116d66be0b7c68d02f372cb8aae3b6145`.
Readback of its complete 40 training archives found 39 successful chunks and one
failure: 936 of 960 updates and 23 of 24 final endpoints. The failed Hepta-17 H3
run stopped on its first update, source 3 and conditioning subset 9. A first-hit
probability near `1.4826076502506268e-17` made binary64 survival round to one.
The original strict-interior check rejected that value before an optimizer step.

The imported numerical kernel permits only `S_float == 1` with
`0 < F <= 2**-54` and retains a finite negative survivor log-mass. The stochastic
forward law, global hit score, conditional-survivor transport, and other rejection
guards remain. Its byte SHA-256 is
`2c66c672ca9713374d89b55c4035adb8fc5a465038c7ea14cc427a02be99fbc6`.
The independent mathematical review explains both the valid real-arithmetic
derivatives and the limits of the binary64 implementation.

## Reviewable publication stages

1. Copy the original sealed source mechanically into this separate directory and
   import the already qualified 283-line kernel with its independent review.
2. Add the explicitly reviewed integration, new source/protocol identities,
   four regression tests, and the captured whole-model failure diagnostic.

The second stage is 602 changed Python lines, excluding the separately imported
kernel. The original 52 component test files remain byte-exact. Generated
manifests, the full diff, and immutable input references expose the changes.

## Scientific execution requirements

The final `QUALIFICATION_COMMANDS.md` gives the complete frozen identities and
commands. All 56 component tests and all four ancestor cohorts must qualify on
the registered Kaggle environment before formal training. A complete new
24-run, 960-update population is required. Only after all 24 endpoints and the
four initial models pass registry admission may the fixed 224 TEST shards run.

The executed source and canonical protocol identities are distinct from Git
commit IDs. Candidate seals describe the pre-execution boundary; later execution
receipts report actual outcomes without rewriting those seals. No provider
success status alone is accepted as scientific success.

This is fixed-schedule distributional fitting of the actual small multimodal
generator. It does not implement a recursive NDU controller, establish a
continuous-time limit, or demonstrate foundation-model quality. Those are
separate scientific requirements.
