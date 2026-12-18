# Hosted preparation, epoch 2

This prepares an executable official-function integration. It does not call
the official generator, execute a task or model, start Docker, or install any
third-party Python wheel. The 53 package versions and eight public resource URLs
are fixed before this new preparation runs.

The earlier local preparation at b5cc8c5830720dbd511af9ea9ee5d339cfcd9472
passed ten schema controls and read all 2,438 rows. Its original report, panel,
archive and dependency/resource byte files became unavailable when the executor
disconnected. EPOCH2.json preserves their observed identities and counts without
claiming those original bytes are durable. The source itself remains in #7850.

This new run must identify itself as HOSTED_PREPARATION_2. It reads the same fixed
public Parquet file using the existing source and decoder pins, freezes the same
first original-schema-valid physical row per repository, and compares the
regenerated panel to the previously recorded panel identity. Its report, runtime,
commands and timing belong to this new run. They must not be relabeled as the
original preparation, even when deterministic panel bytes match.

The complete original official Git source is verified against all 97 file blob
identities. Static parsing inspects its imports; no official module is imported.
PyPI metadata is retained for the fixed Python versions. The compatible wheel
identities and full active dependency constraints are resolved and frozen for
later review; no wheel is downloaded. Each resource is a real single GET with
its original expected status, bytes, content type and digest, including the 404
candidates. No fake response or replacement task is supplied.

The isolated Ubuntu 24.04 job has a 20-minute limit, no retry, a 60,000,000-byte
explicit-download limit and no source change permission. Python 3.12.8,
Node 22.16.0 and the repository's existing action pins are used. Preparation logs,
original responses, input/output identities and source snapshots are retained
on failure. The public Parquet input is identified by its fixed URL, length and
SHA256; it is not duplicated into the small evidence archive.

Locked Prettier checks precede the preparation. The final repository just fmt
and clean-source checks follow it. No tests or data-generation command runs after
that final format step. A later separately reviewed source epoch must freeze
these resulting wheel/source/resource bytes before invoking the real official
make_test_spec function. Actual workspace-patch production and physical
container/remote metering remain separate missing implementations.
