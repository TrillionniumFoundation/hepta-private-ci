# Canonical CrossOwner relation material: independently compiling first stage

## Exact scope

This is the smallest implemented stage extracted from the complete #7558 review draft. Its canonical parent is 6d36b5305bcf3afe24b6096cbcc962bbd5575a6e (#7541). It introduces the immutable relation material, the four existing signature slots, canonical encoding, and for_candidate derivation. Construction validates shape and derives commitments; it does not verify those signatures or grant current source use, adoption, selection, model loading, effects, FinalUse or rewards.

The full relation commits the original artifact, payload, training dataset and source use, the distinct recipient source use, manifest/publication/storage/trust identities, B qualification and selection, and the exact FinalUse binding obligation. No original Decision support is replaced.

**4 source files, +379/-0 lines** before publication's actual Git check: 193 production additions (new 188-line module and 5 module/export lines), 186 test additions (new 183-line test module and 3 registration lines). Evidence files are counted separately. No Cargo dependency or lockfile changes.

## Real independent gate

The workspace source projection removed all seven later CrossOwner modules and reverted lib, candidate cell and all three native cache files to their exact canonical 6d Git blobs. The isolated working directory retains its original a5a projection HEAD; this is not falsely presented as the canonical Git history. SETUP and the complete gate source manifest record the boundary. The first stage does not rely on the later private dataset getter, full CrossOwner adapter, native CrossOwner owner, Capture, or sibling c3b cache repair.

The actual gate selected three cases: **3 passed, 227 filtered**, source identities unchanged. They exercise the already activated real learning verifier with explicit test keys:

- Every one of the 18 relation commitment dimensions changes the signed message. The original signature is refused, while a freshly signed positive control verifies.
- Variable-length subject/destination boundaries cannot alias; a changed domain or wrong role is refused. The existing inclusive signature endpoint verifies and one clock tick after it is refused.
- Missing digest commitments and empty, oversized or NUL-containing destination/subject strings are refused before signing.

The for_candidate body is compiled in this independent layer; its opaque candidate/evaluation composition remains part of the later component stage. These three tests do not establish real user data, independent user gain, model learning, or CrossOwner admission.

Scoped just fix exited 0. Two inherited proposals outside the four paths were archived and restored exactly. Canonical just fmt exited 0 in an exact-preimage Git projection with all four target paths dirty or untracked. It only removed a final blank line from the production module and formatted the new tests. Test-time and formatted hashes are recorded separately. No tests were rerun after formatting, and this layer does not claim a full-stack CI gate or inclusion of the separate native owner lint repair.

## Preserved unsuccessful attempts

The first command compiled but selected zero cases because the filter used an assumed module path; nextest exited 4. The next command selected the actual three cases and returned two passes and one failure (including its configured retry): the test incorrectly expected failure at expires_at. The existing signed_evidence.rs uses now > expires_at (canonical Git blob 979019c0a447e0c7e61a730024d31e4e0873524b). Only the test was corrected, adding an explicit success control at the original endpoint and refusal one tick later. Production expiry semantics were not changed.

All raw logs and tested-source epoch bytes are retained in the lossless archive. The final test launch initially had an unknown acknowledgement; inspection reported no terminal identity, and reconciliation used the identical original key and arguments. The resulting actual run is distinct from the failed filter and failed assertion epochs.

## Relation to the larger draft

This branch is a staged replacement for the first part of #7558, not a claim that #7558's total diff shrank. Do not apply both declarations unchanged: the later owner/validation stage must import these canonical types and remove the old duplicate definitions. The complete #7558 remains available as an integrated review specimen. STAGING.md maps the remaining code and behavioral gates.

Memory instantaneous revocation across databases, actual native CrossOwner serving, external B FinalUse, real-user learning benefit and useful-work settlement remain outside this first stage.
