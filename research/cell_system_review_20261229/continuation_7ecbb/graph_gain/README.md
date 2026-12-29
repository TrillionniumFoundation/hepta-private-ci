# Archived asynchronous gain envelopes

The figures visualize all 32 trajectories from the ROG execution collected in
[cloud_graph](../cloud_graph/README.md). They describe a synthetic comparison
recurrence under declared gain, disturbance, delay and scheduling conditions.
They establish no deployed-Cell stability, learning gain or RSI improvement.

![Archived synthetic trajectories and conditional bounds](asynchronous_gain_envelopes.png)

Files: [asynchronous_gain_envelopes.png](asynchronous_gain_envelopes.png),
[asynchronous_gain_envelopes.svg](asynchronous_gain_envelopes.svg),
[PLOT_AUDIT.json](PLOT_AUDIT.json).

## What is plotted

The four panels use maximum delays `D = 0, 1, 3, 9`. At each integer state time,
each trajectory contributes `max_i e_i(t)/w_i`, with all seven weights equal to 1.
Solid lines show the pointwise median over seeds `0, 1, 17, 97`; shaded regions
show the complete pointwise minimum-to-maximum range of those four seeds. These
ranges are descriptive and are not confidence intervals.

Synchronous events update seven coordinates, with fairness window `B = 1`.
Round-robin events update one coordinate, with `B = 7`. The horizontal axis counts
state transitions. It does not compare wall time or equal coordinate-update work.
The point at `t = 0` is the last state in the complete initial delay window.

Dashed lines show the conditional bound
`S + (3/4)^floor(t/(B+D)) * M0`, using each archived trace's complete initial
history to calculate `M0`. The four seeds in each plotted group have the same
initial envelope; the renderer checks this before displaying one bound.
The dotted line is `S = 9/(1 - 3/4) = 36`, the conservative steady radius.
It is not a claim that every finite trace has entered that radius by `t = 420`.

The normalized disturbance bound `9` includes integer noise in `0..8` and the
strictly-less-than-one upward-rounding residual. The full proof and experimental
scope are in [ASYNC_THEORY.md](../ASYNC_THEORY.md) and [PROTOCOL.md](PROTOCOL.md).

## Independent archive checks performed by the renderer

The renderer checked all 34 ZIP entries and the archive CRC, archive SHA-256,
all seven collected byte ranges, the original submitted wrapper, and all four
frozen input files. The current files, submitted freeze, loose manifest and
archived manifest agree. It decompressed every trace and checked its compressed
SHA-256, uncompressed SHA-256 and byte count.

It then ran the existing exact `check_trace` validator on every archived event
and compared each complete returned check result to the archived result.
Recounted totals are **32 trajectories, 13,440 transitions, and 53,760 coordinate
updates**, matching both `RESULT.json` and `COLLECTION.json`.
No trajectory was regenerated and no seed was excluded.

The archive is 413,294 bytes. Its SHA-256 is:

```text
8f9ce84c8a815fbed943225ddab1471c6e615686b2ae677d750896366f058654
```

[PLOT_AUDIT.json](PLOT_AUDIT.json) records all 32 trace identities, the four frozen
source identities, submission identity, plotter identity, output image identities,
software versions and final plotted values. Exact validation precedes the floating
point conversion used for drawing. The original exact final-envelope fractions
remain in [RESULT.json](../cloud_graph/RESULT.json).

## Reproduce from the repository root

```bash
python3 -B tools/hcsn/cell_graph_20261229/plot_results.py \
  --archive research/cell_system_review_20261229/continuation_7ecbb/cloud_graph/graph_result.zip \
  --output-dir research/cell_system_review_20261229/continuation_7ecbb/graph_gain
```

Renderer: [plot_results.py](../../../../tools/hcsn/cell_graph_20261229/plot_results.py).
This rendering used Python **3.12.16**, Matplotlib **3.10.8** and NumPy **2.3.5**.
These are the local rendering versions; the archived ROG experiment used Python
3.14.4, as recorded in its separate execution receipt.
Both PNG and SVG were exported; the PNG was visually inspected for panel labels,
legend, data range and scope text. No Rust tests were run for this plotting work.

## Final archived observations at t = 420

| Maximum delay | Schedule | Median | Four-seed range | Conditional bound, rounded |
| --- | --- | ---: | ---: | ---: |
| 0 | Synchronous | 22 | 20–24 | 36.000000 |
| 0 | Round-robin | 23 | 23–24 | 39.745360 |
| 1 | Synchronous | 21 | 20–25 | 36.000000 |
| 1 | Round-robin | 20.5 | 19–25 | 73.411391 |
| 3 | Synchronous | 21 | 18–27 | 36.000009 |
| 3 | Round-robin | 22.5 | 21–24 | 700.342355 |
| 9 | Synchronous | 20 | 19–21 | 700.345647 |
| 9 | Round-robin | 153.5 | 119–284 | 66,320.789181 |

All observed states satisfy their exact declared envelope. The `D = 9`
round-robin trajectories remain above the steady radius at the end of the finite
archive, while the conditional envelope is more conservative. Printed values of
36.000000 are rounded; the exact finite-time bound is retained in the archive.
