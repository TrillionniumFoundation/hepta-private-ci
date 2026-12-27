# Direct HIA readout update

Before executing the kernel, declare its narrow target. Move the actual
online solve for the 19-state coverage learner into native HIA. Require
equality to both Python exact rational rounding and the published B model.
The previous HIA study only checked residuals. Restrict to one-hot slots,
fixed zero intercept, one-hot targets, nonnegative per-coordinate prior
in Q24 units up to one, 32-bit unsigned counts and strictly positive
32-bit unsigned integer ridge. Aim for variable slot count 1–64 and 2–16
actions. Calculate every output with round-to-nearest ties-to-even.
No softmax, teacher action authorization, label selection, feature learning,
new holdout, reward or deployment. No claim of faster full training.

Implement in hia-asm.v1 with the pinned compiler and no arithmetic fallback.
Test the 19 original feedback prefixes, cold initialization, removal of each
record, agreement with Rust on all slot vectors, extreme magnitudes,
halfway rounding, conflicting labels, generated dense count tables, truncated
or extra input bytes, too-short output, bad shape and invalid prior in the
last coordinate. Refusals must leave caller output unchanged. Check input,
scratch and output guards. The caller owns version consistency, withdrawal
lineage and independent pass or fail decisions. Report native call cost
separately from compilation, serialization, validation and Python host time.
