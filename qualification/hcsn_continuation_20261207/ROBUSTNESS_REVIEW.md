# Completed frozen robustness follow-up

Base: 594175c2801328694e706738ce84b86462d2a581. All 54 candidates were already
committed before this execution; no refitting or selection occurred. The original
Python 3.12.16 / NumPy 2.3.5 / SciPy 1.17.0 and four single-thread settings matched.
All source, candidate, training/validation archive and geometry hashes matched.

The complete 756-row evaluation finished in 290.630391 seconds after imports on
the primary CPU. The supplied verifier independently replayed all 432 validation
heads, checked selection, and recomputed every evaluation row. The separately
written dense audit rechecked labels and used independent rate arithmetic,
matrix solves and full reset/feedback trajectories for selected examples.

| Condition | HCSN MSE | Generic force / polynomial map MSE | HCSN NMSE |
|---|---:|---:|---:|
| ID | .02213135 | .00204943 | .0665833 |
| Amplitude | .05516622 | .00536511 | .0737649 |
| Timing | .05952493 | .01905529 | .1790845 |
| Value noise | .04385028 | .00605488 | .1319266 |
| Half step | .02458991 | .00285056 | .0739793 |
| Quarter step | .03015726 | .00289606 | .0907289 |
| Eighth step | .04167655 | .01441794 | .1253875 |

These are means across six shared initializations and two shared populations.
The six nuisance classes used in fitting are seen-condition generalization;
eighth-step internal integration is new. Compared with the prior narrow fit,
catastrophic timing/noise/mesh failures are repaired on this declared workload,
at a substantial ID-accuracy cost. The generic polynomial control outperforms
the financial HCSN in all seven aggregate conditions. These results therefore
do not establish a performance advantage of the financial force or reward map.

The dense replay is also informative about numerical sensitivity: on the three
inspected eighth-step episodes, HCSN output differs by at most .0128174 and the
generic polynomial control by .148926 from the FP32 Thomas output, despite tiny
state/moment discrepancies. This is an arithmetic-sensitivity observation, not
an error in archived target labels or a proof that either solver is the exact
continuous model. It motivates the separately sealed raw-feature norm budget.

All old negative results remain in their original artifacts. The new candidate
set uses only the already archived training and validation features, constrains
the actual raw coefficient norm, and is evaluated on fresh population seeds.
