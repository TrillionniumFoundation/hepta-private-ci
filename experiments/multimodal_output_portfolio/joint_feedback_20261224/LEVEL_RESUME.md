# Numerical restart

The first local master run in LEVEL_REFINE retained eight complete
iterations histories in level-partial.json, then a local solver failure
before recording the next case. Two of the eight reached the iteration
limit. Keep all eight outcomes verbatim as first-pass results. Restart
the failed and remaining 23 instances. Use an interior point fallback
and explicit solver diagnostics, retain additional cuts and evaluate
both restricted and global master solutions. If the radius becomes
smaller than typical lot steps, keep the global master moving. Preserve
the original global rule and at most 240 iterations on each restart.
The two stalled cases receive a separate numerical follow-up starting
from their previous fixed witness with the same limits. This changes no
selection or transfer. Check the original constraints by a fresh
reconstruction of each reported integer lower witness.
