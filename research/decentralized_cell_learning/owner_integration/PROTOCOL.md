# Ridge candidate through the existing owner and FinalUse fence

This protocol is fixed before this integration run. It tests one concrete missing
connection: whether the actual `compile_head_ridge_v1` output can pass the existing
artifact owner, independent cold-load contract check and original FinalUse active
effect fence before an actual `CellHeadV1::evaluate`.

## Fixed input and comparison

- Use block 0 (16 actions, 63 frozen features, generation 1) from the already
  executed `../results/native/centralized_0.json`. Do not refit, tune or select a
  head using this integration result. This receipt was produced by the real
  `head_ridge_fit` binary, SHA256
  `9848d0faaa660adf49aefbe072d62326e0f15087ba5f14bb875f268436be3890`.
- Reconstruct the independently expected semantic contract from the frozen
  public fixture/protocol: declared feature identities, fixed action order,
  unit-weight squared loss, regularized bias, one zero prior with lambda 4.
  Implement the published byte framing independently in Python and compare its
  digest with the previous native receipt. Do not adopt a candidate-provided
  semantic digest as the expected contract.
- Select four rows by position: first row, first dev row, first test row, last
  row. This selection reads no labels, correctness or loss. Quantize features by
  the original nearest-even int8/31 to Q24 rule. Compute all action, value and
  uncertainty outputs with Python integer arithmetic and truncation toward zero;
  also require exact agreement with the previously executed native action scores.
  No new model-quality evaluation is claimed.

## Unchanged integration boundary

Use the source files in `qualification/head_learning_contract_20261208/`
unchanged, linked to the real workspace crates. `prepare` publishes a Candidate
through `LearningArtifactOwnerService` and checks identical terminal retry.
Separate `binding` and `resume` processes cold-load the actual snapshot/payload.
The existing independent test issuer produces a grant for the binding; the
consumer claims it through the existing `FinalUseAuthority` and holds
`with_verified_effect` through registry revalidation, native forward, exact
output checking and the final registry revalidation.

Run the existing four fence tests, then the existing 27-invocation process matrix
with the new trusted fixture. Required outcomes: one valid resume, exact four
full outputs, four actual encoder entries, all 16 rejected resume/input cases
with zero entries, replay after process restart rejected, all internal semantic
and copied-payload mutations rejected. Each process has a bounded deadline.
Every failure and partial record is retained. No permissive fallback is allowed.

## Evidence and limits

Runtime owner/state directories live only in a fresh private temporary directory
outside the repository. Never copy or inspect `synthetic-key.bin`. Copy only
whitelisted public trust/grant JSON, stdout/stderr, source/binary hashes, fixture
and result records. Record whether the private runtime was removed. The issuer
is the existing separate qualification executable, not a new production signer.

This remains a synthetic-owner compatibility qualification with provided
features. The existing artifact-domain clock is `NOW=20`; FinalUse uses system
time and no external anti-rollback frontier. Publication remains Candidate with
`DENY_ALL`, and the grant covers this bounded research arithmetic only.
No user flow, agent dispatch, Evaluation, selection or useful-work reward is
authorized. The existing probe sets manifest `training_code_digest` to its own
executable and `source_dataset_digests` to the trusted input; our separate
provenance record connects the numerical head to ridge execution but does not
upgrade that manifest to complete production training lineage. These conditions
must remain explicit even if every integration assertion passes.
