# Calendar-time sqrt-cusp correction

This isolated NumPy wrapper reuses the existing `renewal_transport` cohort laws.
It corrects the Volterra integral and final intensity integral for the leading
square-root time term at a deterministic drift jump. Existing transport and VJP
implementations are unchanged.

`cusp.py` exposes `renewal_cusp(...)` with the parent physical arguments. Its
outputs are corrected intensity/count, the dependent uncorrected comparison,
and weight diagnostics. Negative actual Volterra or count weights are rejected.
The sufficient condition `max(-beta,0)*sqrt(dt)<4` is reported without being
mistaken for a necessary condition. No clipping is performed.

See [THEORY_ZH.md](THEORY_ZH.md) for the coefficient, exact sqrt trapezoid error,
positive-weight bound, kernel start-time regularity assumptions and limitations.
The old VJP differentiates the old operator and is not a VJP for this wrapper.
Old mass identities are not reused as conservation certificates for corrected J.
An [independent review](../audit/renewal_cusp_review/REVIEW_ZH.md) supplies a
conditional BV/remainder and finite-delay stability result; its unproved uniform
regularity assumptions remain explicit.

## Retained negative development result

The original [development test receipt](unit_tests_dev_v1.json) is **6/7**.
`test_cusp.py` intentionally retains that original empirical hypothesis test:
at 64 time intervals, a no-reset hump correction did not halve the absolute
error. Running that unchanged development file therefore reproduces one failure.
The test and its tolerance were not changed to manufacture a green suite.

The [development refinement](development_refinement_v1/summary.json) separates
that coarse-grid result from finer behavior. Against a macro-grid CDF, the
signed corrected errors at 64/128/256 intervals were approximately
`-3.2971e-4`, `+8.0016e-6`, and `-7.5366e-7`; the corresponding baseline errors
were `+3.8230e-4`, `+2.6197e-4`, and `+8.9595e-5`. The 256-node/384-node spatial
change at 256 intervals was about `1.9e-12`. These are development observations,
not universal error reduction guarantees or formal qualification results.

After the environment interruption, [recovery_check.json](recovery_check.json)
verified the original three source hashes, retained failure and all four raw
grid records against their summary. No development calculation was replayed.

## Frozen formal panel

[protocol.json](protocol.json) separates validity checks from improvement
diagnostics. It fixes three macro paths, four time/space grids per path,
no-reset macro-CDF checks, a flat-path analytic renewal-count reference, an
independent local-asymptotic integral, the exact sqrt error and domain checks.
Baseline/corrected values and every rejected or failed case are retained.
Observed ratios are not universal acceptance requirements.

Publish source and protocol, then run once into a new directory:

```sh
python -B research/hcsn_moving_boundary_20261218/renewal_cusp/qualify.py \
  --source-commit PUBLISHED_FULL_COMMIT \
  --output research/hcsn_moving_boundary_20261218/renewal_cusp/results/run_v1
```

Time/space changes are error indicators, not rigorous enclosures. The protocol
does not establish a global second-order theorem, stochastic-feedback closure,
an independent probability-mass identity, a trainable wrapper, or a speed gain.
