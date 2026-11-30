# Cross-owner fixture: inspect bytes after normal owner close

## Problem and scope

The complete CrossOwner draft at d5848a6e4a87743329460155270321d430cf6b62 (#7558) read four Ledger/witness files with independent fs::read calls while their actual owners still held exclusive locks. This Linux-tolerated pattern is incompatible with Windows mandatory file locking, as independently observed in the earlier historical-receipt fixture. This change fixes three test-source files only. It changes no production API, lock, grant, signer, trust rule, source authorization, effect boundary or deadline.

This is a source-confirmed portability defect in the CrossOwner fixture. The local result below is a Linux real-component regression, not a claim that this new CrossOwner head has already passed Windows CI.

## Preserved byte assertions

After the fixture's original A/B records and dataset receipts are created, and before any prepared preview pins an owner Arc, each sole writer is closed. The fixture reads its original Ledger and witness bytes while those files are unlocked, then cold-recovers the original witness and Ledger using the exact acknowledged anchor and the retained original ActivatedLearningTrustV1.

The recovery compares complete records and witness frontier with the pre-close values. It does not sign a new distribution, change the trust epoch, create a replacement Ledger or grant new source permission. The subsequent reuse binds the recovered sole owners.

At the end of each byte-preservation control, every prepared preview is explicitly dropped. Consuming the fixture drops the recipient policy, asserts that each A/B owner Arc has exactly one remaining reference, closes both writers, and reads all four original files. The complete byte maps still compare equal. A retained owner causes an explicit test failure; no error or assertion is skipped.

The three controls retaining these exact-byte checks cover successful separate-grant reuse and B revocation, validly signed identity substitutions, and current training-dataset withdrawal while the historical publication ACK survives.

## Actual validation

The original eight CrossOwner component cases ran against real SQLite Memory, durable Ledger/witness owners, the artifact owner, sealed evaluation and opaque selection: **8 passed, 227 filtered**, command exit 0. All 23 source identities were unchanged during that gate. Test keys, grants and deterministic evaluation data remain explicit synthetic qualification inputs; they do not establish real users or learned utility.

Scoped just fix exited 0. Its two unrelated inherited proposals were saved with before/proposed hashes and restored exactly. Canonical just fmt then ran in a Git projection containing the three exact canonical preimages and canonical formatter/configuration, with all three target source paths dirty. It exited 0; formatting changed two fixture files and left the assertion file unchanged. No behavioral tests were rerun after formatting. Tested and final hashes are separate in SOURCE_IDENTITY.

The independent local execution contains the exact c3b native owner cache repair as context. That separate repair is not added to this three-source draft, whose canonical parent remains d584. There is no claim of a full combined CI gate at the draft head.

## Size and next checks

**3 test-source files, +120/-29 lines** by the archived Python diff. **8 evidence files** are counted separately. Actual Git numstat is checked at publication.

All three changed modules are test modules. The repository's 500-line production-module target explicitly excludes tests; the earlier #7558 report's wording suggesting a 500-line test exception was inaccurate. The larger nonmechanical #7558 change still requires the separately planned reviewable stages.

Actual Windows CI must execute this candidate before its Windows-specific portability blocker is marked closed. Cross-database revocation atomicity, native CrossOwner actor integration, external-user FinalUse and useful-work settlement remain separate work.
