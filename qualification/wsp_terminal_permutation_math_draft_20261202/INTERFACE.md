# Terminal permutation math module integration

Status: source draft only; no compilation, tests, model forward or private cohort execution has been performed by this module's author.

The module is designed against exact existing native08 math interfaces, also confirmed unchanged in the f4 owner source:
- policy_interval.rs SHA256 2d49279284e69eb67c86101ca5ab6c43425c51950bb4238ea275a80f4a44a42f.
- policy_normalized.rs SHA256 985ae8e05be9b7af14e609528bbd9b5fb11c5ed051a9fb0ef506f3e1cf88ae8d.
- policy.rs SHA256 8dfc8ee520d60ac5ab169d219c6e8994f2012d8dab4a7ac6b5a21b4fe4d9557f.

## Required call boundary

Only the admitted new normalized structural profile may call permute_terminal_scores. Its input scores are the unchanged native baseline six words, mask is the internally generated legal mask, and the lazy closure must invoke NormalizedLaw::endpoint on the same State and actual before.bank[7]. There is no caller-supplied band, score, graph or PASS interface.

The Decision has private fields and read-only copy getters. The operator uses the existing b49::chosen first-index/strict-greater decoder. It never performs arithmetic on scores; the only change is exact f64 word exchange at indices4/5. Numeric equality includes signed-zero pairs. STOP/continuation and equal-terminal cases return without an endpoint call.

The module already computes baseline and candidate actions. Reuse them in the new profile or explicitly account for redundant argmax work; do not alter the old Network/Gauge operation order merely for this optimization. Keep existing profiles outside the new proof type.

## Closed Delta proof in policy::compare

For terminal actions0/4/5 use NonNegativeDeltaBand::from_decision. An unchanged terminal has exact Delta0. A changed terminal requires the certified opposite direction; compute P-.5 or .5-P before scaling by4. This preserves a strictly positive local lower bound even at adjacent F64 half thresholds. STOP cannot change.

For a continuation node independently require that old and new actions are identical and in1..3. Use the same owned normalized edge list and exact same fee word on both policies. Their fees cancel in Delta. Fold a zero witness with child.weighted(edge.mass) and add. A continuation Decision cannot itself manufacture an immediate zero through from_decision.

The type has no general Band constructor. Its private intersection with[0,+infinity) is used only after certified local positivity, nonnegative product or nonnegative sum. This is why a -MIN_SUBNORMAL lower endpoint caused by directed rounding of a zero product can be tightened soundly. It is not an unrestricted sign clamp.

Then intersect_independent with the independent candidate-minus-baseline enclosure for the same exact law/value. Validate that Band and reject an empty intersection or negative contradiction. A loss of strict positive lower margin during propagation is allowed; NI and the strict mean/net gain threshold remain separate claims.

## Cost and coverage

The closure is called zero or once in each successful Decision; policy_gate_calls records that actual successful policy invocation. Callback errors return Err and must not be published as successful zero-call rows. The controller's failed-attempt cost/receipt remains separate.

The policy gate and verifier endpoint are independent physical invocations in this implementation plan. The verifier calls one endpoint per fully enumerated decision State. Neither count is a neural-head count or an independently priced NDU overhead. Validation/DP costs and production policy cost remain separate.

The operator proof does not authenticate the physical model, causal history, full positive-support DAG, zero-support behavior, checkpoint bytes, owner effects or compiled floating environment. Those are mandatory caller/profile obligations, to be reviewed independently.

## Synthetic controls

The sibling test file exercises early-index ties, equal terminal scores, signed zeros, both certified directions, uncertain/correct KEEP, invalid score/mask/band input, callback failure, adjacent-half cancellation, continuation-zero rejection, zero/subnormal products and inconsistent independent intervals. A5832-case finite score/mask/direction grid uses an independent max-then-first-index decoder.

These are source-level controls. Their written presence is not a test PASS; runtime compilation/qualification must report actual results and exact final source hashes after formatting.
