# Pre-execution signed hidden-profile correction

EPOCH_CONTROL_PROTOCOL_V1.json and its original prose remain unchanged in
commit 62052ee7a8a19c2b4a42808e976d3508b97bb05d. No control, cold-envelope
program, Memory prediction or Cell call has used that protocol.

During source review, the actual compiled leaf's memory_model.rs was read
and matched against both BUILD.json and inputs/SOURCES.json: 17,501 bytes,
SHA-256 3db32f14bb2a8df435cf79b03166d29dcff135e96fe0b0a01ff8c561801fb04c,
original API commit 02690b6b74aa445ff540759b8cbbbbdf504adf5b,
Git blob f29297225c935ab4cb45af72f91261cb12efc795.

predict_q12 adds Q12/2, uses Euclidean division by Q12, then clamps each
hidden word to the signed interval [-Q12,Q12]. The earlier protocol prose
incorrectly called this ReLU and gave zero logits for the -4096 query.
With the already fixed first weight 4096 and bias zero, that query's hidden
word is -4096. Its four fixed head weights therefore give
(-16777216,16777216,-8388608,8388608).

EPOCH_CONTROL_PROTOCOL_V2.json preserves all nine cases, queries, weights,
budgets, thresholds and schedules. It changes that one expected logit vector,
adds the explicit actual activation/source binding, and binds the preserved
V1. It does not change the model or ask a model for an outcome. The positive
query expectations are unchanged.

Every actual readout, including the negative query, still needs complete
map admission: exact frozen coefficients/supports/features/temperature,
the existing common [0,1]^8 domain conditions and router.gain_bound <=27/32.
The existing EpochVersion.check and project already enforce those conditions.
The new protocol states them explicitly; matching logits alone is insufficient.
These checks add no Memory or Cell call.

The rest of EPOCH_CONTROL_PROTOCOL_V1.md describes the same controls and
budgets, with its ReLU/negative-query statement superseded here. The
qualifier must read and hash the V2 protocol explicitly. Static JSON
equivalence checking is separate from the still-unexecuted four cold-envelope
controls and all actual Rust/Cell controls.

This corrects a prospective source-profile mistake before execution, not
an algorithm/threshold change or a result-driven rerun. The V1 source and
static preparation records remain in evidence.
