# Remaining stages from the actual #7558 source

## Stage 1: implemented here

cross_owner_terminal_relation.rs owns CrossOwnerTerminalReuseBindingV1, SignedCrossOwnerTerminalReuseV1, the canonical payload function, for_candidate, and the source/publication commitment helpers. Its four-file independent gate is recorded in RESULTS.

## Stage 2: current owners and immutable provenance

The remainder of cross_owner_terminal.rs supplies CrossOwnerTerminalRecipientPolicyV1, CrossOwnerTerminalReuseRequestV1, PreparedCrossOwnerTerminalReuseV1, prepare_cross_owner_terminal_reuse, with_owners and the real millisecond/microsecond clock. cross_owner_terminal_validation.rs verifies the full original dataset receipt, source relation certificates, publication ACK/current view, current B source, sealed qualification, opaque selection and every signer at the final owner-local boundary. shared_terminal_cell.rs adds only the original dataset receipt getter.

This stage must import Stage 1 types instead of retaining duplicate declarations. None of its authorization checks may be omitted to make a smaller patch. Its two-owner locks and current-source/current-trust checks form a coherent authorization boundary; a partial validator must remain private and must not expose an admitted object. A subsequent independent source/test gate is still required after the actual refactor.

## Stage 3: pinned preview and component regressions

cross_owner_terminal_preview.rs pins the exact original payload and consumes only a fully prepared/current owner view. Its cache is removed before asynchronous revalidation and remains unavailable on failure. The existing full component controls live in cross_owner_terminal_tests.rs plus fixture, owners and evaluation support modules. The separately published #7576 fixture correction closes actual owners before exact file-byte reads and cold-recovers the original witnessed trust.

Those fixture modules are explicit synthetic qualification inputs and are not live independent users. Their larger test size must be counted in the nonmechanical diff, although the 500-line production-module target excludes test modules. Current read-only preview remains DENY_ALL.

## Stage 4: actual native owner composition

The separately executing native stage adds a bounded host-only recipient configuration to the existing sole owner, an owned native/CrossOwner resident enum, opaque slots, and a distinct prediction reply retaining B provenance. It keeps take-before-await and actual Fleet admission at final consumption. Capture's canonical #7569 inputs and current Memory window checks are being tested in an exact combined source epoch.

The first native epoch's twelve cases are not this four-source stage's gate, and the separate Capture/public-driver results must not be added to them as if one combined code version passed. Final runtime publication and its exact combination evidence remain separate.

## Unclosed boundaries

No stage here creates production signers, source grants or external-user feedback. Cross-store atomic withdrawal needs an owner lease/version/commit fence beyond repeated reads. Actual independent B FinalUse and useful-work settlement need the corresponding genuine authorized evidence. The in-process two-owner preview is not a cross-host network deployment.
