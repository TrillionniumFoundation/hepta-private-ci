# Decision to Replay identity binding — draft layer

Production Decisions bind policy-context support, while a Memory Replay grant binds a source owner/revision/content. Those are different commitments. This layer preserves the original signed Decision and verifies a separate exact Generator-attested relation to the authorized Replay source.

## Published source scope

Four source files: the relation verifier, six regression cases, the Agentd module/exports, and the required read-only Memory consumer() accessor. The accessor only returns the consumer already authenticated in the owner-produced source-use value. It creates no permission or signer. The three helper files add 799 lines and the necessary accessor adds 5: **804 source lines**. The implementation and each test module remain separate. No dependency or feature flag is changed.

The base is #7506 / a679b4e66d102b004f54533893b50f3fa1d55a00. The base Agentd lib blob 3b81714dacc07b9ec37785793ff17865b73e9225 was checked against GitHub and the local exact Git object. Applying only one module declaration and five exports plus a blank line produces the frozen lib exactly; no later exports were overwritten. The Memory preimage and the getter-only final delta were checked byte for byte.

## Evidence and exact qualification scope

- Isolated real Memory/LedgerWriter relation tests: **6 passed, 0 skipped**, with all failed setup/compile/formatter attempts retained.
- Subsequent full Agentd compilation with the native owner stack: **14 successful executions covering 12 distinct cases**, plus 1 existing ignored case. Six are the relation regressions; one is the additional bound-training/publication case; two existing product tests appear in two binaries. TEST_OWNERSHIP.json preserves every name and binary, so repeats are not counted as new coverage.
- The final relation implementation and read-only getter are byte-identical to that native stack. Its test file includes an additional training test module; the exact delta and both hashes are recorded. The native Agentd lib also contains actor exports absent from this minimal layer.
- The native 7-case owner test log is additional context for the future native layer (219 tests were excluded by its explicit filter), not proof that this four-source minimal layer was independently executed.
- The initial isolated test used a generated facade and a syntactically equivalent getter without its later documentation. Standard assertion imports were then tested in the full native context. The draft minimal layer awaits its own repository CI; no combined-stack result is relabeled as a standalone minimal-layer gate.

HELPER_FREEZE.md and helper-freeze.json are retained unchanged as historical records of the original three-source isolated stage. Their hashes and timing boundaries remain intact. This README and PUBLICATION_MANIFEST.json describe the four-source published layer.

Full raw logs, including failures, are in qualification-logs.tar.gz; qualification-log-members.json records every original member hash. Native command/source identity records are under native-context/. The logs use test keys and test source content; they are not external user authorization, proof of user benefit, training-quality improvement or Chain reward.

## Reconstructed capture map

The capture map is explicitly reconstructed after loss of the original scratch environment. It retains 38 recoverable identity entries and recovers 34 exact historical source files. It does not claim recovery of the original 70-file catalog or original report bytes. The two unavailable old artifacts retain only their historically recorded hashes. The actual 34 recovered sources are archived with individual hashes under capture-reconstructed/.

## Remaining native composition boundary

The receiver must obtain current owner-read Replay access and records from the same activated ledger, retain the complete signed relation set in candidate lineage, and revalidate current source and trust before train/publication/load/use. Historical publication recovery must report an exact prior ACK inside a current-use rejection, never mint a new model handle. No external-agent capture producer, independent Observer, current adoption authority, SFT/foundation-model improvement or settlement is created here.
