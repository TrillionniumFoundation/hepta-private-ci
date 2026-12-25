# HIA Q24 rounded division: frozen candidate

This package changes only `rounded` in the already qualified word/put-unrolled plasticity source. Seven other functions are byte-identical. The compiler, checked byte memory operations, input domain, two successive ties-even rounds, and final general division remain unchanged.

**Current stage: reconstructed source/protocol and fresh static checks only. The previous workspace and /dev/shm were lost before this package was published. No native candidate invocation, corpus qualification or benchmark has occurred.** The parent must push the frozen package before the final run. Nothing here authorizes production parameter admission.

## Intervention and proof

Baseline SHA-256: `22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98`.
Candidate: `abd9df8f10d3275a89fa25721cedddc40f1779901bd7398a73bd1129e85cbab1`.
The transformation is explicit in `generate_candidate.py` and `SOURCE_CHANGE.patch`; per-function hashes are in `SOURCE_PINS.json`.

The original `abs64` call is retained. On every successful return its i64 magnitude a is in [0,2^63−1]. For Q=2^24, q=a>>24 is floor(a/Q), r=a&(Q−1) is a mod Q, and q&1 is q mod 2. Signed arithmetic shift is exact because a is nonnegative and the same-type shift constant is 24. The original comparisons still increment q exactly when 2r>Q or when 2r=Q and q is odd, then restore the original sign. q≤2^39−1, its increment≤2^39 and 2r<2Q, so no new overflow is possible. The original i64::MIN trap remains because `abs64` is still first.

Two new constants use unique v30/v31 slots inside `rounded`. The fixed compiler accepts these indices. The two separate calls from `raw_delta` remain intact; the general signed division in global projection is unchanged. `word`, `put`, `abs64`, `clip`, `raw_delta`, `count_change`, and `plasticity_step` retain their complete function bytes. Header caching discussed in `HIA_PRIMITIVE_FOLLOWUP.md` is not implemented.

## Protocol

`PROTOCOL.json` predates the compile-only diagnostics. Every previous measurement field except the intervention description is unchanged:

- The retained 2,235 valid + 39 invalid frames, decompressed SHA-256 `98dbbd659f9316b0fc5f6e0dcf29d53fb87cccb4b945a3130b9029f3a43d3464`. No fresh cases. All three native implementations must match each status and output; invalid output must equal input. The original rational reference checks every valid case.
- The original Rust helpers and wrapper. Whole Rust source SHA-256 is `2675fd4f54a24996e68635f305cfc3ba18bcdca2aab3d183c6b21ec97bbfdb4e`. The `--baseline-dir` flag supplies the original HIA package's corpus/reference/wrapper; the measured baseline is this package's already optimized `baseline.hepta`.
- The same two full-kernel paths, group counts 1/7/64/256, all six baseline/candidate/Rust orders repeated twice, 256 calls and 32 warmups per block: 288 main blocks.
- All six original helper probes remain: word, put, raw_delta, rounded, clip, probe_noop. Their inputs, 8,192 calls, alternating orders repeated six times and 32 warmups are unchanged: 144 helper blocks. None is removed.
- Identical `clock_loop.c`, first-allowed-CPU affinity, wall/thread CPU clocks, switch counts and CPU endpoints. Total: 432 blocks.

`DRIVER_CHANGE.patch` records the harness adaptation: read the frozen protocol, bind the package, use the new baseline/transformation, require an invoker-attested frozen commit, and keep native outputs/temp files under /dev/shm. Timing loops/workloads remain unchanged. `analyze.py` adds static rounded/raw_delta observations without changing the paired main comparison.

Do not expand or repeat measurements in response to results. Retain failures; changes to runnable source require another freeze. This is a single-host descriptive comparison, not proof of cross-host speed, task efficacy, full-owner equivalence, production readiness or RSI. Retain negative results.

## Environment loss and reconstruction

The original unpublished package and native temporary directory were lost when the execution host was replaced. This reconstructed package has a new manifest. Candidate, PROTOCOL and investigate.py bytes reproduce the exact SHA-256 values retained in the conversation; generator/theory-report strings survived in the tool store. The README and source pins were updated to describe recovery honestly.

The original `DEVELOPMENT_EVENT.json`, `baseline-rounded.asm`, `candidate-rounded.asm`, native objects/libraries, and command stdout/stderr are not retained. They are deliberately absent. `ENVIRONMENT_LOSS.json` records this distinction; there is no fabricated replacement for those raw records.

Before the loss, the conversation reported successful compile/link-only inspection, with rounded IDIV sites 3→0, static instructions 226→201 and per-function frame bytes 1072→1104. Those are **historical observations reported in the conversation, not freshly verified native evidence in this recovered package**. No native candidate had been loaded or called. No compile or native operation has been repeated during reconstruction. The old machine-code output is not claimed to survive.

Fresh `STATIC_CHECKS.json` covers source/hash reconstruction, seven unchanged functions, Python syntax, original measurement fields, identical main/helper timing-loop ASTs and identical C timer bytes. It does not claim native parity or measured speed. The full retained 2235+39 qualification and all 432 timing blocks remain pending the new parent-pushed freeze.

`HIA_PRIMITIVE_FOLLOWUP.md` is the cached original theoretical/source review, with its original SHA-256. Its prior-host file paths and earlier measured performance discussion remain historical source context; they are not a declaration that the old host files are present again.

## Run only after the parent pushes the frozen package

Provide the intact original HIA package, original Rust file, pinned compiler, Rust toolchain, GNU cc/ld/objdump, Linux x86-64, and a new output directory. Replace the commit placeholder with the parent's pushed 40-character SHA. It is recorded as an invoker attestation, not independently verified through Git.

```sh
python investigate.py \
  --baseline-dir /absolute/path/to/research/cell_rsi_20261213/hia \
  --compiler /absolute/path/to/stack-module-compiler \
  --rustc /absolute/path/to/rustc \
  --rust-subject /absolute/path/to/codex-rs/hepta-neuron/src/plasticity.rs \
  --freeze-commit PUSHED_FROZEN_COMMIT \
  --output /dev/shm/hepta-rounding-0a0996/qualified-run-01
python analyze.py /dev/shm/hepta-rounding-0a0996/qualified-run-01
```

The runtime owner supplies recovered compiler/rustc paths through the CLI; this package does not assert that prior-host paths still exist. Compiler and original Rust source hashes and the required Rust version remain pinned. The runner verifies FROZEN_MANIFEST, the original package, source/compiler/corpus identities, and exact candidate regeneration; it rechecks bound bytes after the run. Preserve RESULT/TIMINGS/PROTOCOL/analysis and command evidence alongside the source, without committing reconstructible native binaries.
