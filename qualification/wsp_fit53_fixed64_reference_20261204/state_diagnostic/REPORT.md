# Read-only action, depth and schedule-style diagnostic

This post-hoc diagnostic reads the existing 256 native responses and 64 independent detail records. It makes no new model/native calls, fits or entropy requests. Its plan and code were sealed before this diagnostic, after the evaluation had already completed. It is not a new preregistered efficacy test. The full retained result is `DIAGNOSTIC.json.gz`; decompression reproduces the original 1,444,311 bytes with SHA-256 `e4dfb91faa77fd43bb0c03f8820c13090dbfed196f5a5533961e2fd072235624`.

The actual job `1a2432dc71b-e37d-bb3f` passed in 11.326485799 seconds, checking all 234,136 model/State rows and 512 model/world roots. It produced 1,772 State groups and 317 root groups. State means give every enumerated State equal weight, including states unreachable under a given policy. They are **not** visitation-weighted losses; the separate occupancy diagnostic supplies the latter.

## Root-action patterns

Compared with the original trained model, combined LP Q/B on IID has 25 strictly negative roots out of 32. Among its 13 `WAIT -> READ` changes, 12 are negative and the group mean is −0.322434892. Its 14 `WAIT -> WAIT` roots include 9 negative cases, mean −0.091766278. Thus matching the original root action does not preserve the continuation policy. Four `WAIT -> CALL` cases have mean −0.117717194, with three negative cases.

On OOD, four `CALL -> WAIT` roots are all negative, mean −0.15; three `PUT -> READ` roots are all negative, mean −0.183583437; and seven `PUT -> WAIT` roots include six negative cases, mean −0.151955530. The eight `WAIT -> WAIT` roots include five negatives. The existing coupled delta resolves every root sign here; the frozen primary direct-subtraction statistics are not rewritten.

Q-only closely follows the combined result: IID `WAIT -> READ` occurs 14 times, with 13 negatives and mean −0.329966293. Its overall means are −0.187997672 IID and −0.103087764 OOD. B-only means are +0.002141763 and +0.026794126, while retaining 10 and 4 negative roots. These are descriptive observations of the fixed pool, not a new model-selection rule.

The fixed Q-FISTA alternative changes more IID root actions to terminal submissions: seven `WAIT -> CALL`, three `WAIT -> PUT`, twelve `WAIT -> READ`, and nine `WAIT -> WAIT` (plus one unchanged PUT). It remains negative versus trained on 22 IID and 14 OOD roots. Its improvement over LP is not a global or universal preservation result.

## State depth

| Tick | IID negative / total | IID equal-State mean gain | OOD negative / total | OOD equal-State mean gain |
|---|---:|---:|---:|---:|
| 0 | 25 / 32 | −0.190416281 | 19 / 32 | −0.101013305 |
| 1 | 63 / 90 | −0.134241122 | 45 / 92 | −0.061078772 |
| 2 | 142 / 245 | −0.091348690 | 129 / 265 | −0.052640917 |
| 3 | 340 / 680 | −0.069547722 | 307 / 688 | −0.043669182 |
| 4 | 656 / 1,798 | −0.033965815 | 735 / 1,766 | −0.021744253 |
| 5 | 972 / 4,171 | −0.010609947 | 1,263 / 4,126 | +0.018612163 |
| 6 | 333 / 7,870 | −0.004526286 | 189 / 7,412 | +0.005780540 |

IID also retains 1, 6 and 8 unresolved states at ticks 2, 3 and 4 in the independent 100-digit arithmetic. OOD has none. Positive OOD late-tick means do not erase the counterexamples at those ticks or the negative early decision values.

## Fixed descriptive styles

The plan groups each six-tick public schedule by at least three versus fewer than three appearances of the domain's maximum duration, read price, reliability or delay; by total drive sign; and by prior distance. All of these combined-LP subgroup means are negative in both domains. For example, OOD schedules with fewer than three maximum-reliability ticks have mean −0.223552577 (9 negative roots out of 10); the complementary 22 have mean −0.045313635 (10 negative). IID means remain negative for each of the three prior distances and each drive-sign category.

These overlapping groups are descriptive, were not separately powered or assigned confidence claims, and do not justify choosing a repair based on this exposed evaluation set. Future fitting must use the recovered TRAIN domain under a new frozen plan.

## Scope

The action READ is also named REQUEST in the occupancy code; both denote native action index 2. CALL/PUT commit to a sign payoff at the fixed deadline. An earlier CALL/PUT submission is not the STOP action. The reference law is the fixed normalized historical physics plus TRAIN-fitted decoder reference, not population decoder truth, live market performance, first-passage semantics, clipped NDU or production acceptance.
