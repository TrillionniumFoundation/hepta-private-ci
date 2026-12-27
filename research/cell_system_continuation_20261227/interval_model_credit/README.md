# Outward interval NDU credit for observed models

Source was frozen before qualification in `8074d0fc9b659b0a64096e5bc29493cde674f388`. The exact qualification passed: 23,409 small-scale multiplication intervals, 1,125 complementary mixture intervals, 306 model/path cases and 918 exact dual-number value/gradient points. The fixed finite-prefix configuration was checked with rational arithmetic. No training or native calls occurred in qualification.

Read [THEORY.zh-CN.md](THEORY.zh-CN.md) for the induction and path-integral lower bound, [interval_credit.py](interval_credit.py) for outward integer arithmetic, and [RESULT.json](RESULT.json) for exact counts and identities.

A retained negative control uses a misleading point model to approve a step whose true gain is -1/1280. The uncertainty-aware model box rejects that step. This demonstrates why observed-model uncertainty belongs in the step decision; it is not a statistical coverage experiment.

The data contract is finite: 24 worlds, 11 Bernoulli sequences per world, at most 327680 visits per sequence, delta 1/20 and log bound 22. Changing those counts requires checking the bound again. The module computes intervals only; production authority, data provenance and actual statistical calibration are separate.

The existing native delta kernel rounds toward zero. It is not reused as an outward interval multiplication kernel. This implementation runs on the host using exact integers; native interval exports would require separate implementation and verification.
