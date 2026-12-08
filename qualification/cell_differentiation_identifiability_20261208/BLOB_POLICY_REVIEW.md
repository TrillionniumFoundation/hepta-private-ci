# Lossless evidence asset policy follow-up

The original #8199 publication at `9356448ac5a595991efbae8ec31110df398911ca`
included the complete 7,622,313-byte cloud original but omitted its intentional
asset entry in the existing blob-size allowlist. The original checker correctly
rejects that file under the unchanged 512,000-byte default limit.

This follow-up adds exactly its repository-relative path to the existing list.
The archive remains byte-identical: SHA256
`4ce3d056a1254a67890df30ead059f6566e744269972ce8dca2b7d642a359a25`,
Git blob `3184c8769ef3b55708e811cd899e552973d776a5`.
It preserves the full source, checkpoints, state snapshots, costs and unsuccessful
preparation history. No original archive, model source, result or threshold changes.

The unchanged original `scripts/check_blob_size.py` was executed on a separate
Git comparison fixture populated from all 32 SHA256/Git-verified publication
members plus the exact published manifest. Before: 33 changed files, exit 1,
with this archive as the sole violation. After the one allowlist addition:
34 changed files, exit 0. `BLOB_POLICY_RESULT.json` retains both complete logs,
command arguments, measured wall time, all source identities and fixture commits.
Those fixture commits are not repository commit identities. The final follow-up
JSON, note and formatter receipt are separately bounded small metadata artifacts.

The repository's original checker supports exact path exceptions; it does not
verify SHA256. The byte commitments above and in the original publication manifest
are separate integrity checks. The default threshold and checker source remain
unchanged. No model tests, fitting, forward calls or original campaigns were rerun.
Hosted CI and final-head checks remain separately observable gates.
