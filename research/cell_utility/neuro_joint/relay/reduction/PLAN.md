# Reconstruct the dense comparator as a communication circuit

Keep the [original corpus and feature split](../PLAN.md), previously
exposed SGD train and test only, original B fitting subset and three
seeds. The reference is the B-trained dense 1,634-scalar tanh model.
Eight virtual endpoints own their 40 strided inputs and their 40 by 5
first-layer weights. Endpoint 0 also owns labels, both biases, output
bias and upper layers. Prove algebraic equivalence to the centralized
dense reference in real arithmetic. This construction imposes the
communication pattern and uses backpropagation. It cannot show
spontaneous specialization or privacy.

## Training and lock

Use point-to-point little-endian float32 serialization, in-memory only.
Batch 512 as before. A three-round tree with strides 1, 2 and 4 adds
five-dimensional vectors for each example. Root 0 supplies its own
local term and bias. Backpropagate by sending the five derivatives
down the same tree in reverse. Compare a float64 implementation of
the decomposition against centralized forward and backward on synthetic
data. Refit on B in float32 with identical initial weights, batch order,
loss, Adam and epoch count as the old dense triplet. Compare forward
and gradients on identical initial batches, and after training against
centralized evaluation at the new weights. No dynamic topology, gradient
compression or adaptation on test. Account for data ingestion if inputs
are originally centralized, final output if needed elsewhere and one-time
model and metadata costs. Distinguish physical payload, rounds and
maximum root load from a single-machine timing comparison.

For a separate deployment study use the original frozen dense weights.
Compare float32 tree and one-round star to the centralized predictions.
For the star, examine 4, 8, 12 and 16-bit signed codes per remote
coordinate with symmetric quantization, clipping and nearest ties to
even. Use each sender's absolute-coordinate 99.9th percentile by linear
interpolation on B as its bounds, replacing any zero bound by one.
Report clipping counts and bit-pack actual row-wise messages with an
independent whole-byte boundary per sender and row. No quantization on
root's local contribution. Compare errors to a deterministic Lipschitz
upper bound with clipping. Separately drop each endpoint without
retraining by setting its term to zero before the unquantized sum.
For nonroot subtree outages also report the impact of losing descendants.
Root loss of the aggregator itself means no service. The zero-fill
counterfactuals are diagnostics only. Deployment would reject missing
required inputs. Do not use them to retune the architecture.

## Exposed test comparisons

After committing the program, calibration and training locks, score
the 4,201 test dialogues. Reuse per-dialogue Brier and hit, step
balanced accuracy, halves, and 4,000 paired bootstrap replicates seeded
2412860, averaging losses over seeds within a dialogue. Report paired
differences to centralized dense, original numeric ring and original
transferred ring. Record max and mean absolute probability drift for
each representation at identical weights. Include observed float32
training drift separately.

The main compressed candidate is the eight-bit star. Require no more
than 35 data bytes per example after setup, upper 95% endpoint of
Brier increase versus dense below .0005, and Brier improvement of
at least .001 over each original ring with upper endpoint below zero.
Require no more than 140 B in each direction for tree retraining,
maximum absolute probability drift below 1e-5 at fixed weights on the
uncompressed tree, and upper 95% endpoint of Brier increase versus
original dense below .001 for the independently retrained tree.
Report all failures. Quantization and transport can expose feature
information, with no secure aggregation or private deployment here.
