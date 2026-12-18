# Historical Agentd Cell-owner qualification

The original evidence remains in Git history at
[f93b51a5217e3541f7c0314feea716e200573b25](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f93b51a5217e3541f7c0314feea716e200573b25)
and its parent
[ffaa85824b77947d90f8f59ced8c967548909dd3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ffaa85824b77947d90f8f59ced8c967548909dd3).
Both original commits are retained through merge ancestry.

## Original records

- [Commands, failures and scope](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f93b51a5217e3541f7c0314feea716e200573b25/qualification/agentd_cell_current_evidence_20261202_84ee/README.md)
- [Archive manifest](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f93b51a5217e3541f7c0314feea716e200573b25/qualification/agentd_cell_current_evidence_20261202_84ee/ARCHIVE.json)
- [Exact container and decoded-chunk hashes](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f93b51a5217e3541f7c0314feea716e200573b25/qualification/agentd_cell_current_evidence_20261202_84ee/PARTS.tsv)
- [Implementation boundary](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f93b51a5217e3541f7c0314feea716e200573b25/qualification/agentd_cell_current_evidence_20261202_84ee/DESIGN.md)

The original record identifies tested commit
`84f3e4eba54ebab638a38d994242aa46b95adbf6` and reports one focused lifecycle
test passed, followed by 280 default package tests passed with six existing
skips. Earlier preparation and fixture failures remain recorded. Its final
four-file formatting-only delta is distinguished from tested source; no
test rerun after finishing is claimed.

These historical results do not qualify the current repository. Their scope
is local embedded-host observation of an already admitted Cell owner. They do
not establish a standalone loader, training writer, online learning loop,
distributed proof or reward grant. Queue capacity bounds the count of pending
queries, not witness duration or returned bytes.

This merge retains this index in place of the 38 final archive files, including
the 24 valid gzip containers. The exact original bytes and earlier packaging
history remain reachable at the commits above. No archived script was
executed, and this evidence-index merge changes no Rust source, runtime code
or build configuration.
