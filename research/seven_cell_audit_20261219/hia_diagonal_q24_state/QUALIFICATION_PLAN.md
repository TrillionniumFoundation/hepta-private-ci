# Frozen-plan candidate: Q24 state with Q12 diagonal coefficients

Status before review/freeze: source preparation only; no H assembly, native build or native invocation.
The new scientific choice is state precision. The coefficient domain and diagonal recurrence remain explicit.
This plan does not replace the G record or select cases from prior confirmation labels.

## 1. Scope and artifacts

The candidate has one HIA module, `temporal_diag_q24_state_step`, with step/reset modes.
The same entry accepts Q12 int16 coefficients and Q24 int32 state/input.
Full buffer/range validation precedes every output store, including in reset mode.
`TEMPORAL_DIAGONAL_Q24.md` gives the mathematical target and its qualifications.
`buffer_contract.json` gives byte order, shape, numeric ranges and the host boundary.

The 11 frozen files are the two documents above, this plan, `generate_source.py`, the `.hepta` module,
`build.py`, `check_support.py`, `check_cases.py`, `paired_precision.py`, `continuation.py`, and `check.py`.
The freeze schema is `hepta.hia-diagonal-q24-source-freeze.v1`.
Its `files` map must equal the complete filename-to-SHA256 inventory; `dependencies` must equal `build.DEPENDENCIES`.
Freeze records and run outputs live outside these source files.
Preparation may emit source text and check Python syntax; it does not assemble or run HIA.
Only after independent source review and freeze may the build and checker below execute.

## 2. Fixed external dependencies

| Dependency | SHA256 |
|---|---|
| G pure source generator | `1cab72dd0314e202b3c242a1d53ece9263fe5247e5073494154a3bee0aa1c189` |
| Original G library | `16046c97ebefaf8a23c28140b48339b37f569459ff6c44ede269482d4526585b` |
| Original G `BUILD_RESULT.json` | `05318c52f54aead6c5a3dd66fa0f9d82c0cd2d473313bfa57934c776f5bbc323` |
| Original G source freeze | `a06e9c24cc940514540496ae0257f885e0d4142919f34f1a419d159822e0b3b2` |
| Original qualified B3 image | `8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a` |

The compiler source revision remains `ef784f65c50bcc3c72ffffbb715caadcf0f96b44`.
The generator imports only verified pure emitter definitions from G; it never writes a G file.
The build compares regenerated H text exactly to the frozen `.hepta` bytes before compiling.
Only this new module is compiled. No old compiler bootstrap or G module is rebuilt.
G's original 845-call run remains its original evidence; the new paired calls below have separate traces.

## 3. Fixed Q24 parent inventory

All arithmetic acceptance uses the directly signed Python integer formula, independently of the unsigned-offset HIA implementation.
Normalized references, input quantization and error inequalities use exact `Fraction`, not float64 tolerances.

| Fixture | Native calls | Successful coordinates |
|---|---:|---:|
| Both signs, all 4096 residues at high int32 magnitudes | 8 | 8192 |
| Full 7×5×7×5 Cartesian coefficient/state/input boundaries | 2 | 1225 |
| Fixed seed `2026121967`, width1024, two transitions | 2 | 2048 |
| Direct Q24-input six-coordinate trajectory | 256 | 1536 |
| Exact tight positive-state error bound | 256 | 256 |
| Two distinct native fixed states | 1 | 2 |
| Negative-coefficient two-cycle | 8 | 16 |
| Reset then reachable positive fixed state | 18 | 18 |
| Reset then reachable negative cycle | 10 | 10 |
| Exact rational Q24 inputs, including positive/negative half ties | 33 | 198 |
| Reset at widths1/6/1024, trajectory reset and next step | 5 | 1043 |
| New paired trajectory: Q24 side | 256 | 1536 |
| **Q24 successful parent subtotal** | **855** | **16080** |
| Rejections below | **70** | — |

