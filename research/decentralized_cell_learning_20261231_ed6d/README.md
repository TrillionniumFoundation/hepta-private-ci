# Decentralized Cell Learning: audit and execution evidence

The main [Chinese audit](Hepta_Decentralized_Learning_Audit_20261231_ZH.md) connects the repository findings, mathematical scope, native fixes and all measured outcomes. [AUDIT_STATE.json](AUDIT_STATE.json) separates completed local verification from remaining system goals.

## Implemented and measured work

- Native HeadStatisticsV1 target energy preserves the existing CellHeadV1 encoding and V1 CLI output. Exact current-base regression is retained under evidence/native_head/current_base.
- The research trainer reads only its frozen training body, parent and contract, reuses the existing centered-score QR/SVD solver, and refuses invalid Q24 coefficients. See research/trainer_bridge/README.md.
- All 64 synthetic mathematical controls are retained under research/cell_editing_math_controls.json. They are fixed-representation oracles, not foundation-model benchmarks.
- All twelve matched-objective CPU runs, including the development-accuracy regression, are retained under research/frozen_readout_autodiff_cost. The development panel had been exposed before this experiment.
- The unmodified Native V2 suite ran 21/21, including its three real executable cases. The native archive and the QR-trainer/native archive retain complete frozen inputs and executable bytes in the Library evidence bundle. Their original reader is path-bound; relocating an archive is not an automatic replay.
- The external-checkpoint length fix and PID-aware RAII namespace lock were integrated onto C27. Exact source da387fce passed 90 Rust harness tests and one separately counted real fork control, strict Clippy/fmt, and the existing source/metadata publication gates. The exact metadata child ee99419a was published by a normal fast-forward and read back from the existing branch. Remote required CI is recorded separately, without being prefilled as passed.
- Seven exact Fraction controls check time-aligned decay statistics and the fixed-prior refresh terms. The native V1 unit-weight contract is unchanged. The two subsequent note edits did not change or rerun the executed code.
- The 488f mainline delta covers 27 commits and 171 changed paths. The report retains the upstream posterior task-gate failures and the state-projection reference-table limitation. These upstream experiments were read, not rerun here.
- Twenty-eight fixed Circuit/HIA/typed-owner originals and six new exact controls distinguish incremental stability, common fixed points, complete delayed history, reset jumps, action margins and quantization. Upstream HIA interpreter qualification is kept separate from older native CMOV evidence.

## Provenance and limitations

The source identities, exact commands, original failures, validation results and publication receipts are retained alongside their artifacts. Relative report links refer to the same directory structure in the complete evidence bundle. Recovery receipts describe their creation-time files; subsequent reviewed document edits are reflected by the final bundle manifest.

Production activation, independent-user qualification, full training-lineage authority, general BP replacement and foundation-model capability are not established by these local experiments. All scientific regressions remain part of the record.

## Final Chain evidence

evidence/Chain_C28_Final_Source_Evidence_20261231.zip retains all eleven changed source/metadata files, both raw commits, exact-source command logs, original hook logs and historical failures. Its 73 manifest entries were independently verified before extraction to evidence/chain_c28_final. Large whole-repository Markdown snapshots, historical duplicate bundles and the full Git bundle remain explicit external references, with paths, sizes and hashes; the compact evidence is not a standalone full clone. The original 13,348,671-byte archive remains unchanged on ROG.

The overall MANIFEST.json describes final delivery bytes. Earlier execution and recovery manifests describe their own original snapshots and are preserved unchanged. Publication receipts and CI observations include their source identity and observation time. No elapsed-wait or calculation duration is represented as twenty hours of continuous research.

## Post-publication CI diagnosis

The current W1 implementation-observation workflow fails on both C27 and C28 with the same stale source pin and named-test roster. The actual lock file is 41,908 bytes while its old exact pin is 41,856; the static test registry has 80 entries against a 77-entry roster. Read evidence/chain_ci_followup/CI_INHERITED_FAILURE_ZH.md and the three original job logs. This follow-up changes documentation only, leaves the final Chain source and qualification flags unchanged, and does not record the remote workflow as passed.
