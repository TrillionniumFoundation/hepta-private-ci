# Native selector affine compiler

This standalone crate compiles three stored F32 affine maps into the existing
projection, three selector heads, and three centers. It fits no targets and
runs no real model. Read PROOF.md for the exact real-arithmetic theorem,
floating-point limitations, and future qualification boundary.

The one CI owner verifies all frozen source pins, compiles with Rust 1.95.0,
runs three native unit groups, and runs three independent manufactured
Fraction/wire groups. It preserves complete child outputs and observed cost.
The control result is evidence only after the owner reports QUALIFIED.

KEEP copies original editable-buffer words. Complete checkpoint protection,
actual pooled inputs, inference finite gates, and evaluation are external
contracts, not functionality supplied by this crate.
