# A local HIA update agrees exactly with C and costs more per paid event

The pinned native HIA v8 and optimized C kernels agree on all
4,052 forecasts and 4,052 settlements. At the observed median
wall time, a prepared pair runs about 41 times faster in C.
The earlier receiver-local forecast already trailed the strongest
paid endpoint. The implementation preserves those losses and
adds no evidence of a training speed advantage.

## Correctness and compiler behavior

Replay reconstructs 2,026 receiver observations, including
both orders, the full panel and both direction-specific
panels. Running both step sizes produces 4,052 pairs.
These observations share tasks. Each dispatch receives 72 bytes
and writes 56. An outcome sentinel enforces the first phase.
Only the second phase receives a paid label. The host binds
the two calls and their source state. The result arrays agree
with the previously committed Q18 forecasts and the rational
check of the Q24 weight transitions. State advances once per
settled task during verification. Both archive traversals give
identical reports. Four tests cover the archived receipt,
boundary distributions, randomized inputs and malformed frames.

The first generated program failed to compile. Its forecast and
settlement branches forward 19 and 22 parameters. The retained
reproducer in rejected.py returns exit code 2 on the pinned
compiler. The process returned zero bytes on either diagnostic
stream. Separate integer-sum probes compile and run for 6, 15
and 16 arguments and fail with the same code for 17, 19 and
22. This isolates a reproducible boundary for this compiler and
these examples. It does not establish a universal HIA limit.
The accepted generator caps the lists at 16, carries the original
input buffer and rereads four words in forecasting and another
seven on settlement. The resulting 13,857-byte source compiles
to a 25,448-byte native artifact without fallback. compiler.json
preserves the exact source digests and outcomes. The compiler
probes are a separate diagnostic outside the timing procedure.

## Timings

Medians of 18 rounds in ns per event, including dispatch and
output comparison, are below. Each of three fresh executions
used one warmup pass per arm and six timed rounds in rotated and
reversed order. Each round repeats its 4,052 prepared events
four times. Copy only reproduces expected output.

| Phase | HIA wall | C wall | Copy wall | HIA CPU | C CPU | Copy CPU |
|---|---:|---:|---:|---:|---:|---:|
| Forecast | 2,099.59 | 37.87 | 8.75 | 2,063.94 | 37.98 | 8.86 |
| Settlement | 2,805.62 | 83.00 | 8.77 | 2,703.66 | 83.10 | 8.86 |
| Pair | 5,087.34 | 123.82 | 18.27 | 4,813.48 | 122.49 | 18.38 |

Pair wall ranges are 4,777.29–6,242.89 ns for HIA and
117.43–436.26 ns for C. HIA won zero of 18 paired wall rounds
in every panel. The reciprocals of the median pair times are
about 197 thousand and 8.08 million prepared pairs/s. The loop
checks every result against precomputed expected words. It
reuses already prepared inputs, including earlier weights,
so it measures neither chained throughput nor live feedback
latency. CPU and wall time both show the gap. This test does
not isolate the contribution of register allocation, loads
or any particular compiler optimization.

Median HIA pin and build cost 29.83 and 265.56 ms. GCC 13.3
with -O3 takes 315.15 ms. The shared loop takes 114.59 ms to
build and 0.51 ms to load. Loading both kernels takes 0.42 ms.
Recovery of earlier selections takes 30.40 s and sequential
verification 2.36 s. The nominal 19.76 ms combined HIA setup
saving relative to the C build is offset after roughly 3,982
pairs if the separate medians applied additively. This is
illustrative. Source generation, process startup, communication,
tool execution and waiting for paid labels are outside that
calculation. The small build difference cannot establish a
cold-start advantage. Retained timings apply to one host.

## Reproduction

From research/cell_utility use TAU as in direct_cancel_read.
Use the CHAIN, TOOL, CCHIA and PROBE preparation in
direct_cancel_inside. Binary receipts require the pinned
compiler and matching GCC and linker builds. The compiler
binding checks are scoped to the earlier candidate.
The fixed source can be printed with the generate module.

```sh
export PYTHONPATH="$PWD:$PROBE"
p=neuro_joint.relay.direct_cancel_wealth_native18
r=neuro_joint/relay/direct_cancel_wealth_native18
python3 -B -m "$p.run" | cmp - "$r/source.json"
python3 -B -m "$p.compiler_cases" | cmp - "$r/compiler.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_native18" "$p.test_results"
python3 -B -m "$p.report"
```
