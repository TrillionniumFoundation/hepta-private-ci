# Post-execution review of the g002 saved-byte auditor

This review binds the actual frozen checker 33,099 B / 1f42219b3afcbabfe780ad94e37e8c28dc610ff23962b06636d16f10865dc512 and owner 12,931 B / 7ab0341ea0d650358496cc559d34135cf0b600cd2bf756ce840d92d5e92bf5f8. It does not rewrite that source, the completed audit, its outputs, or its 3,161 original checks. Root ran the unique fixed-ZIP audit successfully; this package has not rerun it.

The three peer findings were checked against the complete final immutable source bundle, not accepted merely from the earlier draft.

## 1. fdopen failure can lose its primary error

Original checker main lines 497–502 opens the archive fd, then calls os.fdopen. Its exception branch calls os.close directly before the bare raise. If fdopen and that cleanup both raise, the latter becomes the outer recorded error. This is a concrete exception-path defect, not an observed failure of the completed run.

The candidate records the fdopen exception first, closes through the already existing first-error-preserving IO.close(..., primary=True), then re-raises the original exception. A secondary close failure is retained in additional_errors. The IO dependency is unchanged and included in full.

## 2. timeout cleanup may happen twice

Original owner starts deadline cleanup at line 133. If TERM/wait(5) and KILL/wait(5) leave the direct child's terminal state unknown, the main guard fails and finally calls end_child again at line 151. That admits up to two complete ten-second cleanup sequences after the owner-relative 228-second work deadline, beyond the declared external 240-second limit.

The candidate adds a one-attempt flag and a shared cleanup deadline min(owner_start+238, cleanup_start+10). Each wait uses its remaining absolute budget. Finally does not repeat cleanup. The exit/unknown distinction remains explicit; there is no process-tree quiescence claim, no timeout increase, and no automatic retry. This bounds the code's requested wait budget; it does not promise that kernel scheduling, arbitrary blocking I/O, or final filesystem writes always complete by the external hard deadline.

The original actual run returned promptly and did not take this path. Its successful saved-Tensor result is not converted into a failure by this post-execution review.

## 3. generic reference validity did not bind three roles to exact filenames

Original reference(ref) validates schema, indexed membership, bytes and hash. work() used it for initial_current, gradient_point and accepted current_binding, but did not explicitly require those references to be the separately loaded CURRENT.g001, GRADIENT_POINT.g001 and CURRENT.g002 filenames for that arm.

The candidate adds these exact filename joins before the existing full Tensor joins. It changes no scientific arithmetic, data, row menu, PT parser or pair comparison.

For the already completed original data, this precise gap has now been independently closed using only the already pinned full metadata: all six actual filenames equal their expected role names, with their original bytes/hash references retained in SIX_FIXED_ROLE_REFERENCE_CHECKS.json. These are six additional metadata comparisons; they are not inserted into the original check count and do not claim a new Tensor parse. The original Tensor-byte audit's separate actual acceptance remains Root's evidence.

## Patch status and preservation

The two candidates and narrow diff are SOURCE_ONLY. No candidate AST/import/unit test/owner/PT/SDK/provider/model was run. The actually used source remains preserved unchanged. The complete original metadata used for the six filename comparisons is included byte-for-byte.

This package deliberately does not create another execution request or replace SOURCE_FREEZE.json. The old fixed output directory and completed invocation must not be reused. Any future use requires its own reviewed source freeze and isolated output contract, or provider-free unit qualification with explicit fixtures. No new full-ZIP audit is needed merely to test these exception paths.

The existing global result and heldout limitations are unaffected: two arm values were equal in the actual audit, and generalization claims still require separate evidence. This patch adds no training result.
