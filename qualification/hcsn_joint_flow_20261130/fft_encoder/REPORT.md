# Fast stable spatial propagation and a fresh classification test on the corrected grid

For uniformly spaced representative reserves g_i=g₀+ih, the positive-density part of the transition for an interior output bin is a sum of a Toeplitz and a signed Hankel product. With d the wall jump, m the local constant drift, and B(z)=Φ((z+h/2)/w)−Φ((z−h/2)/w), the direct term uses B((j−i)h+d−mΔ) and the reflected term uses c_i B((j+i)h+2g₀−d−mΔ), where c_i=exp(−2m(g_i−d)/σ²). Zero the displaced nonpositive starting rows and route their mass to the hit port. The first and last bins have nonstandard edges and are calculated directly. Reversing the reflected input converts the Hankel product into a convolution. Two FFT convolutions cost O(N log N) arithmetic and O(N) working space per independently driven population, compared with a dense N-by-N step.

Negative drifts can make c_i huge where reflected mass is tiny. With a=max(−2mh/σ²,0), multiply each reflected input by exp(−ai), multiply the kernel by exp(a(j+i)), and multiply output j by exp(−aj). Evaluate Gaussian intervals through the smaller tail. Drop image contributions only where their entire nonnegative mass above zero is ≤2e-17 per input row. Under 1,920 fixed randomized stress cases with drifts in [−1,.55] and wall jumps in [−.36,.36], the maximum absolute error against a stable dense evaluation was 5.56e-16, and the hit-port error was 3.34e-16. The earlier direct CDF-difference implementation lost up to 3.24e-9 in this expanded stress domain. On the first real waveform per dataset the maximum trajectory difference across all resolutions was 4.45e-15. This agreement covers the registered test range. Exponentials at arbitrarily extreme drift can exceed machine range.

| Bins | Batch | Stable dense median | FFT median | Measured speed ratio | Dense / FFT tracked peak |
|---:|---:|---:|---:|---:|---:|
| 8 | 32 | 0.518 ms | 0.510 ms | 1.02× | 0.110 / 0.065 MB |
| 31 | 32 | 5.907 ms | 0.908 ms | 6.50× | 1.534 / 0.241 MB |
| 110 | 32 | 74.910 ms | 2.363 ms | 31.71× | 16.032 / 0.856 MB |

Timings compare the two CPU implementations of a *single population-transition primitive* on identical corrected inputs, after warm-up with seven repetitions. They do not compare whole training runs to another network architecture or establish an energy benefit.

| Dataset | Native 8 bins | Corrected 31 bins | Corrected 110 bins |
|---|---:|---:|---:|
| ArrowHead | 110 | 97 | 98 |
| BasicMotions | 32 | 31 | 31 |
| GesturePebbleZ2 | 107 | 108 | 108 |
| GunPoint | 105 | 107 | 107 |
| ItalyPowerDemand | 936 | 932 | 932 |
| JapaneseVowels | 359 | 359 | 359 |
| PickupGestureWiimoteZ | 26 | 27 | 27 |
| RacketSports | 122 | 124 | 124 |
| Pooled correct / 2,124 | 1,797 | 1,785 | 1,786 |
| Mean balanced accuracy | 75.51% | 74.79% | 74.87% |
| Mean cross entropy | .64371 | .64791 | .64887 |

Each model reused the original physical gain/port scales and fitted a new unquantized direct ridge head. The finer grid improved four individual counts, tied one and lowered three relative to native, including twelve fewer correct on ArrowHead. A numerical improvement against an unbounded reference process does not by itself improve predictive accuracy. A corrected source packet reached 1.29036 in original normalizations; an eight-bit wire restricted to [0,1] would need a different scale or a bounded transform. Weight and prediction archives, all source/test hashes and probabilities are included as in renewal_stack and renewal_resolution.

Run `python verify.py`. Full evaluation uses `python study.py DATA_DIR RENEWAL_RESOLUTION_DIR RENEWAL_STACK_DIR CONVEX_SPEECH_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY DATASET --out RESULTS_DIR`. Run `python stress.py RENEWAL_RESOLUTION_DIR` and `python benchmark.py RENEWAL_RESOLUTION_DIR` to repeat the primitive checks.
