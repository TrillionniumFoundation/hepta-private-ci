# Candidate prediction entry: independent static review

This review read the original complete 244-line prediction draft, its explicit CLI flag, and the six exact reference dependencies supplied from common780. It then reviewed the revised preflight ordering and the remaining numerical body. No Rust build, test, provider call, model fitting, numerical execution, file adoption or authority operation was performed.

## Exact reviewed identities

Original prediction draft: Git blob 4a4c831d163c964353ebb8564f6ffe18c988e41b, SHA256 f5d220fc0b02971d7e26144ebf23e0c2743f660f98a3121bacf77bd5a68fa2ca.

Revised prediction source: 14683 bytes, Git blob f0291570809db8098c039735e1f20a6f8e948bf4, SHA256 ea92d1d5772364b48efc8f9e09b5285d146b15dfa293d7ba9ea1cdd072040b20.

Explicit CLI source: Git blob 6e415615b2bff1c7a02bb2e635a5c04a19c5c9e8, SHA256 85f1fc2be9512580fcb2a48a9a150e7f0784099150951e0ea67bd55afc0ade98.

Reference dependencies, all fully read:
- operator_runtime_config.rs: ab6b572a607f33f696c6978c880a384c5ee414c8.
- operator_runtime_owners.rs: 1a83c99b74f66cf3d6970af2ceb61fe8c234017f.
- operator_private_storage.rs: 04a4b075abbe213509c01a979b770a2c3ec14b8c.
- predecision_input.rs: 6cd0121dbe655716a4d08182181a0402e04d3b37.
- predecision_input_wire.rs: 2b424488ff7cc27403d6728b64eae1ad532824cc.
- calibrated_cell_activation.rs: a14577cddc62166f09b4909166c545629edf9761.

Git IDs in this review identify the local reviewed content. This review does not claim that newly introduced IDs have been published; GitHub requests were paused because the normal API quota was exhausted.

## Concrete original finding and revision

The original predict() created output_root and fsynced original-request.json before reading the original configuration and rejecting overlap with custody_root. A request naming a new child of existing original custody could therefore write into custody before returning a refusal. This was an actual ordering problem even though no registry owner or source permission was reconstructed.

The revised preflight_original() now reads and pins the original config, validates its descriptive schema, opens the existing canonical private output parent, rejects ParentDir in the historical custody path, and checks both textual and resolved custody/output overlap before creating any output directory. If historical custody no longer exists, its absolute path remains a descriptive exclusion; the code does not reconstruct a current owner. This fixes the identified source-order issue without granting additional authority.

The author reports adding an actual CLI counterexample requiring no new directory or files for an overlapping custody request. I did not run that test or attribute any native pass to this static review.

The original elapsed timer also started after the initial request write. In the revision it begins at the entry of predict(), and the scope explicitly includes preflight and initial/per-attempt fsync while excluding the final result write. Process startup and full CLI cost still require an outer receipt.

## Other checked boundaries

The config pin binds the original candidate IDs, their order and meanings, the instruction, score semantics and profile. new_operator_parent() rebuilds that exact numeric/profile interpretation, and its bytes must equal the retained parent. The candidate must be the next generation with the same cell, encoder, dimensions and non-action weights/bias/abstain threshold. The later identity port binds the candidate artifact and original ordered candidates.

The request decoder requires an exact canonical JSON roundtrip and returns public descriptive values only. The 14-coordinate encoder checks candidate order, fixed policy/generation/objective class/OOD threshold, complete two-candidate input and deterministic assignment. These are semantic checks; they do not validate the origin/currentness of calibration or grant any source authority.

Each attempted readout has a create-only, fsynced admission record before port.execute(), followed by a complete numerical receipt. Authority and request binding are checked before success; failures leave prior per-attempt records. The original four source descriptions are reread before final completion. No retry, provider, training, adoption or effect dispatch is introduced.

The returned unique_argmax_if_not_abstaining is a descriptive numeric output. It does not apply the original Q32 calibrated policy's full validity/currentness gates, and it cannot be represented as an authorized policy decision or deployed adoption. Q24 collisions, omitted upstream validity facts and teacher dependence on richer task context remain the existing model's limitations.

No additional blocking semantic or authority-expansion issue was found within this narrow reviewed scope. That statement is not a compilation result, security proof against a malicious host operator, or validation of learned usefulness.
