# A deployable CPU encoder with timed internal physical updates

The C++17 implementation executes the two coupled, moving-wall and resetting populations as one native call. It constructs reusable FFTW3 plans, computes positive and reflected convolution in a shared workspace, updates each layer's physical drift and both financing channels, and emits the four five-port transmission windows. Six independently configurable gains are accepted, or a shared three-vector through the wrapper. Linux C++17 compiler and system FFTW3 are the build dependencies. SciPy/NumPy remain the experimental CPU baseline and implement the readout and physical fitting harness. Independent raw-input checks use six deliberately unequal physical gains. The C++ wrapper supports deterministic disposal and serializes reuse of a workspace.

The pipeline used the corrected 110-bin domain and the original eight official supervised split pairs. It fits the directly calibrated ridge head, perturbs each of three shared physical gains once with 1e-4, forms a three-by-three Fisher update and selects a source-only accepted step, then predicts the held split with the frozen head. Each task took five complete source encodings and two held encodings if the first step passed. This is a trainable internal parameter experiment, with a forward-probe fitting method. There is no hidden use of an analytic backward in these timings.

| Dataset | Dimension | Held correct before → after | Native whole pipeline | SciPy whole pipeline |
|---|---:|---:|---:|---:|
| ArrowHead | 1 | 98 → 98 | 2.03 s | 2.83 s |
| BasicMotions | 6 | 31 → 31 | 4.52 s | 5.25 s |
| GesturePebbleZ2 | 1 | 108 → 109 | 4.12 s | 2.65 s |
| GunPoint | 1 | 107 → 106 | 1.39 s | 1.99 s |
| ItalyPowerDemand | 1 | 932 → 957 | 8.60 s | 5.06 s |
| JapaneseVowels | 12 | 359 → 360 | 65.43 s | 50.41 s |
| PickupGestureWiimoteZ | 1 | 27 → 29 | 1.68 s | 1.46 s |
| RacketSports | 6 | 124 → 124 | 17.58 s | 16.81 s |

Both implementations emitted the same 2,124 held class decisions before and after the update. Baseline features differed by at most 5.83e-15. The updated features, including the effect of finite-difference fitting, differed by at most 3.77e-11. Pooled correct rose from 1,786 to 1,814, including +25 on ItalyPowerDemand. Single-run times above involve concurrent tasks on shared CPUs and do not establish isolated machine throughput.

Two additional experiments ran the implementations as ordered pairs with alternating ordering and warmed FFT contexts. On GunPoint, five repetitions gave median 1.063 s native versus 1.752 s SciPy. On BasicMotions, three repetitions gave 3.302 s native versus 3.180 s SciPy. Shared-host variation remained. The original 31.7× microbenchmark compared a fast spatial operator with a dense one. Once both full implementations use fast spatial propagation, the C++ encoder exposes no general training-time advantage on this evidence. The batched SciPy FFT can be competitive on wider inputs. Timings start at already-parsed, standardized arrays and available price basis; they include all training/held encodings, ridge and temperature fitting, the physical-gain update and its line search, and the two held predictions. Compilation, read/parse, normalization, deterministic basis construction and shared-library loading are outside the timed boundary.

Build with `python build.py --out /tmp/libhepta_fft.so`. The tested Debian x86-64 build was rebuilt independently through the supplied wrapper and produced the same binary SHA-256. No platform-specific binary is bundled. Run `python verify.py`. For complete reruns use `python study.py DATA_DIR FFT_ENCODER_DIR RENEWAL_RESOLUTION_DIR RENEWAL_STACK_DIR CONVEX_SPEECH_DIR DUAL_SPEECH_DIR ORIGINAL_PRICING_PY COMMON_WALL_PUT_PY /tmp/libhepta_fft.so DATASET --out results`. Add `--repeat 5` for repeated paired measurements. The FFTW interface reference is https://www.fftw.org/fftw3_doc/Real_002ddata-DFTs.html .
