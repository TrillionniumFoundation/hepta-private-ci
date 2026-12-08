# Frozen structural audit plan v1

1. Pin the recovered training-final JSON (608e4f54...b937), the fixed independent
   environment packet (776d8403...cb6b7), both original kernel/law source files,
   the theorem and this audit source before executing numerical comparisons.
2. Reconstruct physical values and generator matrices from the eight stored raw
   coordinates using an independent NumPy/SciPy translation of the stable
   truncated-Gaussian kernel. Compare with the stored physical/generator words.
   Also reconstruct the original independent reference law and compare all 12
   reference tables. No parameter fitting or candidate selection is permitted.
3. Report all seven invariant coordinates and relative/absolute learned versus
   reference differences. Report the admissible gauge interval. For the fixed
   scales 0.90, 1.05 and 1.10 in each law, check raw-lift reconstruction,
   invariant coordinates, all three generators, and all 12 transitions.
4. Fixed gauge/reconstruction diagnostic thresholds: physical/invariant absolute
   5e-14, generator max absolute 1e-10, transition max absolute 1e-11. These are
   F64 diagnostic thresholds, not outward proof bounds or quality margins.
   Any failure remains in the result; no tolerance tuning or second fitting.
5. For the four fixed active/refractory block combinations and every saved
   (drive,dt), report matrix max-entry/max-row-L1 discrepancy, normalized T row
   TV discrepancy, normalized endpoint-sign error, and three prior outcomes.
   First-hit laws must be identical for identical active rows. Expected counts
   must be no smaller than first-hit probabilities up to 1e-11 diagnostic
   roundoff. Preserve every row; no choosing favorable drives/horizons.
6. Only exact predefined structural equivalences are pass/fail assertions.
   Physical mismatch and hybrid effects are measurements, not quality gates.
   No policy forwards, no optimization, no training, no new random draws.
7. Execute once, one CPU, 1 GiB target memory, 60-second wall limit. Use installed
   NumPy/SciPy CPU on the existing executor; this tiny diagnostic needs no new
   GPU allocation. Colab/Kaggle requests are being reconciled separately without
   duplicate submissions. Record wall/CPU time and package versions.
8. Preserve all files and failures. Independent review will reconstruct the
   invariant algebra and inspect all reported interventions without altering
   the frozen model pool or the new-scenario evaluation protocol.
