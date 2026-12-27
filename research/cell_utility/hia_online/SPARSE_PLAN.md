# Sparse HIA check for the two-class previous-response head

Keep the [context experiment](../transfer_domain/methods/context/PLAN.md) separate.
Test the 3,648-feature interaction head, regardless of its accuracy. Inputs are
only previous visible public dialogue events. Output is a pair of integer
scores, with ties rejected. No execution, capture, raw message publication,
or activation. The HIA boundary does not grant model or source identity.

Use the pinned compiled HIA backend and the same independent worker as the
previous support test. Encode the two 3,649-coefficient Q24 columns, followed
by sparse fixed-width (index,value) pairs. End each row with its constant
coordinate. Validate dimensions, weight and value ranges, strictly increasing
indices, row width, bias value, row count, final extent and output reservation
before any output. Reject malformed trailing data without emitting a partial
result. Prove multiplication and accumulation fit. Include signed cases,
maximum width and integer truncation close to zero. Keep the input immutable.
The caller provides disjoint stable storage through the check and execution.

Compare every logit to independent CSR integer multiplication followed by
division toward zero. Also check a fixed subset against dense integer arrays.
Compare decisions to the frozen floating feature scores and account for
rounding by a nearest-competitor bound. Report ties, changes, protected and
withheld separately. Test all previously exposed development and test prefixes.
Require zero raw integer mismatches and zero protected changes. Keep
any unprotected errors visible. Count bytes including weights and report
packet input construction, HIA call and CSR separately, without claiming any
training acceleration or equivalent wall-clock service quality.
