# Current Chain publication path: exact constraints and closure route

Reviewed on 2026-12-29 against `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`.
This is a source-lineage and publication-workflow review. It does not analyze
cryptographic algorithms or claim cryptographic qualification.

## Finding

The repository does contain a real **reviewed source checkpoint → direct metadata
child** publication design. It is not a general permission to publish a new
arbitrary source delta. Its current V11 guard accepts an exact finite transition:
the fixed V10 commit, exactly eight source paths, exactly 645 covered entries,
and exactly two metadata files in the child. The new shared-risk patch changes
forty files relative to the requested integration candidate. Honest independent
review of that patch cannot change the current guard's allowed parent, path
roster, source identities or metadata-child restriction.

We found no named-human reviewer field, maintainer signature field, or external
signature verification in the examined publication receipt schema. It would be
incorrect to invent a requirement for an unavailable maintainer signature.
The observed blocker is the repository's explicit finite source-lineage policy
and current candidate identity. Separately, AGENTS prohibits self-approval and
guard bypass; any normal GitHub protection requirements still apply. Repository
rules outside the inspected source were not established by this review.

## Exact evidence

| Source | Constraint |
| --- | --- |
| `.githooks/pre-commit`, all three lines | Runs `bash scripts/project-preflight.sh --staged` |
| `.githooks/pre-push`, all three lines | Runs the same preflight with `--push` and the remote/destination |
| `scripts/project-preflight.sh` | Default `--dev` and explicit staged/push modes are separate; a dev pass does not replace publication checks |
| `scripts/ci/project_boundary.py`, lines 181–189 | V11 predecessor is `7f00287d4b0a1a6af9bc55d33b002afc1de5556c`; 645 entries; exact eight-path delta and fixed donor blobs |
| Same file, lines 284–332 | Source checkpoint must be a direct child of the fixed predecessor; source path delta must equal the roster; metadata child must have that checkpoint as its sole parent |
| Same file, lines 310–321 | At a source checkpoint, staged changes must be exactly the two metadata files. At a committed metadata child, the staged index must be clean |
| Same file, lines 409–412 | Future publication markers with version greater than 11 are explicitly refused |
| Same file, lines 598–653 | Previous envelopes/rows remain exact; count, delta and donors are bound; current guard bytes must equal selected source; V11 invokes the direct-child rule |
| Same file, lines 238–281 | Receipt kinds are actual test-log digest, observation without raw log, or manual static delta review, with exact identity, scope and limitations |
| `scripts/ci/check_pq_current_source_successor_v11.py`, lines 190–211 | Current review schema binds rows, checkpoint and receipt identities, without a named signer field |
| Same checker, lines 435–480 | Full checker requires externally provided expected head/tree/manifest/review/delta identities; structural-only success remains HOLD/NO-GO |
| `AGENTS.md` | Preserve current integration candidate and concurrent work; no force push, self-approval, protected-main bypass or activation; use ProfHepta through HeptaRuntime for GitHub writes |

The V11 manifest names source checkpoint
`a8562799d45864ad623a170c8d6890438207179b`
with tree `f7feb5bba8f3102b92bf93596a29cfa088e8c1e7`.
Its local commit header confirms its sole parent is the fixed V10 commit.
The requested current candidate `1537e4bf38af4a87c8039b297b7e465dbbd2f37c`
has parent `d1fee06309a19984e4d97a984bf9c2abb581cb5e`, not that V11
source checkpoint. This is read from the actual commit header, without rewriting
history. Complete ancestry traversal was unavailable in this partial clone
because the `d1fee063…` object was absent; no broader ancestry result is claimed.

The unchanged baseline and changed candidate both return exit 2:

> project boundary failed: PQ source preflight: current metadata commit is not direct reviewed source child

The default dev preflight passes its 26-package graph. The new selected
behavioral controls pass 149 tests. Neither observation grants publication.

## Why simple reconstruction is insufficient

Creating a new source checkpoint on top of `1537e4b…` would fail the direct
fixed-V10-parent condition. Rebuilding on fixed V10 while adding our forty files
would fail the exact eight-path condition and would discard the requested
current candidate's intervening work. Adding the forty source files to the
metadata child would fail the exact two-metadata-path condition.
A freshly written V12 manifest alone would fail the unknown-future-marker rule.

Changing the recorded checkpoint name, copying another branch's review text,
or obtaining an agent review cannot alter these facts. We did not do any of
those things. We also did not bypass hooks to create an otherwise rejected
commit.

A historical sole-plan entry instructs rebinding a distinct published runtime
identity and rerunning gates after environment recovery. That entry concerns
the specified 2026-11-12 checkpoint and explicitly forbids inheriting earlier
qualification merely from equal trees. It is not a current V11 waiver for a
different parent or a larger source delta.

## Concrete permissible closing path

1. Keep the complete research source, proof, retained failures, fresh tests and
   cumulative patch on the authorized Hepta research branch for review. This
   is the currently executable publication route for these artifacts.
2. Recover a complete exact Chain object/material checkout and current
   repository-controlled publication instructions. Our sparse checkout lacks
   some original blobs; its failed `write-tree` is recorded. Do not claim a
   full source-tree/native qualification from a partial index.
3. Have the publication-policy owner establish an explicit supported successor
   route for the actual current candidate and reviewed finite delta, preserving
   old envelopes and qualification refusals. That can be a newly reviewed
   version with explicit anchors, complete path/receipt coverage, exact source
   checkpoint and metadata-child rules, and negative transition tests. It is a
   real policy/source change, not a command-line workaround or silent fallback.
4. The implementation author and actual independent reviewer can supply
   truthfully scoped source/test receipts to that route. Their review is
   useful evidence; it does not itself approve a new guard or confer a signer
   identity that the repository has not assigned.
5. Run the newly applicable gates on the exact committed source, including
   required Cargo/lockfile/native/Clippy/format and negative controls. Publish
   through the existing authorized channel and candidate process after the
   actual checks admit it. No force push, gate disablement or qualification
   relabeling is needed or proposed.

This task explicitly forbids changing gates before root review. Accordingly,
steps 2–5 above describe the remaining repository integration work; they are
not reported as completed. No specific mandatory human signature is asserted.
No Chain commit or push has been made.

## Source links

All links are pinned to the inspected baseline.

- [AGENTS.md](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/AGENTS.md)
- [Publication guard](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/scripts/ci/project_boundary.py)
- [V11 checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/scripts/ci/check_pq_current_source_successor_v11.py)
- [V11 source manifest](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/config/pon/pq-current-source-successor-v11.json)
- [V11 review ledger](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V11.json)
- [Pre-commit hook](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/.githooks/pre-commit)
- [Pre-push hook](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1537e4bf38af4a87c8039b297b7e465dbbd2f37c/.githooks/pre-push)
