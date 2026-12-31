# Native finite cash G+ reference

This package computes a finite cash-invariant G+ backup on a strictly admitted full-support domain. It leaves the existing strictly contractive implicit Rust profile unchanged.

## Components

- cash_gplus_native.c: native binary64 interval producer and complete JSONL operation trace.
- exact_saved.py: exact-dyadic saved checks, independent pairwise variance and squared final bounds; no producer import or new square roots.
- read_native_saved.py: whole saved-trace verification and eight mutations.
- make_inputs.py: fixed input constructor. INPUT.txt and CASES.json already exist; do not overwrite them.
- RUN_STAGE.py: separate fixed compile/native/reader processes with full original logs.
- THEORY_ZH.md: model, full-support condition, fees, translation and scope.

The 44 inputs contain 29 accepted cases and 15 admission rejections. R14 is mathematically in the strict support domain but conservatively unresolved by the outward guard. Unproved support is never replaced by an unchecked signed-risk value.

## Reproduction

Use a fresh output prefix outside source. Invoke RUN_STAGE.py with Python -E -s -S -B. Run compile; run native with --parent pointing to the completed compile directory; run reader with --parent pointing to the completed native directory. Every stage verifies the source manifest and complete same-source parent identity before creating its output.

The compiler command is fixed to /usr/bin/gcc, C11, -O2, -fno-fast-math, -ffp-contract=off, -frounding-math, -Wall, -Wextra, -Werror and POSIX declarations. Changes require a separate recorded execution identity.

Stage wall limits: 60/60/135 seconds; CPU hard: 50/50/125 seconds; AS: 768/256/768 MiB; FSIZE: 16 MiB; NOFILE: 64; one allowed CPU; nice 15. Timeout terminates the process group and retains logs. Reader creates its own saved_reader directory.

A passing actual supports the fixed saved-value enclosures on its recorded platform. It does not establish HIA execution, a complete model, natural generation quality, or gradient correctness.
