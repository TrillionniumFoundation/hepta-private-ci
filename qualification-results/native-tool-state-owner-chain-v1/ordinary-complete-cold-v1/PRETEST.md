# Complete ordinary Tool cold history

The new cold reader takes the current signed registry from the original enrolled
owner, finds every registered generation in this closed linear profile and
refuses fallback from an ineligible leaf. It loads each complete Policy manifest
and payload through the actual snapshot/payload reader, not an untrusted path or
reconstructed state. There are at most 64 generations and 64 MiB of complete
manifest/payload/proof input; a missing or oversized ancestor fails closed.

Every derived generation must bind the full prior/output transition proof, exact
Dataset digest, complete original V2 ancestor descriptor and prior manifest.
The original prior registry must be an actual prefix of today's signed registry;
its retained snapshot and parent payload are reopened and fully verified. The
complete original proofs remain available, with their historical signatures and
costs; this codec does not mint current role or execution authority. Each
ancestor's withdrawal/eligibility is checked and all time windows are checked
again after the full decoding and final protected clock read.

The original old native run used a V1 source proposal. Its complete history codec
still accepts and preserves that real historical evidence. It cannot claim the
new V2 full-ancestor source contract, and the ordinary continuation path refuses
to silently upgrade it. The new test fixture is the exact 1,227-byte old root
manifest (SHA 120ce0ba0cf2941949007268c0ddf0bd620a4cfa8fa0a3f3d0ce23d238afeb14)
read from the fully verified original archive; conversion to the new manifest
storage envelope happens explicitly in a data-only test.

This phase is PRETEST. The real-owner authored-root test now exercises the
complete cold reader and payload-tamper rejection; the historical-pin test
checks every prior manifest field and rejects V1-to-V2 relabeling. Positive
derived cold continuation awaits a genuinely new V2 admitted worker execution
in root's isolated gate. No old worker, Tool call or held-out cohort was rerun.
