# The simplified update saves time in C and gives mixed results in HIA

Across 54,145 prepared calls all four native implementations
returned exactly the committed forecast and next state words.
The C implementation simplified to a count addition took
26.4% less median wall time per observed task than the
unreduced gradient implementation. The same simplification
in HIA lost the aggregate wall comparison in 17 of 30 rounds.
This is a comparison of two expressions for the same update.

## Measured calls

The full and two directional pilots in both orders contribute
22,208 forecast calls, followed by 22,208 local settlements.
The earlier paid collective also delivered 9,729 nonempty
period updates containing 155,372 remote copies of observations.
Another 1,119 receiver-period opportunities had zero increment
and caused no native update. The copies do not represent
independent labels. Each frame holds 32 local input bytes
and 56 result bytes. No extra bytes cross the network.

The first three rows are median wall ns per prepared call.
The last two sum all three panel measurements of corresponding
rounds and divide by 22,208 before taking a median. This
amortizes incoming work at its actual frequency. It estimates
total arithmetic per task. It is not a measured request latency.

| Panel | HIA direct | HIA gradient | C direct | C gradient | Copy |
|---|---:|---:|---:|---:|---:|
| Forecast | 1,458.28 | 1,310.19 | 61.58 | 82.98 | 11.52 |
| Local update | 1,283.47 | 1,317.90 | 59.56 | 80.69 | 10.29 |
| Incoming batch | 1,300.07 | 1,310.70 | 62.89 | 81.31 | 8.92 |
| Per task wall | 3,447.13 | 3,365.88 | 152.75 | 207.54 | 25.41 |
| Per task CPU | 3,204.78 | 3,203.75 | 152.64 | 206.63 | 25.66 |

C direct won 29 of 30 wall and 30 of 30 CPU comparisons
after amortization. The corresponding HIA counts were 13
and 16. Aggregate wall ranges were 139.37–379.92 ns and
192.83–454.55 ns for C direct and gradient and 2,962.73–
4,361.89 ns and 3,080.99–4,073.77 ns for HIA. Three fresh
runs each used one warmup pass per arm and ten measured passes
per panel, rotating all five positions and reversing the
second half. Timing variation includes shared-host scheduling.
These paired observations on repeated inputs are dependent.

Results include the checked native call and C loop comparison.
The copy control uses the known expected bytes. Each settlement
recomputes the old forecast before returning the new state.
Before timing, a separate replay reconstructs earlier purchases,
receiver state, delivery schedule and resulting pilot estimates.
Each timed input uses that verified reference state. Network
wait, service calls and native-to-native state chaining are
outside the clock. The median costs of earlier commitment
replay and preparing the state sequence are 21.41 and 2.14 s.

## Build and interpretation

Four different binary hashes were observed. The pinned HIA
backend used no fallback. With the retained compiler and GCC
13.3 -O3, setup medians in milliseconds are below.

| Implementation | Generate | Compile and link | Load |
|---|---:|---:|---:|
| HIA direct | .873 | 207.878 | .274 |
| HIA gradient | .579 | 118.627 | .141 |
| C direct | prewritten | 214.462 | .176 |
| C gradient | prewritten | 214.872 | .191 |

The shared native loop takes 265.00 ms to build and .59 ms
to load. HIA pinning takes 26.51 ms once. Compilation ran
in fixed order so setup differences can include cache effects.
The gradient expression carries an exact integer division.
An algebraically reduced gradient implementation can use
the same kernel as the direct update. No loss or economic
value changes, and the speed measurements do not separate
direct editing from backpropagation in arbitrary networks.

Both traversal receipts agree. Four tests cover count bounds,
synthetic checks, rejection before output and alignment with
the prior receipt. For reproduction from research/cell_utility
use TAU from direct_cancel_read and the pinned CHAIN, TOOL,
CCHIA and PROBE preparation in direct_cancel_inside. The
binary receipts also depend on GCC and linker versions.

```sh
export PYTHONPATH="$PWD:$PROBE"
p=neuro_joint.relay.direct_cancel_shift_native8
r=neuro_joint/relay/direct_cancel_shift_native8
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_native8" "$p.test_results"
python3 -B -m "$p.report"
```
