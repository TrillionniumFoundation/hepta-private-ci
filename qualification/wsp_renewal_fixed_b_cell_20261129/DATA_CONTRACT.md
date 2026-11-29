# Fixed-B cell data qualification

This stage adds immutable I/O and real-profile preflight functions. Its CI uses only public synthetic arrays. No real parent, checkpoint edit, hidden pass or optimizer is run by this change.

The eventual driver must authenticate the original protocol, loader sources, Bank result and target archives before calling this module. Each parent is loaded through the original `study_io.gen_items`, preserving the original graph slices, row order and hidden-cache identity. Every newly evaluated original-parent six-score array is hashed in little-endian F64 and compared with its original Bank source-reconstruction record. Matching only terminal ordering is insufficient.

All 160 graphs must pass before the first numerical solve. Each graph independently reconstructs the exact fixed-B Bellman optimum and compares the complete resulting lowest-index policy with the already sealed action archive. Learned terminal scores select the available terminal action; the graph's own-law payoff is used in Bellman values. These are distinct quantities.

The same reverse pass records the exact maximizing-action set at every state. A Boolean positive-weight closure identifies the fixed policy's support. If every supported state has one maximizer, any policy attaining the same initial upper value must successively use those actions: the nonnegative Bellman-residual identity and a positive path to each supported node exclude a deviation. If a reachable tie exists, this upgrade is unavailable. Joint constraints containing other tied-policy choices cannot be called necessary solely because some graphs have unique supports.

No score NPZ or old candidate model is needed for preflight. Original result hashes authenticate the score identities; actual current score bytes provide the numerical constants. The five small target NPZ files retain their original whole-file hashes. This reduces private transfer without weakening source identity.

Each record is create-only and fsynced before a later stage can use its seal. The scientific process has a 32 MiB single-file cap; the original 220 MB archive cannot be downloaded inside that cap. A complete authenticated minimal-input archive must fit it. Transfer, extraction and verification remain part of the final job budget. The transport manifest and final execution protocol are not yet frozen.

Source and metadata controls do not establish Runtime authority, hardware correctness or model-quality improvement. The final driver must bind the actual numeric capsule, retain failed/unknown work, and enforce the all-parent barrier before optimization.
