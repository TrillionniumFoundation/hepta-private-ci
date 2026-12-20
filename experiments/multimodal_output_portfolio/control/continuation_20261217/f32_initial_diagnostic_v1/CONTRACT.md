# Eight training roots: fixed F32 diagnostic v1

This is a new observational program. It does not rerun the failed F32 candidate, alter the accepted 677d checkpoint, perform inverse quantization, or make an adoption decision. ROOT is the only launcher. Preparation has not imported or executed the model, diagnostic source, or an AST.

## Frozen input and execution domain

The fourteen data files contain the complete existing 3,308,492-byte checkpoint, its original layout, pinned legacy model and codec source, the original 2,971-byte runtime lock, eight exact 4-by-768 encoder tensors, and a saved-data comparison table. The table contains only the eight old and failed-GHA root states and their provenance. It is not a learned target. The train order is P06_02, P09_01, P14_03, P08_25, P15_11, P16_02, P12_05, P22_105. All four input masks are one. No target media or development payload is admitted.

INPUT binds every data byte count, SHA256, computed Git identity, the new source identity and a specific execution profile. A computed Git identity is not, by itself, a claim that a standalone object was published; DATA_PREPARATION and the final delivery distinguish original repository objects, archive members and new derived objects.

The prepared PROCESS uses the original desktop venv Python entry, version 3.12.3, resolved executable 8,014,048 bytes / SHA256 665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a, and Torch 2.14.1+cpu. Normal read-only file_info has independently confirmed the venv executable bytes. The source verifies this profile. The old runtime lock is package/source provenance; it does not specify historical CPU, loaded BLAS, FP32 modes, or prove floating-point equivalence with another profile.

This specific PROCESS has a normal 60-second / 1-GiB / one-CPU group envelope. The source verifies the actual cgroup limits, affinity and niceness. These limits are part of this prepared desktop profile, not an additional permission requirement for the user's Colab. A future cloud process-limited profile is a distinct, explicitly reviewed profile; it cannot claim cgroup equivalence from RLIMITs.

## Exact operation schedule and prelude boundary

At execution the program loads the pinned modules, sets one Torch intra/inter-op thread and deterministic algorithms, and observes precision modes without changing them. It constructs the eight tensors by the same struct-unpack / torch.tensor / reshape route and masks with torch.ones. It performs the same two full checkpoint loads, freezes all parameter gradients, and checks the four full roundtrips before/after the diagnostic. It repeats the original initial-state shape and mask predicates.

For each root, the initial operation block enters torch.no_grad(), matching the original decorated build_tree_text_memory caller; the loader prelude remains in the default enabled grad mode. The program records in-root grad=false and checks restoration of the preceding mode. In the original modality order it calls exactly four F32 TF.linear operations, each immediately followed by torch.tanh and the original mask multiplication, then torch.cat. Successful completion therefore requires exactly 32 entered and returned affine calls, 32 entered and returned tanh calls, and eight complete roots. It records all 128 affine words, 128 tanh words, 128 concatenated words, all input/adapter weight/bias words and shape/stride/alignment metadata. It makes zero head, policy, feedback, advance, encoder, CE, initializer, autograd, or parameter-update calls.

The numerical input construction, two model loads, mask predicates, and initial operator order are reproduced. The original worker's media-codec admission prelude and full trees interleaved between successive roots are deliberately absent. Thus this is an isolated initial-operator diagnostic, not a claim to replay the entire old process's allocation history. A mismatch with a saved root remains an observation and does not automatically make the diagnostic incomplete or identify a backend cause.

## Environment observations

The report records the actual CPU capability getter, thread/determinism getters, global and local FP32 getters, matmul precision, MKLDNN availability state, Torch parallel runtime information, build information and selected environment variables. It also records the before/after process mappings of loaded libtorch, MKL/BLAS/OpenMP/oneDNN/libm/libc libraries, with the complete maps digest. Unavailable getters are explicit null/error observations. A mapping path is not a full binary hash; a statically linked BLAS may not appear separately. No available getter is presented as proof of the exact GEMV or tanh machine-code dispatch.

## Pure integer reference

For finite F32 words define the exact signed integer I such that the value is I times 2^-149. For each scalar affine compute N = sum(Iw * Ix) + Ib * 2^149 using arbitrary precision integers, and round N times 2^-298 once to binary32, round-to-nearest ties-to-even. There are exactly 98,304 integer products and 128 reference affines; the generic finite-input numerator bound is 564 bits. NaN/Inf inputs are rejected. Exact zero maps to positive zero because this integer representation loses the sign of an input negative zero; a nonzero underflow preserves its sign. Subnormal carry and overflow use the standard single-rounding rule. No DAZ or FTZ is applied.

This reference is not TF.linear or an old-BLAS emulator: it performs one rounding after an exact real dot, whereas a backend can round products, partial sums and bias addition differently. The report compares actual affine words to this reference without granting either environment equivalence or a new numerical acceptance gate.

## Limits, output, and failure

One process, no source-spawned child or network. A single shared 40-CPU / 50-wall work budget covers admission, module import, all operations and integer reference. CPU RLIMIT is 45/46 seconds; the publication alarm is 55 seconds from process start. Normal outer termination is 60 seconds. FSIZE is 4 MiB per file, NOFILE 64, CORE zero. RLIMIT_AS is observed, not relabelled as a group limit.

Success saves exactly 25 files, 24 manifest entries plus the manifest itself. The per-path cap sum is 4,560,012 bytes, below the explicit 8-MiB aggregate write gate. The complete checkpoint and all diagnostic arrays are included. Every write is create-only and read back; all fourteen admitted inputs are re-read at the end. No output claims production readiness, adoption, a completed training run, or a root cause. Exceptions and resource limits retain the available prefix; missing files, a failed normal terminal or a publication error must not be called complete.

The complete data bytes are prepared locally and pinned. The proposed remote data directory must first be materialized through a normal reviewed input path; this package has not staged or executed it. The current cloud private-input implementation gap is recorded separately, without reclassifying private data as public or embedding it into executable source.

## Retained pre-execution correction

ROOT's full static review found that prepared source a145136d8a6330d57b2663bc5c7119510fd915e0 omitted the original tree caller's no_grad context. Frozen parameter flags do not justify claiming the same operator context. That preimage and the exact three-location correction are preserved. No diagnostic source was staged or run before this correction; RNE arithmetic, data identities and the 32/32 schedule are unchanged.
