# Visible-trajectory experiments V1–V4

Generated from the complete preserved records by `summarize_experiments.py`.

| Study | Future parent → candidate | Retention parent → candidate | Individual regressions | Decision | Actual next-use outcomes |
|---|---:|---:|---:|---|---:|
| V1 pooled ridge | 6 → 28 / 32 | 12 → 8 / 16 | 6 | NoUpdate | 2/16 |
| V2 pooled ridge | 8 → 47 / 64 | 21 → 16 / 32 | 8 | NoUpdate | 4/32 |
| V2 residual edit | 8 → 52 / 64 | 21 → 12 / 32 | 11 | NoUpdate | 4/32 |
| V2 constrained edit | 8 → 37 / 64 | 21 → 17 / 32 | 7 | NoUpdate | 4/32 |
| V3 feature extension | 10 → 64 / 64 | 20 → 20 / 32 | 0 | Selection | 19/32 |
| V4 direct patch | 10 → 64 / 64 | 17 → 17 / 32 | 0 | Selection | 32/32 |
| V4 ridge extension | 10 → 62 / 64 | 17 → 17 / 32 | 0 | Selection | 30/32 |

The lexical control is perfect on all V2/V3/V4 tasks. These are controlled task grammars;
new task IDs/templates do not create independent natural-user evidence. V1/V2/V3 failures are retained.
Each study's rule and models were frozen before its own scoring, but later methods were designed after earlier results.
Selection is a local research choice; network adoption, rewards, economic usefulness and foundation-model capacity are not established.
Teacher inference cost is unobserved, not zero. Solver/build and owned evaluation timings have different scopes.
