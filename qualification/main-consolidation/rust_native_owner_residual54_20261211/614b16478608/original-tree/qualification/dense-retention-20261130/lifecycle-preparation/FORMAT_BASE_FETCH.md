# Preserve the original formatting bases

At source `d5acca8197dd15a078d6f4a68a91ec93306b6133`, kernel-router job
`142555468397` and router job `142555468744` failed in `git cat-file -e`
before a build, dataset load or model execution. The depth-eight checkout no
longer contained their original fixed formatting bases.

Each workflow now fetches its exact original base with
`git fetch --no-tags --depth=1 origin COMMIT` before the unchanged object check.
The source-HEAD equality check, final formatting base, original native commands,
candidate definitions, data identities and scientific thresholds remain the same.
The repository is public; this fetch requires no persisted checkout credential.

[FORMAT_BASE_FETCH_PROBES.zip](FORMAT_BASE_FETCH_PROBES.zip) retains both complete
decoded failed job logs, their lossless-container receipts, and every stdout,
stderr and command record from two local availability probes. The initial probe
incorrectly expected depth eight to imply eight total commits; the merge history
contained thirteen. That failed assertion is preserved. The corrected probe
checked shallow status and actual object presence: both bases were missing,
both exact fetches succeeded, and HEAD stayed unchanged. Lazy fetch was disabled
only for the object-presence checks in the partial clone.

[FORMAT_BASE_FETCH_CUSTODY.json](FORMAT_BASE_FETCH_CUSTODY.json) binds the archive
bytes and all covered members. This probe ran no build or model and establishes
only commit availability. The subsequent GitHub jobs must supply any new native
qualification. It does not close the failed scientific gate or make consumed
final data available for another selection.
