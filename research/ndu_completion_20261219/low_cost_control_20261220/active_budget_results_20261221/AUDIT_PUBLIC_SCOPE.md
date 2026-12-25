# Public audit files and retained originals

`INDEPENDENT_AUDIT_ZH.md` is the unchanged independent Chinese report. Its
original filenames refer to the complete private evidence archive, where the
audit code, execution logs, input identities and `AUDIT.json` are retained.

`INDEPENDENT_AUDIT.json` is an explicitly derived public projection of that
`AUDIT.json`: task-workspace prefixes in recorded command arguments are replaced
by the literal `$WORK/`, and a `public_projection` notice records this change.
All scientific values and check counts are unchanged. The original SHA256 is
`f794d0cdfffbefa4c8c4be6f8822754fdb6e45239caaa39d6958f69bfbace1a8`.

`AUDIT_MANIFEST.json` is the unchanged original independent archive manifest.
Its `AUDIT.json` entry binds the private original, not the public projection.
Full input identities contain local paths and remain in the complete archive.