The 70 rejected cases comprise 14 structural cases and 56 numeric cases.
Structural cases cover header lengths0/8/15, two invalid modes, widths0/1025/u64-max, and ±1 byte for each buffer.
Widths0 and1025 have exact matching declared lengths; their rejection cannot be explained by a size mismatch.
The u64-max width uses small buffers and must reject before size multiplication.
Numeric cases use both modes and first/last coordinates: four invalid `a`, two invalid `b`, four invalid state and four invalid input values.
State/input tests include both adjacent domain violations and the int32 endpoints.
Every rejected call must return `0xffffffff`, leave every complete buffer unchanged, and preserve all guard bytes.
Guards provide finite functional checks; they are not a general memory-safety proof.
The Q24 parent must total925 calls,855 successes,70 rejections,849 step successes and6 reset successes.

## 4. New paired precision fixture

The fixed width is6 and length256. `paired_parameters` and `paired_input` specify every coefficient and input before execution.
The input formula is `((53*t+29*j)*(t+5)) % 8193 - 4096` for t1..256 and j0..5.
Initial Q24 state equals4096 times the initial Q12 state, and every Q24 input equals4096 times its Q12 input.
Both native states then evolve independently; the checker never resynchronizes them from one another.
The common exact reference uses the same normalized input, coefficients and initial state.
There are256 new original-G calls and256 new Q24 calls; the order within each step is G then Q24.
Every point keeps signed errors, absolute errors, their difference, both bounds, states and inputs.
Counts of lower/equal/higher Q24 error, both maxima and means are descriptive finite-fixture results.
Acceptance requires each implementation's own integer oracle and reference bound, without requiring Q24 dominance.
The input rescaling preserves input quantization error; it does not improve an earlier unquantized signal.
Whole-suite or per-call clocks are not an equal-condition speed experiment.

## 5. Original-state continuation in one new process

Save the actual Q24 state after step64 of the direct Q24 trajectory, with all remaining192 input vectors.
Bind it to the exact new build/library/freeze and fixed dependencies.
Read the payload bytes once, hash those same bytes, then parse and validate them.
Launch one fresh `sys.executable -B check.py` child; persist a STARTED observation immediately after Popen.
A caught parent-side failure also polls the original child, kills it if still running, and waits before recording its final state.
The original failure is preserved; a cleanup failure is explicit and never establishes a stable completed run.
No retry, hidden warmup or reset is allowed. All192 child states must equal the original parent suffix bit for bit.
The child invokes only Q24,192 times over1152 coordinates; it does not load or call G.
This tests explicit numeric-state portability between processes, not owner custody or crash-journal recovery.
All calls across parent, child and the new G pair total1373, with18768 successful coordinates and70 rejections.

## 6. Execution and evidence discipline

Use a new empty build directory and a separate new empty check directory on Linux x86_64.
Run `build.py --compiler-root DIR --compiler-image B3 --freeze FILE --g-generator G_SOURCE --output NEW_BUILD`.
Then run `check.py --build NEW_BUILD --freeze FILE --g-build ORIGINAL_G_BUILD --g-freeze ORIGINAL_G_FREEZE --g-generator G_SOURCE --output NEW_CHECK`.
No checker flag changes cases, dimensions, seeds, thresholds or the original library pins.
Preserve source/build receipts, object/ELF identities, linker logs, full before/after call traces, pair rows, child payload, stdout/stderr and PID records.
Pre/post checks bind all listed H source files and original G dependencies. Failure preserves its partial records; no overwrite or success reinterpretation is allowed.
Parent CPU limit is180s/address space512MiB; child20s/256MiB and30s wall supervision. These are caps, not planned experiment lengths.
The whole-check wall includes child wall; parent process CPU excludes child CPU, whose user/system clocks are separately recorded.
Each native span excludes buffer packing, trace I/O and Fraction reference work. These are not full-system energy measurements.
The payload expands from10 to16 bytes per coordinate across all three buffers, plus the unchanged16-byte header.
No training, labels, optimizer, GRU comparison, task utility, independent evaluation owner, production adoption or RSI claim follows from this qualification.
