# Reusing powers across separately initialized streams

The parent experiment found a regression when short watch recordings each rebuilt their powers. A common trainable layer can instead cache its powers across streams until the model parameters change. This follow-up uses the same archived signals. It tests execution on those same records after observing the earlier timing; it adds no new recognition or biological evaluation.

One call consumes a sequence of independently initialized examples at fixed weights. On first observing an input-run length that needs a new binary power, the native implementation extends that symbol's cache. It applies binary powers to the observed runs of the current example and accumulates cotangents for each shared power. Each example's input-state adjoint and full terminal state (including unnormalized reward totals) are returned separately. Before processing the next example it releases the current example's forward tape. Squaring operations are reversed once when the shared-parameter update is due. Their accumulated cotangents give the VJP for the **sum** of the examples' losses. Different weights require a new cache; a separate parameter gradient for every example would require a different output interface. The current batch call plans per-example tape size from its already available run lengths. It needs no future examples to select which powers to build.

The dense C control uses a single outer call for the batch, identical saved input states, one reverse pass per recording, and summed parameter cotangents. Both branches use the same terminal cotangents and kernels. Dense arrays containing real signals are supplied to both timed paths. Run discovery and power construction are charged to the jump path. Packed-only figures are in shared.json. The rebuild timing additionally charges the same three parameter-dependent matrices and derivative calculations. One BLAS thread and nine measured alternating-order reps were used.

| Input | Matrix squares, separate / shared | Dense / shared VJP ms | Speed ratio | Rebuilt dense / shared ms | Rebuilt ratio |
|---|---:|---:|---:|---:|---:|
| 40 BasicMotions records | 208 / 8 | .883 / .340 | 2.59× | 2.146 / 1.486 | 1.44× |
| 144 Allen sweeps | 1,447 / 13 | 81.970 / 3.519 | 23.29× | 84.555 / 4.947 | 17.09× |
| 40 short alternating streams | 0 / 0 | .740 / .761 | .97× | 2.031 / 1.851 | 1.10× |
| 40 short streams with dwell 16 | 480 / 12 | .730 / .185 | 3.94× | 1.776 / 1.309 | 1.36× |

Across both real inputs, the maximum unnormalized cumulative reward difference was 1.29e−7, the maximum terminal mass difference was 5.06e−14, and the largest physical parameter VJP difference for the summed objective was 2.58e−11. The alternating control has no recurrent power to share and no stable arithmetic speed advantage. The comparison is confined to the specified regenerative layer and a shared update. It cannot convert changing endogenous price feedback into a constant transition.

Run `OPENBLAS_NUM_THREADS=1 python batch.py` from this directory. Pass `--repo /absolute/path/to/checkout` if running outside the repository. The original per-stream results, including their short-recording regression, remain in the parent directory.
