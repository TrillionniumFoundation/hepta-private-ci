# Source identity of the R19 numeric kernel

The original branch `a2356bcba310` contains the exact historical source and
receipts. In this integration, `main.rs` and `development01/executed_main.rs`
are formatted for the present repository. The receipts were not rewritten.

- `main.rs.txt` is the original byte stream for `main.rs`.
- `development01/executed_main.rs.txt` is the original byte stream for
  `development01/executed_main.rs`.

Use the `.rs.txt` copies or the original Git commit when verifying recorded
source hashes. Build `main.rs` afresh to run the numeric probe. Neither old
executables nor historical scientific acceptance are part of that check.

The standalone closed-form probe only needs the Rust source and Python's
standard library. For the broader SciPy comparison, use the exact historical
model inputs recorded in `BASELINE_INPUTS.json`. These inputs are present in the
pinned Git commit even when they are absent from the main checkout.
