# Private fixture: lossless DWARF compression candidate

## Current evidence and decision

The first private fixture preserved the production request and response types and child handlers, but its ordinary debug ELF remained 261,517,312 bytes. Its five-pair product test timed out twice at 60 seconds. The response-only serializer candidate reduced the ELF to 260,780,904 bytes; its three response byte/typed compatibility checks passed, but the five-pair test still timed out twice at 60.004 seconds. Both default-profile failures are retained. The response-only serializer is therefore removed from this candidate.

Candidate v3 starts from the exact formatted v1 files. Its shared child handler, integration tests and private main are byte-identical to v1. Relative to that v1 snapshot, only three paths change: `Cargo.toml`, `BUILD.bazel`, and a new `build.rs`. The patch is `FIXTURE_DWARF_COMPRESSION_V3.patch` (SHA256 `5fa6b1a5f761a78c7f3eb17672d3be3247e1c62074427b0ebffbceb155791f78`).

This is a draft normal-build change. No compressed fixture build or corresponding performance test has yet executed.

## Normal build wiring

Cargo explicitly registers `build.rs`. On Linux, that script emits only:

```text
cargo:rustc-link-arg-bin=hepta-supervisor-paired-fixture=-Wl,--compress-debug-sections=zlib
```

The Cargo instruction scopes the linker argument to that one named binary. It does not supply package-wide `rustc-link-arg`, change `RUSTFLAGS`, alter optimization/debug levels, set a different Cargo profile, or change features. Every production binary retains its ordinary link behavior. The Cargo build script has no dependencies and runs no subprocesses.

Bazel disables this newly introduced Cargo-only build script for the crate and supplies the equivalent `-Clink-arg=-Wl,--compress-debug-sections=zlib` through the existing `binary_rustc_flags_extra` map for this one fixture and Linux constraint. That explicit map avoids relying on build-script flag propagation to sibling targets. Other platforms receive no compression flag and are not represented as qualified by the Linux evidence.

The production release hasher still hashes every byte of the actual executable. Registration, installation, allow-release, lease, restart, adoption, crash-isolation checks, five-pair population, existing nextest serialization and original 60-second watchdog remain unchanged. The candidate does not strip, split out, omit, or cache debugging data.

## Actual local toolchain observation

The retained v1 ELF's `.comment` records Rust 1.96.0 and `LLD 22.1.2` with LLVM commit `1cb4e3833c1919c2e6fb579a23ac0e2b22587b7e`. The same installed Rust toolchain's real linker `--version` reports that exact version and commit, followed by the presentation suffix `(compatible with GNU linkers)`. Its actual `--help` advertises `--compress-debug-sections=[none,zlib,zstd]`.

All compiler/linker metadata commands exited zero. The first metadata checker retained an assertion failure because it compared the complete command display string with the ELF comment without removing that one presentation suffix. `dwarf_capability_v1/RESULTS.json` preserves the failure; `CAPABILITY_INTERPRETATION_V1.json` verifies the exact remaining version and commit from those same retained strings. No compiler or linker command was rerun to reinterpret that display difference. This proves option advertisement, not successful compression of this fixture; the latter remains a required build gate.

## Required byte comparison

The uncompressed comparison must use the exact same object and library inputs as the compressed link, rather than compare separately recompiled sources whose compiler disambiguators or build-script metadata could differ. During an isolated qualification build, an external audit-only linker capture may record the real linker argv, input paths/hashes and environment, delegate the ordinary invocation unchanged, and link a separate uncompressed reference before temporary inputs disappear. The only reference changes are output path and `--compress-debug-sections=none`. That reference is never installed as the tested release. This capture is not part of the committed source and is not required for normal `just test` reproduction.

The comparator must retain full original and candidate ELF SHA256, sizes, header/section tables and per-section hashes, then enforce:

1. Same ELF class, endianness, machine, ABI, type, entry point and executable program-header semantics.
2. Identical section-name population; no missing `.debug*` section, symbol table or string table.
3. Every executable/machine-code and every `SHF_ALLOC` section has identical actual bytes and meaningful attributes. `.debug_gdb_scripts`, which is allocated in the actual binary, is included in this strict gate.
4. Every compressed candidate section is a non-allocated DWARF section using ELF `SHF_COMPRESSED` and zlib. Its compression header is valid; the decoder consumes the complete stream without trailing data and yields the declared length/alignment.
5. The independently decompressed bytes of each candidate debug section exactly equal the corresponding uncompressed reference section. Uncompressed debug sections are compared directly. Compression may leave a small section uncompressed if compression would grow it.
6. Every other retained non-debug section is compared and any difference is explicitly reported. Section table file offsets and compressed-file bookkeeping are recorded separately from section contents.
7. At least one genuine DWARF section, including `.debug_info`, is compressed. All input files are pinned and verified again after inspection.

An automatic GNU build-ID note may depend on linked contents. The initial all-ALLOC gate includes that note. If the exact same-object comparison changes only the automatically generated build ID, the checker must retain that failure and classify its precise bytes; it must not silently ignore the note, force a matching build ID, strip it, or call all allocated bytes unchanged. Any narrower identity statement requires an explicit reviewed interpretation of the observed pair. No such difference has yet been observed for this candidate.

## Build and execution gates

Apply the seven exact candidate files only in the already isolated native task repository, retaining v1 and v2 source/binaries/failures. Run actual `just fmt`, check source diff and Cargo.lock identity, and run the normal `just bazel-lock-update` recipe plus metadata/target inspection. A lock change unrelated to the new fixture/build-script inputs is retained for review, not silently submitted.

Build in the original default profile with original features and debugging level. Retain compile/link invocations, original and compressed sizes/hashes, and the same-object comparison. Do not use an optimized/debug-zero profile, global linker flags, a hand-patched executable, a longer timeout, or a changed security assertion to satisfy the gate.

Once the byte comparison is acceptable and the other scientific workload has released the timing slot, run the original three affected tests through `just test` under the original 2 CPU / 8 GiB / nice 15 envelope, the existing serial nextest group for the product tests, and the unchanged 60-second/retry policy. Full source and ELF pins go into the receipt. No entire-49-package rerun is requested. A successful small/closed-probe test does not close the five-pair timeout.

## Primary references

- Cargo build script target-scoped link arguments: <https://doc.rust-lang.org/cargo/reference/build-scripts.html#rustc-link-arg-bin>.
- GNU ld ELF DWARF compression and `SHF_COMPRESSED`: <https://sourceware.org/binutils/docs/ld/Options.html>.
- LLVM LLD's compression options and build-ID semantics: <https://github.com/llvm/llvm-project/blob/main/lld/docs/ld.lld.1>.

These describe the mechanism. The actual installed tool's retained output and future same-object binary comparison establish the local evidence; documentation alone is not execution qualification.
