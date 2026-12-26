# Original WeightCode V4 input diagnosis

Read only the original sunfo/fosun1 private dataset hepta-input-b40f9492d8b57820f4ca40a0,
id 14377759, version 1. Preserve original request hc-76742fafbe29aada6511036c04f625792fcd3877-inputs
and its RECONCILIATION_REQUIRED state. No dataset creation, upload, input advancement,
provider execution, ledger edit, router/profile/auth file edit, or fabricated lease.

The ordinary sunfo entrypoint has no independent file-list diagnostic CLI action;
input-observe requires the router's real inherited lease and returns only the mismatch
code. This standalone observation uses the exact source-pinned account selector,
OAuth loader and KaggleTransport already used by that launcher, including expected
account introspection. It reads selection metadata but does not inspect or print
credential-file contents. It calls only the existing GetDataset/ListDatasetFiles read
actions (plus their normal OAuth account introspection/refresh), for this exact
original dataset. It does not use or emulate PrivateDatasetAdapter admission.

Check original manifest and archive hashes, fixed dataset identity/ACL/description,
then record at most the native four pages of 100 file entries. Retain names, exact
byte-value types, page shape and response digests; never retain signed URLs or auth
secrets. Compare, without changing any gate: exact declared outer ZIP, numeric-type
normalized outer ZIP, inner ZIP members, and a filename-stem-prefixed inner layout.
These are diagnostic alternatives, not automatic permission to adopt a mismatch.
No model computation, data download or new training sample is involved.
