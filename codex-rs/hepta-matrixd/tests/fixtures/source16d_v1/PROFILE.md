# Explicit Source16d Matrix daemon

The source16d-v1 feature is disabled by default. The binary
codex-hepta-matrixd-source16d-v1 selects the retained Source16d daemon, SDK,
store and sync protocol. The ordinary daemon keeps its Windows owner
authentication, live-control checks, final-use broker, recovery and
server-confirmed approval completion.

The Source profile retains Unix-only local control and its original local-send
approval completion semantics. It does not convert its durable records into
Current authorization.

Cargo source tests use --features source16d-v1. The separate
source16d_real_synapse_e2e target additionally requires real-synapse-e2e
and the original sealed fixture. Its real-business test has no missing-fixture
skip. Compilation and ordinary package tests are not a Synapse qualification.
The binary codex-hepta-matrixd-source16d-v1-qualified compiles the same Source
main with the explicitly enabled SDK qualification failpoints for that fixture.

The original Source supplied three Linux controller modules without a complete
loader. This directory connects them using an explicit copy of the Current
verified loader and support. The loader still verifies exact Git identities,
modes, selected commit, source policy, sealed tools, offline inputs, process
ownership and teardown. Only profile target/path identities and the explicitly
required Source feature are added. Old pinned qualification policies remain
strict; a tool/dependency mismatch is an error and is not waived here.
