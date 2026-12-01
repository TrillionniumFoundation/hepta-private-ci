# Original successful Linux runtime-preparation qualification

Exact source `430017087f2d51e029365e38ae8c4de680f0b46b`, tree
`cc8144dbb974f627b2a34bdfbfcc5d664e125c0a`, passed the complete Linux qualification
in [run 46597968325, job 142477253188](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46597968325/job/142477253188).

The original complete package reported **500 passed, 3 skipped**, with zero
qualification retries. The original physical resume case passed in 0.117 seconds;
`shared::sandboxed_file_operations_cannot_read_helper_siblings` passed in 0.241
seconds. Scoped fix, final format, diff and source consistency checks all passed.
There were no tests after the final fix/format phase. The earlier source's real
SIGABRT remains in the separate original failed-epoch archive.

The source change prepares the real same-source bwrap on an owned PATH for the
fixture that copies its helper into an isolated directory. It also builds
helpers from the actual Rust workspace directory. Original production policies,
the fixture's allowed/forbidden reads and the 5-second resume deadline are
unchanged. This result qualifies the bounded Linux setup and original tests; it
does not prove every possible cause of the earlier failure or provide a learning
quality claim.

## Complete original bytes

The untouched `ubuntu-ORIGINAL.zip` is provider artifact 15463069509, 2,233,382
bytes, SHA-256
`e79eb7f13484eac7f808bd36b71aa1e65a10877309929424a9ef7e9908433785`.
Root independently verified all 59 manifest entries in the 60-member archive.
The sole member outside the manifest is the manifest itself.

All 29 retained raw source files match the canonical Git blobs. All 11,271
tracked-file fingerprints match before tests, after tests and after fix/format;
the final diff and status are empty. The raw sources are a selected subset, not
the complete dependency source tree.

This archive also contains the actual PATH bwrap: 561,696 bytes, SHA-256
`c18b3fddaf2259ead89f06d7a2b105eeef09a2930f263414b69afad76892e267`.
Other runtime helper executables have hash records, not archived executable
bytes. The full decoded original job log is retained as deterministic gzip. The
historical independent readback is `ROOT_INDEPENDENT_READBACK.json.gz`; its
source paths describe the named immutable commit rather than live paths on the
separate audit branch.

The Windows job on this same source was still running when this Linux receipt
was collected. A prior Windows epoch passed separately; the two source epochs
are not combined into a fabricated same-head cross-platform result.
