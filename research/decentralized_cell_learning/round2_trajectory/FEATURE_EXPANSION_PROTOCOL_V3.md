# Local feature expansion and exact unaffected-domain preservation: V3

Declared after V2's three retained NoUpdate results, before constructing or
scoring V3 models/tasks. V2 preserved all 32 training-anchor decisions but the
constrained edit still regressed on seven unseen retention examples. Its
predeclared lexical baseline solved all 128 tasks. The new question is whether
an explicitly bounded, training-derived feature extension can localize an
edit more strongly than a finite anchor constraint. This remains an eight-tool
controlled integration experiment; the lexical baseline must be reported.

## Frozen learning rule

Use only the original 32 parent-training instructions and the 64 admitted
visible-agent training instructions with their observed tool actions. For each
action, enumerate contiguous word n-grams of lengths 1–3. A trigger must occur
in all eight examples for that action, in no training example for another
action, and in no original parent-training instruction. Sort surviving
triggers by descending token count, descending character length, then lexical
order; retain all. No V1/V2 held-out instructions or outcomes enter extraction.

The feature map is the unchanged 64 Q24 hashed features followed by eight
binary Q24 coordinates. Coordinate a is one only if at least one learned
trigger for a occurs and no trigger for any other action occurs. Ambiguous
multiple-action matches yield eight zeros. This is literal phrase matching;
it does not claim semantic treatment of negation, quotation, or adversarial
instructions. Those inputs are outside this experiment's declared grammar.

Construct a new encoder/schema epoch, with the trigger table, normalization
rule, and source hashes in its identity. Re-embed the old parent by appending
eight zero coefficients to each row; retain all old coefficients and bias
exactly. Its scores therefore equal the previous parent's scores for every
input with the same original 64 features, including inputs whose extension
is nonzero. This equivalence does not authorize an owner epoch transition.

Freeze all original coefficients and learn only an 8-by-8 extension matrix B:

    min_B ||H B - (Y - X U0)||_F^2 + 0.1 ||B||_F^2
    B = (H^T H + 0.1 I)^-1 H^T (Y - X U0).

Here X includes the original bias coordinate, H is the training-derived binary
extension, and U0 is the actual Q24 parent decoded as real. Quantize B with
ties away from zero. There is one candidate, no tuned scale and no held-out
model selection. Value/uncertainty rows and biases remain unchanged. Freeze
the trigger table, all model bytes, training lineage, and the source before
any future/retention evaluation. Record conditioning, residual, timings and
complete floating-point/quantized coefficients. NumPy fitting and native Q24
evaluation are separately identified.

## New task stream and controls

Seed271229, new identities, new numeric arrays, and new instruction templates:
64 future tasks, 32 retention tasks, 32 reserved next-use tasks. The arrays
must differ from V1 and V2. Each template across all eight actions is one
cluster. Future/next-use use the original observed aliases; retention uses
the public canonical action names. Task identities are not feature inputs.

Mandatory controls:

1. Actual native outputs of old and re-embedded parents must have identical
   action/value/uncertainty scores on all V3 inputs, despite changed identities.
2. Every retained-domain input with eight zero extension coordinates must have
   candidate scores bitwise identical to the re-embedded parent.
3. The existing native head constructor, integer evaluator and owned-process
   collector are unchanged. Parent/candidate within this new epoch share the
   exact encoder and semantic geometry, at generations1/2.
4. The fixed action/alias lexical baseline is evaluated on all tasks. If that
   control is stronger, do not describe the neural head as the best method.
5. The prior selection rule remains positive future gain, zero individual
   retention regressions, and the same CPU/wall caps. No gate is relaxed.
6. Execute selected next-use predictions through the actual numerical tool,
   and retain all raw outputs and correctness results.

All previous failures remain in the result set. This new model uses an expanded
representation, so it is not evidence that finite-anchor editing solved the
original fixed-representation retention problem. Model/template production is
operator-controlled, and no independent-user, generalized economic usefulness,
production adoption or foundation-model capability is asserted.

## Exact preservation statement

For every input x whose extension h(x)=0, the candidate and re-embedded parent
have exactly the same old Q24 coefficients, bias and zero added products.
The native integer accumulation and truncation therefore produce equal scores
without approximation. This covers a specified input domain, not only training
anchors. For h(x) nonzero there is no such guarantee; trigger misspecification
and malicious/ambiguous phrasing remain a separate representation problem.
