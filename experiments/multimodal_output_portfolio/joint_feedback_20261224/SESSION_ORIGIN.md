# Previously observed prefixes as calibration for a session

The frozen single-request source classifier has already been studied.
Test whether its residual loss reflects missing information shared within
a sensor session. All groups are development groups, with the same five
cross-fits and one full calibration as ORIGIN_GATE. Do not collect or
unseal any additional data. The new signal may depend on another request.
Do not use it when the system has no permission to keep a session state.

## Design

Replay each existing sequence in its stored order. Use one session per
held person, recording condition and camera. GRID has one stream per
person in each of dev and dev_more, each starting empty. The routing
benchmark assumes that the caller signals a clean restart when the
underlying recording configuration changes. Do not pass identifying
labels, names, corpus, condition, camera or filenames to the numerical
rule. Grouping does reveal session continuity and boundaries. Do not call
the stored order an observed production timeline. The two camera views
of an utterance cannot become one another's context. Never carry a target,
completed prediction, fee, hidden class or evaluator result forward.

At each step use only the three current initial measurements and the
preceding initial measurements within the same session. Let l(x) be
the previously specified equal-prior source logit. The primary rule
is expit of the rolling sum of the last 16 logits, including the current
one, individually clipped at +/-8 before summing. Use odds one with no
extra fitted threshold, round every weight to Q24 nearest, ties to even.
Report cold, short, and full history. Include the corresponding 1,
4 and 64 request windows, hard majority of the last 16, and a
leave-current-out 16 window that defaults to 1/2 when empty. Include a
stress test with a compulsory reset every 4 and every 16 requests. Require
prefix invariance. Summed log odds equal Bayesian log odds only for
correct likelihood ratios and conditional independence. The recordings
within a session need not satisfy those assumptions.

Keep the old and local delivery arms, three seeds, controls, causal
trading, purchase tables, and reference pricing clock from ORIGIN_GATE.
Value the mixed physical path, leaving text and budget unchanged.
No continuous side information or session tag to the coarse risk tree.
Report full rollouts including all first rows. Also report primary-policy
minus its better source endpoint after disabling exchange, and with the
same frozen optional menu. Check all original endpoint prices and the
unclipped posterior. Report exposure of both arms, including the error
in assigning the wrong expert at cold and full history. For descriptive
strata only, use lengths 1, 2..15 and 16+.

No net superiority unless the primary policy beats the better single
endpoint on each full development market, including a direct comparison
to constant unaided expert selection per environment as an informed
reference. This test cannot validate a production switch or the strategic
benefit of paying for an observation.
