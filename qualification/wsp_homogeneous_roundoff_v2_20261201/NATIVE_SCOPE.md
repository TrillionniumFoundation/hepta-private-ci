# Public Float v2: installed Rust profile only

Status: DRAFT. This module has no active workflow. The entry refuses DRAFT status before starting any compiler or test command.

## What changes

This is a new public qualification identity for the unchanged homogeneous roundoff crate. The seven Rust sources, three exact tests, crate manifest, lockfile and three exact-library dependency files remain the bytes reviewed at d9a8dcd6394ffe0ea2e5697a24162d164295ec6d. The only executable change is the Python owner/entry in this new directory. It reads the original core from the original repository-relative directory, so there is one authoritative copy of each mathematical source.

The compiler/setup profile changes from an attempted rustup installation of Rust 1.95.0 to the already observed direct Rust 1.100.0 driver. No installer, rustup shim, toolchain lookup, Cargo process, alternate path or fallback is called. Compiler observation and all build/test/archive work remain inside the original cumulative 200 CPU-second / 420 wall-second observed budget.

This does not qualify Runtime Rust 1.95, an ABI, a production service, a checkpoint or a model. It does not change the former execution's result.

## Previous execution remains failed

The unique v1 run 46651456523 / job 142656462708 at source 2ca16cf633f8de664ec6cbba051cdf591c605aaf ended in official FAILURE. Its sole started command was the Rust 1.95.0 installer; that command returned 1. Build commands = 0, controls = 0/3, test ELF = null. The retained envelope reports 5.749245303 cumulative CPU seconds and 5.98526773 wall seconds at its observation point. Its underlying installer reason is UNOBSERVED because redirected setup stdout/stderr were not safely exported. Cleanup and later upload/exit cost have the stated UNKNOWN scope.

The original 2322-byte ZIP, its 2166-byte envelope, full 15762-byte job log and complete public receipt chain are retained at a604607e19bc54123db36d857ef616d83fa167ef / qualification/wsp_homogeneous_roundoff_20261201/evidence/run_46651456523. No old execution branch is updated, no failed command is resumed, and no old outcome is changed to PASS. This new DRAFT has no execution to date.

## Compiler identity and its limits

The literal direct rustc path is the prior observed official-run path recorded in COMPILER_SOURCE_EVIDENCE.original.json. Before any compiler invocation, the entry reads the whole regular ELF and requires 647568 bytes / SHA256 5073422953727c9427a76b7fce03aa9404da46315e5a1e4965389512a41e8db0. Its complete verbose stdout must be 198 bytes / be69adad9137eaa0bdac1dd07e2fe286b1831fc8bad193ea27806ca0c7c8e7c6: release 1.100.0, compiler commit 0ef1bc386059596dada8fb65b50425aab2ea637a, x86_64-unknown-linux-gnu, LLVM 23.1.5.

The two crates are standard-library-only. The entry invokes the admitted rustc directly to compile the exact dependency as an rlib without cfg(test), then the unchanged roundoff crate as one --test executable with a single explicit --extern path. The dependency's old controls/reference modules are behind cfg(test) and are not compiled into that rlib. No Cargo executable is required or invoked. Original Cargo manifests and lockfile remain authenticated source metadata; this is not represented as a Cargo build.

Both commands explicitly use edition 2024, the x86_64-unknown-linux-gnu target, opt-level 3, codegen-units 1, lto off, debug assertions off, overflow checks off, debuginfo 0 and panic unwind. These are a declared new direct-rustc profile, not a claim of identical compiler invocation or binary identity to an unperformed v1 build. The child environment passes only PATH, HOME, LANG and LC_ALL; no inherited RUSTFLAGS, compiler wrappers or credentials. The exact dependency archive and final test ELF are both retained in full. The original rustc driver and produced dependency archive are rechecked after controls.

The official image source at actions/runner-images b5fe94923bb682f9054a06b78ec6cc91340aaf8d documents image 20261122.23.1, Rust/Cargo 1.100.0 and the stable installation layout. The future ubuntu-24.04 label alone is not an immutable physical image. The actual whole rustc/file/version gates remain mandatory; changed/missing files fail closed before compilation.

