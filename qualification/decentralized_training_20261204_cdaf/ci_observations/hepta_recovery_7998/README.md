# Published recovery CI: observed infrastructure failures

This readback concerns recovery PR #7998, exact commit
`da959a4f229bf042310cef10e2827edfb453464a`, and
[blocking-ci run 47290220774](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47290220774).
It reads completed logs and does not request any rerun.

All nine failed jobs' complete decoded UTF-8 logs are retained as deterministic
gzip files, with decoded and compressed sizes and SHA-256 values in
[API_OBSERVATIONS.json](API_OBSERVATIONS.json). Together they contain 2,688,575
decoded bytes and occupy 313,280 gzip bytes.

Eight jobs report a remote-execution failure while pulling the configured
OCI execution image: Docker Hub returned HTTP 401 for the pinned manifest
`sha256:0a8e56bfaa3b2e5279db0d3bb2d62b44ba5e5d63a37d97eb8790f49da570af70`.
These include SDK build, Linux GNU/musl tests, Linux release and Clippy, and
Apple Silicon release/test/Clippy. The Intel macOS test job instead failed
repository dependency fetching because `remote.buildbuddy.io` could not be
resolved. The retained error messages identify these failure sites; absence
of a Rust error code is not evidence that all source would compile once the
infrastructure is available.

The original workflow also records successful source selection, spelling,
blob-size policy, branch/contract metadata, Python SDK, repository checks,
native path checks on all three platforms, cargo-deny, formatting, and the
Windows release, Clippy and four test shards. The separate architecture and
V8 canary workflows succeeded. The root report distinguishes those results
from this overall failed blocking workflow and from the independently retained
128-test package qualification.

No image digest, registry permission, CI gate, required job or compiler rule is
changed to hide these failures. Restored infrastructure and actual checks on
the final composed source are still required; this observation does not grant
whole-workspace or cross-platform qualification.
