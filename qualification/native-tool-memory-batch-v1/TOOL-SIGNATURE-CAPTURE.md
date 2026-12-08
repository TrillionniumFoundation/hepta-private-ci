# Retain original Tool signatures before current refusal

PRETEST; explicitly depends on parent commit `ee03eefb6` and its existing
`CapturedLearningSignatureV1` / `sign_captured_in_writer_scope` implementation.
This phase does not replace the shared signer, alter TTL, perform a retry, or
run Rust/tool/child tests. Parent's earlier FAILED gate is unchanged.

The Tool Observer and Evaluator now consume the actual captured signer return.
They put its full original signature in the Tool freeze report before applying
the returned current result. A failed current or journal check cannot leave an
apparently absent signature merely because raw `sign` discarded that capture.
The call-attempt/capture-return/current-result fields are separate. No capture
returned means actual signing/durability is UNKNOWN, not zero signing.

An original signature in this report does not assert that `SIGNED.json` became
durable. On failure, the report explicitly retains UNKNOWN durability and the
original intent's reconciliation obligation. A failed Observer prevents the
Evaluator call. A failed Evaluator retains both originals but creates no usable
Frozen Dataset. Existing source postchecks still run and all current use fails.

Two PRETEST actual-owner fixtures replace only the selected role's journal
after the real `key.sign` and before the signer checks/persists `SIGNED.json`.
They check the returned original's cryptographic signature and payload digest,
the retained exact INTENT/PAYLOAD, absent SIGNED file and untouched replacement
directory, complete failed status and no Frozen Dataset. They do not call the
signer again, issue a new role/grant or claim the fault ran in an older epoch.
