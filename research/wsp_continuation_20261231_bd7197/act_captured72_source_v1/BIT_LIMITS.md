# Arithmetic limits

All bounds concern the pinned finite F32 words and pinned binary64 parameters; malformed or nonfinite values reject. No input limit is widened dynamically.

For an F32 value I*2^-149, |I|<2^277. A pooled dot contains768 products, hence its signed numerator has fewer than565bits. Including the binary bias and summary endpoints 1/7 and7/255 yields a denominator dividing 2^298*1785. The preactivation magnitude is below2^267; its reduced numerator is below2^577. The ACT difference coefficient has denominator dividing2^298 and magnitude below2^258. The final256-term interval has denominator dividing2^596*1785 and magnitude below2^534. Conservative unreduced products and fraction-addition cross-products stay below2048bits.

The64 positive atanh terms have denominators dividing 3^129 times the product of odd integers at most129; using129^129 is already a conservative bound. The tail introduces only factors129 and5. Multiplication by the pinned temperature and combining with the dyadic diameter/captured difference stays below4096bits, including conservative cross-products. The exact public profile values are normal and lie in the explicitly stored ranges; their Brier range fractions are much smaller. Output and per-neuron endpoints also enforce4096bits.

These are bit-length and operation-count limits, not a wall-time proof. The fixed CPU/wall/memory gates may still stop the run. A timed-out run retains its completed prefix and is not promoted to a mathematical exclusion.
