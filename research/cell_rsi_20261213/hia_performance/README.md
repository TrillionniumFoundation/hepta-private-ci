# HIA Q24 plasticity: bounded performance investigation

**One candidate passed the original 2,235 valid and 39 invalid cases and reduced native call time relative to the HIA baseline. It remains substantially slower than Rust.** Production dispatch and the original qualified package are unchanged.

## Question and intervention

The preceding qualified port had high call cost. This investigation asks whether its fixed eight-byte serialization loops are a meaningful source of that cost. Only the `word` and `put` helper bodies change: each fixed eight-iteration loop is expanded into eight explicit byte operations. The other six functions, including the complete prevalidation, arithmetic, rounding, clamp, and L1 logic, remain byte-for-byte identical in HIA source.

The inspected upstream [opcode catalog](https://github.com/TrillionniumFoundation/Hepta/blob/f33d8da316de8fdf27b504371f1a5310997ff548/hepta/hia_opcodes.py) defines checked `buffer.load` and `buffer.store` for `u8`. Its [native lowering](https://github.com/TrillionniumFoundation/Hepta/blob/f33d8da316de8fdf27b504371f1a5310997ff548/tools/generate_hia_selfhost.py) checks byte bounds and emits byte memory operations. This candidate uses those existing primitives. It adds no compiler opcode, native pointer shortcut, unchecked load, or relaxed input domain.

Both versions execute eight checked loads per word and eight checked stores per write, and keep the same number of helper calls. The removed operations are fixed-loop branches, index updates, repeated shift-count multiplication, and SSA block-argument movement. The baseline machine code visibly moves block parameters through stack slots on each iteration. Fixed expansion removes its backward jumps while retaining byte bounds checks.

## Integrity and finite correctness

- Compiler: unchanged SHA-256 `b1c851a0896fa6071f800e1146c3c27d0c6cf85059e9a6281b46d42908a3f59f`.
- Baseline source: `66d08c9b88ae467187dd409b9c6c7e87722721fdbe3aaed089ee765a4f4fe2c1`.
- Candidate source: `22d9961785d2065f71bf177cca455c5e94c180e68ecdfa92922a414178c3fd98`.
- The freshly built baseline ELF object and shared library match the hashes of the preceding qualified baseline exactly.
- The full retained corpus is identified by uncompressed SHA-256 `98dbbd659f9316b0fc5f6e0dcf29d53fb87cccb4b945a3130b9029f3a43d3464`; all 2,274 records are reused.
- Candidate, baseline HIA, and native Rust outputs agree byte for byte for all records. The independent rational reference is also checked for every valid frame.
- The same 39 invalid frames return `1` without mutation. The numerical domain and the original two successive ties-even rounds are unchanged.

The accepted 1–256 dimension denotes parameter groups in a call, not a qualified cell-population size. The original compiler-rebuild and whole-owner limitations continue to apply.

## Fixed measurement protocol

`PROTOCOL.json` was written before builds and measurements. It fixes two paths, four group counts, and all six orders of baseline/candidate/Rust, repeated twice. Each block executes 256 native calls after 32 warmups. There are 288 full-kernel blocks, followed by 144 helper blocks. Helper blocks execute 8,192 calls with balanced alternating implementation order.

`clock_loop.c` calls native functions using the same 16-byte-per-parameter slot ABI inside a C loop. Python crosses this timer ABI once per block. This removes the preceding experiment's per-call Python loop overhead, so absolute values and HIA/Rust ratios are not directly comparable to the preceding ctypes-only table. Both implementations still include their own frame processing; the Rust wrapper retains its per-call Vec allocation.

The process is pinned to the first allowed logical CPU. Every block records wall time, thread CPU time, voluntary/involuntary scheduling switches, and CPU identity at both ends. Every measured full-kernel result is checked against the rational reference after its block. Helper probes add exports only to separate research libraries; the candidate's supported export remains `plasticity_step` alone.

## Observed full-kernel result

These are medians of 12 blocks per cell, using thread CPU time in microseconds per call. They are descriptive measurements on this one host.

| Global projection | Groups | HIA baseline | HIA candidate | Rust | Baseline / candidate |
|---|---:|---:|---:|---:|---:|
| Unused | 1 | 1.790 | 0.429 | 0.025 | 4.17 |
| Unused | 7 | 4.347 | 1.735 | 0.092 | 2.51 |
| Unused | 64 | 29.140 | 12.184 | 0.722 | 2.39 |
| Unused | 256 | 115.490 | 48.985 | 3.327 | 2.36 |
| Applied | 1 | 1.394 | 0.458 | 0.031 | 3.04 |
| Applied | 7 | 4.921 | 1.924 | 0.122 | 2.56 |
| Applied | 64 | 38.036 | 16.409 | 1.228 | 2.32 |
| Applied | 256 | 152.369 | 62.305 | 5.283 | 2.45 |

The candidate was faster in all 96 matched baseline/candidate blocks. Its ratio of CPU medians improves by 2.32–4.17 times relative to baseline. It still takes 11.79–18.91 times the Rust time across this matrix. These data support a finite performance improvement over the HIA baseline; they do not support HIA acceleration over Rust, training acceleration, or end-to-end agent improvement.

## Attribution and resource tradeoffs

| Isolated helper | Baseline median CPU ns | Candidate median CPU ns |
|---|---:|---:|
| Read one 64-bit word | 56.51 | 17.75 |
| Write one 64-bit word | 61.56 | 24.82 |
| Minimal slot-call probe | 1.65 | 1.65 |
| Raw delta arithmetic, unchanged source | 38.34 | 35.32 |
| Signed rounded division, unchanged source | 15.24 | 16.86 |
| Clamp, unchanged source | 3.45 | 2.96 |

The intervention and isolated measurements identify fixed-loop/block-transfer overhead as a substantial baseline cost. A bare native call is much cheaper than either serialization helper; this does not measure the full cost of marshaling every argument at an internal call site. Timing differences in unchanged helper sources also demonstrate noise and possible code-layout effects. No exact cycle attribution is claimed.

Source-derived call counts are `13 + 4n` word reads and `n + 2` word writes before global projection; the projected path adds `n` reads and `n` writes. This explains why serialization improvements remain meaningful with larger batches. Those counts are not independent performance measurements.

Expansion costs space. The ELF object grows from 13,752 to 15,056 bytes. The `word` frame grows from 992 to 1,664 bytes, and `put` from 960 to 1,424 bytes. Static instruction counts increase even though the loop executes fewer total instructions per word. The retained disassemblies show one backward jump in each baseline helper and none in the corresponding candidate. The frame sizes are per function, not a whole-program peak stack proof.

## Noise, development event, and remaining blocker

The run observed seven involuntary switches, zero voluntary switches, zero recorded CPU migrations, and maximum wall/CPU ratio 1.142. Per-block ranges remain wide; CPU frequency, shared-host contention, and instruction layout are uncontrolled. The full raw 432-block table and paired ranges are retained. No confidence interval or cross-host generalization is claimed.

An initial complete-kernel parity run passed, but the separate helper probe failed to compile because of an extra empty line between HIA function definitions. Minimal diagnostics isolated the formatting issue. The retained passing run uses the same numeric candidate with that research-probe formatting corrected and the same predetermined measurement protocol. The failed attempt is recorded, not counted as a successful benchmark.

The remaining performance gap is concrete. After this change, inspect main-loop SSA argument transfers, repeated header reads, internal-call marshaling, and checked scalar arithmetic separately. A future compiler optimization would need its own compiler qualification; a wider memory primitive would additionally require an explicit bounds/endianness contract. This package changes neither. Production admission also still requires whole-owner equivalence, target-host behavior, and task efficacy.

## Reproduce

Provide the intact preceding HIA package, pinned original Rust file, exact compiler, and native Rust toolchain. The output directory must not exist. GNU `cc`, `ld`, and `objdump` are used as research probe tools.

```sh
python investigate.py \
  --baseline-dir /absolute/path/to/qualified-hia-package \
  --compiler /absolute/path/to/stack-module-compiler \
  --rustc /absolute/path/to/rustc \
  --rust-subject /absolute/path/to/pinned/plasticity.rs \
  --output /absolute/path/to/new-performance-run
python analyze.py /absolute/path/to/new-performance-run
```

`generate_candidate.py` is the complete source transformation. The package's `candidate.hepta` is the exact qualified artifact; `SOURCE_CHANGE.patch` makes the two-function change reviewable. Compiled libraries and compiler binaries are reconstructible and are not included in the repository package.
