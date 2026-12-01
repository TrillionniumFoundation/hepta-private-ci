# Confidence gauge: exact comparison versus binary64 implementation

This profile is an explicit control extension. It retains the old B49 head as a confidence reference and introduces the already fixed new B49 head. The old 4324 network words plus 49 extra reference/new-head words give a conceptual 4373-word/five-head implementation. The existing native four-head checkpoint schema does not accept it. No new model fit, sampling, hidden-layer forward or head-matrix forward is involved in this corpus replay.

Let the stored old terminal pair be (-s_o C_o,+s_o C_o) and the new pair (-s_n C_n,+s_n C_n), where both C values are finite and nonnegative. They are computed from the actual score words; antisymmetry is checked, including zero cases. Put d=C_n-C_o.

For each nonterminal score a in {STOP,WAIT,READ,REPAIR}, set q'_a=q_a+d. Its difference from the highest terminal score is

    q'_a-C_n = q_a-C_o.

Differences between all nonterminal scores are unchanged. Consequently exact arithmetic preserves every old selected nonterminal and its first-index ties against the winning terminal. In particular adding d to STOP is required: leaving STOP at zero would invalidate the assertion when either confidence is zero. When the old action is a submitted terminal, its score is strictly greater than every earlier-index nonterminal, so the new action is the first-index winner of the new terminal pair. If C_n=0 this is terminal4, and a change from an old correct terminal5 could be harmful.

The old fixed desired-policy control chooses anew among [STOP,terminal0,terminal1] for old terminal actions. The gauge instead preserves old STOP; and when an old submitted terminal sees C_n=0, gauge selects4 while that control may select STOP0. Thus their action equality is checked outside these explicit degeneracies, and any full equality is an observed corpus property, not assumed globally.

For nonnegative branch weights, retaining every old continuation and STOP action and changing terminal payoff only upward implies V_new>=V_old at every state by reverse induction on the acyclic time index. Exact row normalization is unnecessary for this raw represented-law statement. The proof is conditional on terminal direction safety. This B49 candidate has finite-domain sign constraints, not an all-model direction theorem.

The normalized-model comparison is separate. The frozen native interval kernel uses the exactly row-normalized stored transition/confusion model and coupled policy differences. Its source, binary and physical input are pinned, every selected action is checked, and KEEP must return zero coupled differences. No claim about market calibration or unknown future observations follows.

The binary64 program uses d_hat=RN(C_n-C_o), then RN(q_a+d_hat) for each of the four nonterminals. These two roundings do not preserve a common exact translation of ordering. Actual selected actions, both stages' rounding and complete values are checked independently. An observed F64 mismatch must remain a failure of this implementation; no additional variant or fallback is introduced after inspection.

Raw value replay uses the original per-branch expression sum p*(V_child-fee). The four fixed arms are KEEP, the already captured B_ONLY, exact gauge comparison and this one F64 program. The old128 corpus has already been disclosed. Exact gauge may recover the previously evaluated ideal policy, which would be an executable score representation of an existing control rather than an independent quality replication.
