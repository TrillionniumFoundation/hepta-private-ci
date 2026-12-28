# Canonical admission custody after the typed entry extraction

## Finding

The original protected-function check named
`AgentdState::start_canonical_intelligence`. In the reviewed
`0a5496dfed0ce22b8c77bbb53c614002dfc4e9db` source that function is now a small
typed publication entry: it rejects a foreign host identity and awaits the
private source dispatcher with `CanonicalRunStartSource::Published(published)`.
The existing private dispatcher retains the original canonical preparation and
owner execution. Its fixture alternative and the raw-record fixture entry are
both gated by `#[cfg(test)]`.

The full sequence remained in `start_canonical_intelligence_source`:

1. Move the original physical or invocation custody into the semantic branch.
2. Take the minimum of the already frozen preparation deadline and the original
   invocation context deadline.
3. Start retained owner work with that deadline and a moving closure.
4. Finish the actual semantic owner work with the original work/input/context.
5. On Unix, finish registered software work before releasing custody.
6. Drop the entire custody value only after those actual synchronous operations.

The physical-only branch separately retains its original custody and cutoff
through its observed-owner completion. The source also preserves the current
RunStart trust/generation checks, qualified provider selection, actual Cell
predecision handoff, and the no-composition fail-closed paths. No execution code
is changed in this patch. This is a proof target mismatch caused by the existing
extraction, not restoration of a deleted runtime guard.

## Proof change

The original six markers and their order are copied **unchanged** to the actual
private dispatch function. An independent rule now protects the outer typed
entry: host identity comparison, rejection, the exact Published handoff, and its
await. Identity validation and the handoff must be top-level code, and the
handoff must be unique. A raw-record or test-fixture handoff cannot satisfy it.

The scanner, all 93 privileged boundary rows, product caller sets, independent
authority inventory, source roots, ignored paths and the other 173 protected
rows are unchanged. This does not grant any retained orphan a product entry.

The new source-closure tests also check the six-marker order within the actual
semantic branch, using the original parser and order checker on that source
slice. This is necessary because a later physical branch has its own
`drop(custody)`: a function-wide search alone could borrow that marker after the
semantic drop was deleted. The positive test is part of normal B4 unittest
discovery, so this narrower check applies to the repository's actual source.

## Counterexamples and results

Nine new test methods exercise the original source and 16 mutation cases:

- Remove or invert the foreign-host comparison.
- Delegate before rejecting a foreign publication.
- Restore a raw-record fallback or substitute the test-only Fixture path.
- Hide the only Published handoff in an uncalled branch or async closure.
- Remove/replace each original custody, deadline, retained worker, semantic
  completion, registered-software completion, or drop boundary.
- Put the deadline text only in a comment.
- Drop custody before the semantic completion.
- Delete the semantic drop while leaving the later physical drop intact.

All 16 mutants are rejected. The current source passes. Together with the
original 46 caller-verifier unit tests, **55 tests passed**. These ran in a
finite temporary copy containing the exact snapshot state and original
verifier/dependency blobs plus the candidate manifest and new tests. They are
Python source-proof tests; no Rust runtime execution is claimed.

Every original protected row was also checked independently against immutable
snapshot sources with the candidate manifest: **174 of 174 passed**. Before the
patch, 173 passed and only the state entry's outdated function binding failed.
The exact original six-marker sequence, all unrelated protected rows and all
boundary/inventory data were compared programmatically with the snapshot.
The detailed result, source identity and test output are retained in
`canonical-custody-proof-validation.json`.

The complete repository caller proof remains blocked by the separately audited
retained owner implementations. This increment closes this specific source
refactoring mismatch without changing runtime semantics or hiding those other
failures.
