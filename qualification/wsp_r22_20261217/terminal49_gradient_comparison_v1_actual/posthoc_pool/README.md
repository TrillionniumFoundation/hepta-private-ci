# Existing354-word pool versus the later exact target interval

This is a posthoc read-only geometric audit of four previously sealed files, not a new candidate search or model evaluation. The complete original pool's354 F64 words have zero intersections with both the strict real target interval and its2^-20 margin interior. The closest words straddle the whole interval: threshold_plus:37 below at−0.3260435746546389 and threshold_minus:36 above at−0.2859510786626517. The159 grid and65 triples of threshold-quantile neighbors each miss it.

The old finite pool therefore had a coverage gap for this particular feasible interval. Its miss must not be attributed to words inside that interval hitting a sigmoid plateau, because there were no such words. The later nearest-boundary scalar candidate's observed STOP ties are a separate result. This audit does not evaluate physical GEMV/sigmoid or claim all scalar policies are covered.

INPUTS.json pins the original pool/COMPLETE/manifest/result, original source bias word, and exact previously derived L/U; audit_interval.py checks the full chain and uses Fraction throughout. The original public pool came from CI70cf9ca and the retained public ZIP SHA5c3c18cd0b6677ee3dbf203ddda2b968f7e31144c77fa02c2b697e8bb2fc7703. No full model weights or new holdout are read.
