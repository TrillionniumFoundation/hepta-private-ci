# Plasticity V1 rollover boundary

Integrated profile scope: the V1 runtime and rollover discussion below describes the retained `plasticity_source16d_v1` owner. Current retains its separate scheduler, deadline and self-iteration contracts. Both descriptor parsers reject the unimplemented fields and modes; neither a byte pin nor this note supplies a cross-generation consumption contract. The historical demonstrations remain in their original Git parents.

## Current guarantees

The parameter and topology runtime owners use an owner-sampled Unix-millisecond
clock and retain a monotonic observation floor. Caller-supplied submission time
does not select the authorization time. The final admission callback runs after
proposal preparation and holds the local Running-generation lock through the
synchronous registry append and independent anchor commit. A late readiness
signal cannot reopen the existing one-way drain or fenced state.

The held proposal registries and anchor journals validate their live bytes
against the history accepted by that handle. Validation also runs for an
unchanged retry. A detected mutation or uncertain append poisons the handle;
cached diagnostic state does not authenticate the held file. Reopening a file
still requires the independently held recovery anchor and does not establish
external lineage by itself.

## V1 remains generation-local

The V1 registry descriptor supports the existing explicit bootstrap, resume and
reopen modes. Rollover creates a new registry generation. The predecessor anchor
is retained as recovery metadata; it is not a complete index of prior proposal
consumption, candidate slots or iteration budgets. The V2 proposal record format
does not by itself provide a cross-generation consumption protocol.

The host therefore does not advertise V1 rollover as a durable cross-generation
budget boundary. Pinned descriptors containing unimplemented lineage fields or
consumption-rollover modes are rejected. No missing lineage is filled with an
empty or permissive default. Existing bounded policy windows and self-iteration
owner checks remain in force; this audit does not establish a bypass of them.

The four historical `known_gap_v1_*` boundary demonstrations are retained only in
their original commit history. They are not registered in the active Agentd test
module or added to the current workflow. Their absence is not evidence that the
unimplemented cross-generation contract is closed. The retained descriptor
rejection controls exercise the implemented fail-closed boundary instead.

## Required future consumption contract

A future contract needs an independently provisioned full policy and lineage
root, stable batch identities, and a durable consumption/reservation index that
survives process restart, registry rollover and trust-root rotation. Its state
transition must bind the predecessor, new generation and acknowledgement before
reporting success. Recovery must not silently forget consumed identities,
refund reserved slots, or evict required history. A policy digest authenticates
the complete policy bytes; it cannot substitute for those bytes or for actual
consumption history.

The canonical iteration wire adapter preserves the full bounded envelope and
authenticates a Generator submission against a separately trusted host policy
pin. It is not a live iteration dispatcher, path sandbox, selection authority or
production installation path. Those current-owner integrations remain separate
work with their own final-use revalidation requirements.

## Qualification scope

The current defensive controls cover descriptor rejection, held-file integrity,
final clock validity and Running-generation admission. Unix lifecycle controls
are explicitly platform-gated. Historical test counts and known-gap assertions
are not counted as passes for this integrated source. Current qualification is
recorded against its exact combined source tree and original test profile.

Original source history: `4b1e3757631333ee92841277bef00766d79c70fa` and its retained
parents, including the retry-integrity correction
`7259311445987529ae1479d652b239ae5f793509`.
