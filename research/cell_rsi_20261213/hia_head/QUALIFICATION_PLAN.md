# CellHead numeric-core qualification plan draft

This document is for root review before final qualification. No native head run, result, or speedup is claimed. A concrete deterministic corpus manifest/count will be frozen before qualification.

## Independent references

1. Preserve the exact original Rust `cell_head.rs` source and whole-file SHA-256. Extract the numeric `evaluate` row loop and output range/uncertainty/abstain logic without changing its i128 arithmetic. A clearly labeled frame adapter supplies validated arrays. It is an original numeric-core oracle, not the complete CellHead owner.
2. Independently implement Python arbitrary-integer reference `S=b*Q+sum(x*w)` and explicit signed truncation using `abs(S)//Q` with sign. Do not use the HIA quotient/remainder algorithm in this oracle.
3. Compare complete status/output frames across native HIA, native Rust numeric oracle, and Python reference. Bind source, compiler, object, corpus and runtime identities. Preserve failures and raw input/output records or deterministic bounded chunks.

## Required corpus families

- Widths including 1, 2, 3, 7, 64, 511, 512, 513, 1023, 1024, 2048, and 4096; action counts including 1, 2, 7, and 16.
- Zero, signed unit, Q-scaled and maximal magnitude values; dense, sparse and mixed-sign rows; all action/value/uncertainty row positions.
- Max-width/action shape with maximal products. Same-sign rows must reject output range, while long positive prefixes followed by cancellation must succeed when the final score is in range. Include prefixes exceeding both signed-i64 limits.
- Negative products with nonzero remainder, exact multiples of Q, aggregate remainder carries, signed cancellation around S=-Q-1, -Q, -Q+1, -1, 0, 1, Q-1, Q, Q+1.
- Single final truncation versus incorrectly truncating each product; truncation toward zero versus floor or nearest-even rounding. The chosen Euclidean representation is not the only exact representation: a correctly normalized signed-remainder scheme can also be equivalent.
- Output boundary numerators around +/-8Q*Q with signed residuals, to check validation after truncation; negative, zero and maximal valid uncertainty.
- Strict abstention boundaries: uncertainty below, equal to and above threshold, including threshold 0 and 8Q. Equality must not abstain.
- Full malformed-frame and parameter-domain controls: lengths, version, all reserved words, D/K endpoints and outliers, signed extreme bit patterns, invalid threshold, invalid first/middle/last feature/weight/bias.
- Failure atomicity: sentinel output slots and abstain word, failures in first/middle/final rows, late negative uncertainty, invalid late input after otherwise acceptable rows. Compare the entire unchanged frame on status 1 or 2.
- Seeded bounded randomized cases with reproducible seeds, including near-zero net sums built from large cancelling pairs and independent signed fractional residues. Any random generation that accidentally yields an out-of-range result is retained as a numeric rejection case, never discarded to improve pass rates.

## Explicit wrong formulas, not generic algorithm labels

The concrete corpus will discriminate these specified mutants: (1) `b + sum(trunc(p/Q))`; (2) final floor division; (3) final nearest-even rounding; (4) wrapping each i64 accumulator addition; (5) `uncertainty >= threshold`; (6) checking `|S| <= 8Q*Q` before truncation. Any further mutant must state its exact wrong formula. No claim that every signed-remainder algorithm is wrong is permitted.

Overflow cancellation and wrapping need different witnesses. A positive prefix can overflow i64 and later cancel to an accepted score, distinguishing an invalid checked-i64 accumulator. Pure modular wrapping can nevertheless recover a small final sum after cancellation. Therefore its false-accept witness must also include an out-of-range true sum such as 1024 maximal positive products (`S=2^64`), which wraps to zero. Tests will claim only discrimination of those concrete formulas.

## Build and execution

Use actual pinned HIA native compilation and the existing owned-buffer descriptor ABI; link only the numeric probe for research. Compile the independent Rust numeric oracle and run both native libraries on identical frames. No invalid foreign pointers are supplied. All failure/corpus checks complete before any performance claim.

If performance assessment is needed after correctness qualification, freeze a separate bounded protocol for fixed widths/actions and accepted/rejected paths. Use interleaved native-call blocks with identical inputs and explicit timing scope, host scheduling noise, two-pass cost, source size and stack footprint. The reuse of unrolled IO is not evidence that the complete head is faster than Rust or a prior head implementation.

## Admission boundaries

The full declared shape/domain is retained. No shrink to width 64 or smaller magnitude is permitted to hide i64 accumulation errors. No owner, generation, digest, model membership, learned efficacy, whole-cell, serving-adoption, or RSI claim follows from numeric parity. No compiler mutation and no production/src edits occur in this work package.
