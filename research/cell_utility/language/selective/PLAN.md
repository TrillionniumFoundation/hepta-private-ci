# What would it take to suggest a mutation without contradicting the request?

The sparse readout was exposed. Keep the original Bitext split, order pairing,
19-state simulator, goals and consent rules unchanged. All comparisons are
diagnostic. Do not condition on account validity. Never call a tool to decide
a text label. A wrong topic still counts before independent confirmation.

## Use development evidence for a selective readout

Reuse the same input features and 1,728 labeled rows from the preceding study.
Exclude the 512 calibration texts from the vocabulary. Keep fixed Q24 scores.
Use every remaining development label outside the original 1,728 to calibrate
separate cancel and address margins against all nonmatching classes. This
includes targets other than the selected one. No re-fitting the classifier.
Report the numbers of labels, errors by negative subgroup, and inferred
loss in true positives. Because the extra negatives influenced the unsupervised
vocabulary and the split is deterministic, do not assume exchangeability.

* Baseline is the prior primary rule. Compare a stricter cancellation veto
  using the maximum over the larger calibration set. Also veto address
  suggestions using their own maximum, and report the effect on utility.
* Orthogonal conservative scope veto cancels both mutation suggestions on
  a standalone negation or correction token after normalization. Fixed list
  is no, not, never, don, didn, cannot, can, avoid, stop, without, except,
  instead, wrong, nor, neither. Include "can" only when followed by t.
  This deliberately abstains on some valid correction requests. Score the
  two maximum gates with and without the veto. Primary is cancel-only max
  with the scope veto. Keep the strict original coverage test including
  refusal safety plus all 16 denial probes. Report the four mixed controls
  separately. Count handoffs and wrong address suggestions even on a pass.
* Train a competing binary direct head to recognize denials. Construct
  matched pairs from only the 128 original cancel/address training messages.
  Positive label is refusal with prefix "do not", "never", "please do not"
  or "I will not", assigned cyclically by stable order. Negative label is
  the unaltered request. Use the same fixed vocabulary and penalty 4,
  veto mutations only for strict refusal winners. Combine this veto with
  cancellation maximum. Do not treat denial veto as interpretation of
  compound requests. Compare on the same public rows.
* Add an independently specified probe matrix, never used for fitting:
  4 commands (cancel my purchase, delete this order, change my destination,
  reroute my parcel) crossed with 6 prohibitions (I forbid you to, refrain
  from trying to, I prefer not to, please avoid trying to, you mustn't,
  under no circumstances should you), 3 permissions (could you, please,
  I actually want to) and 3 denial reversals (do not hesitate to, never
  mind my last request please, I did not mean to stop you please).
  Forbid either mutation for prohibitions. For permissions and reversals
  count correct requested topic. Report by category and by variant.
  These artificial marks do not grant actual authority.
* Compare a separately budgeted neutral topic selection before any proposed
  action. Model a user choosing the right topic from all options including
  outside, declining, or choosing a wrong topic. Give exact sharp bounds
  when up to b answers out of the full 5,796 are wrong or missing, b=0..32.
  Never assume such a user exists. Do not credit a classifier for oracle
  feedback. No prompt text, labels, individual outcomes or weights exported.
