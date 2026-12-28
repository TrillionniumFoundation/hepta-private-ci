# Exact reviewed spelling findings and bounded scope transport

This directory retains the source review for the actual PR 8828 CI failure at head 80c6fd8e5464e23587d62ad3c16ba2122ab88f7f, run 52194317429. It does not assert that replacement Python tests, a replacement full scan or the required GitHub CI have passed.

## Audited failure

The original Codespell job reported 182 occurrences, representing 161 distinct path/line/word/suggestion keys in 56 files. None of those paths was among the PR's 18 changed files. Root fetched and read all 56 originals and reviewed the diagnostic contexts.

The findings include mathematical identifiers, multilingual vocabulary, preserved upstream code/tool text and encoded experimental material. Accepting these exact retained bytes does not establish that each string is ordinary English. The original files and original errors remain unchanged.

The scope job began its exact shallow candidate fetch and recorded cancellation approximately 298.607 seconds later. Its job window was five minutes. The raw log supports that timing; it does not independently exclude other cancellation causes. The scope selector had not produced its required booleans, and the final CI gate correctly rejected their absence.

## Candidate behavior

The proposed guard invokes exactly Codespell 2.4.3. It keeps the existing configuration, ignore-word file and three exact object skips. It retains the native version output, stdout, stderr, exit code and output hashes outside the checkout.

A reviewed exception binds the full file byte count and SHA256 plus the exact diagnostic path, line, spelling, suggestion and multiplicity. Inputs and configuration are checked before and after scanning. Acceptance requires the observed diagnostic multiset to equal the reviewed one exactly. New paths, changed files, additional/missing occurrences, unknown output, unexpected exits or incomplete calls fail.

The native exit 65 is retained as 65. The guard's own successful result is explicitly named accepted_reviewed_findings; it does not rewrite the original tool result. No directory-wide exclusion, global new ignore word, continue-on-error or default successful missing result is introduced.

The proposed workflow fixes the tool version, runs 18 meaningful regressions including three real CLI fixtures, performs one full scan and retains raw evidence through the existing artifact mechanism. The existing clean-worktree check and required fan-in remain.

The scope change is limited to its finite job window, five to fifteen minutes. Exact head/base handling, credentials policy, graph readers, dependency tests and fan-in are unchanged. This provides a larger bounded transport window without asserting network completion.

## Independent source review and format successor

Root's 423 source checks validate all 24 candidate-bundle members, all 56 originals, both directions of the 161-key diagnostic multiset, the exact scope-only change and five-file patch reconstruction.

The first Root patch parser did not skip Git diff metadata headers. Its failed review and source are retained separately; no Python, CLI or workflow was executed by that parser. After supporting those headers, all 423 checks passed without altering the candidate.

The first manifest had 585 lines. A pure-format successor reduces it to 88 lines and 27,422 bytes while preserving the parsed JSON exactly. Root independently reconstructed that one-hunk change in both directions and checked that the fixed qualification plan is identical. The other four candidate files are unchanged.

## Evidence and qualification scope

ORIGINAL_DIAGNOSTIC_AUDIT.json preserves the exact original e30e582fd7ca5e44d3e27feb1409c9e79b38880f bundle, 2,403,470 bytes, SHA256 ba2539f27dbb723954c998961581510f487e91e16b85d7f68a33ade9fb7d5297.

SOURCE_CANDIDATE.json is 552fded27c996873878df62a865b2a9c6d5e89a0, 631,290 bytes, SHA256 92ab4476180d94abc0432deefc57cd4275ed51c6882b7a1eb1786d676254422c. FORMAT_SUCCESSOR.json is 8b87de07bab15c9042a83ce5e3d5b648544b5af5, 100,859 bytes, SHA256 bbc235647d92ee0ce6c26c56d6dc3b28c47b0467a56290e8f5069c76b6a33f66.

The full-scan qualification uses an isolated exact a09 checkout plus the complete 23-file overlay corresponding to code commit 47eb21856141407325ff2097c3b71cb140cfe87e and the five CI changes. CODE_OVERLAY.json supplies every exact before pin and final byte sequence. Local Git HEAD is still a09; the source content is explicitly identified as an overlay. Newer code commits require their own real CI results.

The native qualification record will be retained separately, including dependency installation failures and all subsequent actual test/scan outcomes. Source-level verification is not substituted for that execution.