The rustc driver pin and verbose version are not a proof of the entire dynamic compiler-library, linker or operating-system closure. That flag remains false. All resulting ELF bytes and complete compiler output must be retained and read back before any claim of these particular public controls. Prior coupled-guard success is evidence of the installed command identity only; its controls are not repeated or counted as this study.

## Fixed source and test work

Exactly 13 executable/dependency files are admitted: nine original crate files, this new entry, and the three original exact-library files. The seven Rust files and all test inputs/assertions/census are unchanged. The old exact library is compiled as a dependency only; no old Compiler, reference-policy enumeration or dependency tests are invoked.

There are two direct compile commands (one dependency rlib, one root --test ELF), sharing one cumulative build allowance, and then one process for each complete test name with --exact, --nocapture and --test-threads=1. There is no discovery execution, retry, altered test filter or added case. The parser and fixed count table are unchanged.

The original planned totals remain: 26 returned native words (22 binary operations plus 4 ReLU word selections), including two expected nonfinite return words; 10 completed circuit points; 4 failed circuit prefixes; 10 completed DAG certificates; 6 failed DAG prefixes; 28 exact reference action attempts. Two additional zero-budget Work objects each retain their first refused node attempt. Source Work units are not CPU time.

## Numerical scope

The public controls exercise actual declared FP32/FP64 operations and exact dyadic bounds. The source records returned words before finite/admission checks, preserves signed-zero/subnormal cases, tests a max implementation with an overflowing subtraction, and refuses ties/near ties when the strict error-gap gate is not met. The supplied finite nonnegative DAG must bind every legal action to the same exact reference Qstar before any policy statement. Row sums need not be one.

The machine layer checks the actual local exact residual against u*abs(t)+eta. It is not an independent complete integer-RNE oracle for every word and is not a whole IEEE-domain proof. It supports the stated pointwise error certificate. It does not authenticate externally supplied learned scores as Qstar, estimate model uncertainty, prove old H49/ordered-F64 parity, demonstrate Hepta NDU improvement, or qualify trading outcomes.

## Execution and resource boundary

No installation stage exists in v2. The one rustc version observation has 5 CPU / 10 wall seconds; dependency plus root-test compilation together have 90 CPU / 180 wall; each of the three controls has 10 CPU / 20 wall. Each command is further restricted by the remaining total budget. Commands inherit 2 GiB address space and 128 MiB single-file limits. The retained artifact limit is 16 MiB; dependency rlib and test ELF are each limited to 8 MiB, and their combined payload still must fit the same 16 MiB total with sources/logs.

The owner observes cumulative process CPU plus waited-child CPU and monotonic wall through source admission, compiler observations, compilation, controls, source/compiler rechecks, member hashes, ZIP compression and a complete ZIP read/SHA. The final acceptance gate occurs after those archive costs. A late over-budget condition preserves the original RESULT and ZIP and returns nonzero. Phase cost rows are nested and are not added again to the cumulative total.

This is not an instantaneous whole-descendant quota or P_ALL cleanup certificate. A command exception or failed compiler/build command has UNKNOWN descendant/writer scope; the owner does not traverse that possibly live tree. Only its small envelope is eligible for the existing failure route. A returned known native leaf can retain its full printed failure prefix. The final receipt-write/stdout/upload/job-exit tail is UNKNOWN rather than zero. Official job success and an independent whole ZIP/CRC/member readback remain necessary even after internal controls_complete=true.

## Public evidence and activation

All inputs are fixed public fixtures, source bytes and official compiler metadata. No private model, user credential, host data, H array, fresh-world draw, provider experiment, gradient or training call is admitted. The workflow template is inert in this directory; activation requires a separately reviewed metadata freeze and unique execution branch, exact repository, run_number=1 and run_attempt=1. The DRAFT does not itself authorize execution.

The old root/literature reviews of mathematical bytes retain their exact scope. They do not automatically review this changed compiler envelope. This document and its source delta are offered for a new narrow review before any activation.
