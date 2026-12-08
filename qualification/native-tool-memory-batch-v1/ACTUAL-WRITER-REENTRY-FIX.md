# Same actual learning writer during Tool freeze

Status: PRETEST. No Rust test or tool/model process was run by this source phase.
The parent reported the original `1f24adc3` gate's Tool role-expiry test failed
after 17.221 seconds with an already-fenced Artifact owner. That original result
remains FAILED; this change is not evidence of a successful rerun.

The source has a concrete recursive-lock path:

1. Tool Observer/Evaluator `sign` holds the actual learning sink's writer.
2. Its source callback checks the enrolled Tool Artifact owner.
3. The Artifact owner checks its namespace, whose ordinary check calls the same
   sink's `try_with_writer` again.
4. Refusal is authority uncertainty, so the Artifact owner permanently fences.
   The subsequent source postcheck reports the fence and can obscure the first
   signing error.

The new private `FileLearningWriterScopeV1` can be constructed only within that
actual signer's writer callback. It has no public constructor, clone or wire
form. The namespace requires pointer identity of the original sink Arc before
using the already-held `LedgerWriter`; it then rechecks the original root,
independent trust floor, full trust generation/digest and protected-clock
verifier. The enrolled Artifact still performs its full independent floor,
root, issuer, current owner, lineage and final time checks. Mechanism owners
keep their existing path. All original fences remain permanent on failure.

The old `sign` entry delegates to the same scoped implementation and passes the
same actual writer to its existing callback. Payload, operation identity,
signature wire, journal writes, original recovery and TTL are unchanged.
Only Tool's source callback selects the new scoped source check. No check is
replaced with a remembered success or a caller boolean.

The additional actual-owner test checks correct/wrong sink bindings and exact
legacy signature reuse. The original real role-expiry test keeps its 5,000 ms
role lifetime and all production windows. Its error ordering now reports the
original callback/freeze alongside outer postchecks before propagating them.
If that short role window cannot cover actual admission work, the next gate
must report that separately; this patch does not assume or hide such a result.
