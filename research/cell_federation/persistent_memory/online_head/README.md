# Fixed-feature online head learning

The current derivation is [DERIVATION_V2.md](DERIVATION_V2.md).
The first version and both independent reviews are retained in history/ and
reviews/. DERIVATION_SOURCE_BINDINGS_V1.json binds their original bytes.

## Mathematical scope

For a fixed actual feature map, target projection and epoch anchor, the note
derives exact sufficient statistics, a unique ridge solution, recursive inverse
identities, disjoint shard merging, sample removal and integer arithmetic bounds.
The anchor is added once on merge. Removed identities remain tombstoned.

The bounded profile has at most 256 hidden coordinates, 16 output bits and 4096
lifetime sample identities. Its 596256-byte maximum covers packed integer
statistics only. Identity storage, process memory and communication are separate.
Integer head quantization and the exact candidate objective are explicit.

## Runtime boundary

A maintained inverse update has quadratic feature-width cost; a fresh Cholesky
solve has cubic cost. Runtime reports must identify which method actually ran.
This derivation supplies neither a Replay grant nor adoption authority. Source
ownership, revocation, risk accounting and candidate admission retain their
existing owners. Fixed-row removal does not establish complete encoder or
downstream-model unlearning.

Different targets at the same feature vector can leave irreducible error.
More observations or successful weight edits alone do not establish held-out
user utility, representation learning or a new foundation model.

## Evidence

These versions and reviews are mathematical/source artifacts. This publication
performs no new training, inference, native Cell execution or test. Runtime
implementations and measured controls are tracked separately.
