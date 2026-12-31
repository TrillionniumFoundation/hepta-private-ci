# Decentralized Cell Learning: audit and execution evidence

The main [Chinese audit](Hepta_Decentralized_Learning_Audit_20261231_ZH.md) connects the repository findings, mathematical scope, native fixes and all measured outcomes. [AUDIT_STATE.json](AUDIT_STATE.json) separates completed local verification from remaining system goals.

## Implemented and measured work

- Native HeadStatisticsV1 target energy preserves the existing CellHeadV1 encoding and V1 CLI output. Exact current-base regression is retained under evidence/native_head/current_base.
- The research trainer reads only its frozen training body, parent and contract, reuses the existing centered-score QR/SVD solver, and refuses invalid Q24 coefficients. See research/trainer_bridge/README.md.
- All 64 synthetic mathematical controls are retained under research/cell_editing_math_controls.json. They are fixed-representation oracles, not foundation-model benchmarks.
- All twelve matched-objective CPU runs, including the development-accuracy regression, are retained under research/frozen_readout_autodiff_cost. The development panel had been exposed before this experiment.
- The unmodified Native V2 suite ran 21/21, including its three real executable cases. The native archive and the QR-trainer/native archive retain complete frozen inputs and executable bytes in the Library evidence bundle. Their original reader is path-bound; relocating an archive is not an automatic replay.
- The external-checkpoint length fix was verified on its recorded 8ec baseline. Integration onto the concurrent C27 source identity is reported separately as its actual evidence becomes available.

## Provenance and limitations

The source identities, exact commands, original failures, validation results and publication receipts are retained alongside their artifacts. Relative report links refer to the same directory structure in the complete evidence bundle. Recovery receipts describe their creation-time files; subsequent reviewed document edits are reflected by the final bundle manifest.

Production activation, independent-user qualification, full training-lineage authority, general BP replacement and foundation-model capability are not established by these local experiments. All scientific regressions remain part of the record.
