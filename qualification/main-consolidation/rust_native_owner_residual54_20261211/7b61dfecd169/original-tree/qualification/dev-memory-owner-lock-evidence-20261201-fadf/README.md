# Dev Memory owner: original lock qualification and readback

The original lock qualifier succeeded on the exact source and physical controls in
PRs #7852 and #7853. This directory preserves its complete original artifact and
independent byte readback. It does not claim native tests, RPC authorization,
Memory mutation, real user consent, training, or useful-work settlement.

## Frozen execution

- Producer: `9b4818f8561d48cb6e16ef30d59c4ddad1bcf1ab`.
- Product and physical controls: `f641cc8c7e154c2298b2229da0c6a55d79d2e752`.
- Run `46647328591`, job `142641929021`, artifact `15487909347`.
- Original source format check, `just bazel-lock-update`,
  `just bazel-lock-check`, the new binary query, and diff check all exited zero.
- The actual generated `MODULE.bazel.lock` stayed byte-identical to Git blob
  `14aa1e84d3f064cbfbec69b528b725740fe21b8c`. No manual lock edit was needed.
- Both source diff and source status were empty.

The independent reader consumed the fixed original 787,968-byte ZIP. All 270
members and 269 manifest entries were checked. The 243 retained source files
matched the manifest and the exact, nontruncated 12,726-entry Git tree. Source
selection is the original producer's selection; it is not every repository file.
`SOURCE_GIT_INPUT.json` records the exact tree and selected blob identities.
`READBACK.json` records every source comparison. No archive code was executed.

`READER.py` is the actual immutable reader run on the configured Mac host. The
signed artifact URL went only through standard input without a GitHub token or
Authorization header. The one actual process completed successfully. Thirteen
version-pinned binary reads retained every original ZIP byte, with independent
chunk and whole-file hashes. `PROCESS_READBACK.json` retains the public process
receipt. The full original process-tool responses remain in the private output
directory as mode 0600 files; their identities are in `PROVENANCE.json`.

`ORIGINAL_JOB.log.gz` preserves the entire original UTF-8 workflow log in a
lossless gzip container. `EXECUTION.json` is the original seven-command receipt.
The ZIP, source and lock publication manifests, reader, and reports are retained
unchanged. The sole new large-blob exception names this exact ZIP path and SHA256.

## Limits and remaining gates

The wrapper took 43.795 seconds. Child CPU measures waited command children and
excludes the persistent Bazel server, checkout, and tool setup; it is not total
system or billable useful-work cost. There was no native or model execution in
this qualifier or the artifact reader. Full Agentd qualification will use a
separate frozen runner against the same product.

The separate blocking run `46647328717` failed. Its repository format check found
five inherited workflow files. The musl job reported a recovery-frontier test
failure; later automatic retries in core and app-server reported flaky cases.
Those failures remain visible and are not converted into success by this scoped
lock result. Formatting these evidence files and their normal repository gates
remain subject to their own CI; no unavailable local formatter is claimed.
