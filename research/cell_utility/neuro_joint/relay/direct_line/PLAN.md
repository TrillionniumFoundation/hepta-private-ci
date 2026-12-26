# Narrow link search with an exact monotonicity check

Use the 24 previously replayed public arms only. Lock code before fitting,
fitted model digests before target outcomes, and expose negative results.
C' is the [minimum of four tested row encodings](../direct_rows/PLAN.md)
summed over the seven non-root owners. Same 321 columns, binary labels,
penalty 4, owner assignment and scoring rules. No remote training rows to
the solver. The offline audit can inspect all rows independently.

## Method

Keep all local row counts and solve the prior proportional-ridge local
models. Encode each starting model and the root's row-weighted average.
Broadcast the latter as the initial point. All reconstructed model
coefficients and directions use binary32 values. Each owner computes its
normal-equation gradient contribution using exact integer arithmetic and
sends signed codes with per-group power-of-two scales that enclose all
coordinates, including zeros. Root computes the regularizer and its own
contribution exactly. Use the interval centers for the proposed direction.
Charge every scale, padding bit, header, repetition and terminal decision.

Broadcast the decoded search direction. Receive each owner's directional
derivative divided by two, curvature divided by two and local anchor
loss. Choose the scalar minimizing the reported quadratic and broadcast
that scalar. Owners independently reconstruct the rounded candidate,
recompute their squared error difference against the anchor exactly,
then send a conservative binary64 upper endpoint. Add the exact ridge
change at the root. Accept only if the summed upper endpoint is strictly
negative, otherwise keep the previous point. Broadcast the one-byte
choice to all seven owners and check the resulting models match exactly.

## Verification

The final model is the deterministic result of the already paid anchor,
direction, scalar and decision. Verify all transmitted gradients and
loss enclosures against each owner's true integers independently. Bound
the initial objective gap by the enclosed squared gradient norm divided
by four and, independently, by the nonnegative loss floor. Carry this
bound forward with the accepted upper loss change. Compare the resulting
gap and coefficient bounds against the centralized fit, and disclose the
looseness. Measure exact integer preparation and validation separately.
Assume honest owners with the same arithmetic and round order.

## Prespecified resource and comparison matrix

Run the maximum number of complete proposals allowed by C'. On each
proposal, start from the previous accepted point already shared by all
owners. No retransmission of that point is needed. For each proposal
recompute true gradient enclosures, even when the previous proposal was
rejected. Communicate each local count, then broadcast the sum, before
any proportional-penalty fit. Each vector uses nine signed 16-bit
exponents, one for 65 structural coefficients and one per 32 lexical
coefficients. Use a signed symmetric 8-bit or 4-bit payload, nearest
even, excluding the most negative code. Charge all quantization bytes.
Use binary32 for scalar steps, binary64 for line statistics and upward
loss bounds. Keep the actual previous binary32 model at each worker.

Cross initial local models and initial root broadcast at 8 or 4 bits,
paired gradients and directions at 8 or 4 bits, and identity or reported
diagonal preconditioning. A diagonal has the initialization bit width.
The primary is 8-bit throughout with diagonal preconditioning. Include
the 8-bit and 4-bit warm initializations without training, the previous
full precision averaged models, and central fits at penalty 4. No
training rows go to the proposing root except its own partition.
No changes informed by target accuracy. Time single-process serialized
CPU work with setup, search, gradient verification, audit and final
checks separately. Count retained state. Record all failed allocations,
rejected steps and observations, including configurations worse than the
baseline.

## Endpoints

Require every accepted step to reduce the true regularized training
objective strictly. Test whether each method beats full precision
averaging on task-weighted Brier in all panels and is within .001 of
central Brier in each. Include exact strict >.5 action changes, maximum
probability discrepancy, all 24 arms and the six primary pair mixtures.
Report failures and whether lower training objectives transfer to held-out
improvements. This is a reproducibility and cost experiment on already
exposed public targets. It does not test unidentified workers, privacy,
long-run incentives or remote-network speed.
