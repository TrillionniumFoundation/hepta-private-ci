# Codespell source-transition repair

## Cause
At main pin c828843d9b736840aa70cbd897ddce52f4413bbe, the sealed historical ledger expects document blob 6452bea856c55a30274e5a892cb93016dac359a6 (66,420 bytes), but the live document is 5172f8a3cec386f4934b0e9f1544101cb5cf1699 (66,989 bytes). Exactly four lines, 569 UTF-8 bytes / 271 Unicode characters, were inserted before old line 3. The retained prefix is 69 bytes; every other old byte is identical.

The original replay deliberately used the live 6452 document. Thus its byte binding rejects the later insertion. Replacing only the accepted SHA would also invalidate its historical diagnostic coordinate: line 472 in 6452 moved to line 476 in 5172. The older 19fca2 source has the citation at line 147.

## Five-path patch
The patch tree is 3078ad3010f55aa842affffc333099a96b50b7c6. The exact changes are indexed in PATCH_INDEX.json.

- Add a separate sealed source-transition JSON record.
- Retain the original 6452 blob at its own historical archive path.
- Append one exact archive -text attribute to preserve LF bytes on checkout.
- Add three scanner functions and their before/after main-path bindings.
- Append eight behavioral tests; the original 63 tests are unchanged.

The latest 5172 document and its negative four-arm results remain byte-identical. The old 19fca2 archive, original ledger, existing review records, all current configuration files, original configuration/ignore files, SKIP, diagnostic parsers and expected diagnostic multisets are unchanged.

## Behavior and boundaries
The appended transition requires the original plan to bind 6452 at the live path and 19fca2 at its retained archive. Conflicting, absent or aliased mappings fail. It retains 19fca2, adds the 6452 archive, and binds 5172 at the live path. The historical input map still expects 6452. Materialization copies it to the original document path in the isolated historical tree, preserving its complete scan and original line numbers.

The unchanged ledger has 77 diagnostic files, 220 findings and 16 warning files; there are 92 total bound files because 15 warning-only files are additional. The separate frozen addendum and all current scan partitions are unchanged.

The new loader binds the sealed ledger, all source identities and the exact insertion. Before and after scanning, both full byte identities and current=old-prefix+insertion+old-suffix are checked. Existing index/worktree identity checks cover all three source generations. The transition record is itself bound before and after.

The current full-repository command is unchanged and includes the live 5172 document, the new archive and transition record. No new diagnostic allowance or skip is added. Existing current expected findings remain exact. The -text attribute controls Git line endings only; it is not a spelling-scan exclusion. Snapshot checks do not claim atomic defense against an adversarial concurrent writer.

## Actual verification
One bounded local run completed 71/71 tests (63 original + 8 new), external chunk 5bcf7a exit 0. All 20 exact test inputs retained their SHA-256 after execution. Tests cover three-generation bindings; whole historical replay; invalid transition/schema/identity/allowances; edits outside the insertion even with changed byte pins; staged and unstaged drift; missing/symbolic sources; mapping conflicts; unexpected diagnostics; and archive LF preservation under core.autocrlf=true.

Static comparison confirms all 21 original non-main functions retain identical ASTs. Only main receives transition wiring and reporting. New functions are load_historical_transition, transition_replay_plan and verify_historical_transition.

The reported process CPU excludes child Git CPU; the wall measurement is a prefix before result-file persistence. These are not full CI costs.

No codespell_lib is installed locally. The unit result is not a fresh Codespell 2.4.3 scan and not a full-repository CI pass. Earlier scanner observations in the original ledger remain inherited evidence. Integration must run the unchanged pinned scanner and existing CI job.

## Integration
Apply only the five patch paths. Confirm base scanner bb1d967718652f93ccb73892e16e9a11324c1fed, tests 273d2b5e4e27649ba3ff6a84efd67a25ceba51f3 and attributes 5960d5879b62da4994b42173671ddfd5c277b0d3. Preserve unrelated upstream additions if the target has advanced. Do not replace the current document or any old review/configuration.

SOURCE_DIFF.patch covers the three modified files. The JSON and byte-identical new archive are the two added files. The minimal checkout in this package is sufficient for the unit suite; it is not a full repository checkout for the global scanner.

No ref, commit, workflow, installed dependency, model or scientific execution was changed.
