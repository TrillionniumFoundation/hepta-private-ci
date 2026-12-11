# Native turn record, separate dev owner, and Worker qualification

This frozen stage qualifies product commit
`5cb7302ff404aa8df0421d9109ffd6f11b8b4f64`. Product changes are already separated
into reviewed source and test stages. This qualifier edits no product Rust.

## Exact scope

Run the same seven complete packages as the original native CLI qualification:
Neuron, Agentd, Skills, PTY, HTTP client, Worker host, and Memory. There is no
test-name filter on the complete run. Every active identity in the actual
full nextest inventory must appear exactly once as passed in original JUnit.
The complete inventory must retain the exact 13 original ignored identities
and four explicitly ignored owner fixture identities. All 31 required cases
must be active and pass. None of these counts substitutes for the full run.

The original 13 identities are `SOURCE_DERIVED_DEFAULT_UNIX`, obtained from
443 Rust and seven TOML files at the original source. The old run recorded
1207 passed and 13 skipped, but neither its JUnit nor binaries-only inventory
retained each skipped identity. This new stage records the actual full
inventory and compares every identity. An ignored child entrypoint can still
be invoked by a parent; an ignored identity alone is no execution claim.

Then execute exactly three distinct parents from the same frozen test binaries:
the original cross-UID owner RPC parent, the real owner/Agentd write-and-revoke
parent, and the wrong-initial-cut parent. Their exact identities are hardcoded
in the reporter and frozen in `INPUTS.json`. Each must pass once, with zero
failures and two filtered siblings. The original parent checks four child
invocations. The two new parents use an isolated fixture owner and synthetic
record inputs. Root-owner helpers run only in the explicitly selected hosted
qualification job; no private operator host execution is part of this stage.

## Preserved gates

Retain the original two test threads, zero retries, per-test deadlines,
2700-second command bounds, and 90-minute matrix job bounds. The seven-package
test run and three explicit parents all precede `just fix` and `just fmt`.
No native test runs after those final source tools. Any failure, changed
source, changed executable, missing result, or unresolved cleanup fails the run.

Build six actual production executables and enumerate all seven packages.
Bind the nextest package identities, test binaries, and explicit-parent working
directories before the first native test. Freeze every test executable plus
the six production binaries. Preserve all hashes and sizes; retain actual
issuer bytes under the original 4 MiB bound. Other executable bytes are not
archived. Preserve selected raw sources, the changed protocol dependency,
original logs, JUnit, full inventory, command intents, and cleanup state.

The unchanged temporary-root helper has eight controls. The reporter has
24 actual pure controls, including duplicate and substituted explicit parents.
Those controls passed during preparation; they execute no native test,
owner, model, or HTTP request. Real native qualification is NOT_RUN at freeze.

## Interpretation

Worker tests exercise an actual controlled-provider CLI and sealed receipts.
Separate physical fixtures exercise actual owner Bootstrap/Begin/Check/Ack,
concurrent Agentd writes, revocation, and cold Provisional Memory reopen.
They do not yet test a live Worker combined with the configured external owner.
Receipt checksums are consistency checks, not independent owner authority.

This stage grants no Replay, training consent, teacher correctness, semantic
adapter quality, continual-learning benefit, useful-work payment, or foundation
model claim. Authority remains `DENY_ALL`; the scientific blockers stay open.
