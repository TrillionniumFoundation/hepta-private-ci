# Marginal cost of a frozen decision

This follow-up uses the already scored UCI 501 panel. No held-out predictive result is created. Freeze the timing comparison before running it. The claim under test concerns the price of the second read, not access to a GPU. Use the same CPU core for all legs of a sweep where affinity is available.

Represent each parent by four bits giving the high-side decisions of its children for the **fixed** equal-price lookup. Pack two parents into a byte. Derive the masks using only the training counts and the original Q20 decision rule. For a constant mask, skip acquiring the previous value and computing the direction. Preserve the action, not the full probability. Compare six paths.

1. The current 28-bin parent alone.
2. Resolution in the current bin, with constant-mask skipping.
3. Direction via the existing HIA lag_code call at every query.
4. The exact same action with constant-mask skipping and HIA only for nonconstant masks.
5. The same skipping plan with the direction calculation in plain native C for a host comparison.
6. An uncompressed lookup evaluating the original HIA parent probability, HIA direction and HIA child shrinkage on each query.

Every path consumes the same current series and locates its own bin in the same host code. Use a previous reading from the contiguous input array. No precomputed bin, action or label enters the timed routing path. The C timer is research instrumentation. Compare binary action vectors for all starts and validate hits, misses and absent answers against the frozen results. Use two contiguous 16-byte-record files with the key, side, presence and value. Perform one pread for the first choice and a second only for an explicit empty result. Read errors and key mismatches abort. Count attempted record reads exactly. Use cached files on a private host, a single process and no artificial delays. No external effects and no scheduling.

For route-only measurements, use 16 full passes per observation. For the route plus actual read measurements use one full pass. Exclude one warm-up per method and measurement mode. Run 36 measured paired sweeps using rotations of the six methods and reversed rotations, for each mode, with the same order balanced across positions. Report raw times, paired median and quartiles, and strict sign counts against parent and resolution. Call the optimized HIA plan faster on a measured mode only if its paired median is lower and at least 27 of 36 comparisons favor it against **each** specified control. Report the packed versus uncompressed comparison separately. Report the implied marginal read price using route-only paired median differences. Do not translate a microbenchmark into an end-to-end service speedup. Count state and deployment boundaries separately, including the history value. Keep original loss and site gates unchanged.
