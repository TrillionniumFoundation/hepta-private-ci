# AWS credentials-login compatibility patch

This directory preserves the crates.io `aws-config` 1.12.0 package under its
Apache-2.0 license. `HEPTA_SOURCE.json` records the original archive checksum,
Git source revision, and every original file checksum. `Cargo.toml.orig` remains
upstream source, while the normalized `Cargo.toml` is the build manifest.

The local patch advances P-256 from 0.13.2 to 0.14.0 so Cargo resolves the fixed
RustCrypto crypto-bigint line. AWS credentials-login stays enabled. The only
runtime adaptation uses the renamed SEC1 conversion trait and rand 0.10's
fallible OS-seeded StdRng. ES256 remains randomized; RNG failure is propagated
as a login error. Existing JWK/PEM tests remain, with a signature verification
and tamper rejection regression added. No advisory ignore is added.

This is a Hepta compatibility patch, not an upstream AWS release. Remove it when
a reviewed upstream AWS package uses a fixed cryptography dependency graph.
The workspace Cargo.lock and MODULE.bazel.lock identify the actual graph.

`HEPTA-repository-format.patch` records the separate, mechanical repository
Rust formatting pass. Apply the compatibility patch first, then formatting.
The manifest records both patch hashes and final original-file hashes.

## Complete login qualification

The upstream test fixtures are restored from the same AWS source revision as
the packaged crate. HEPTA_TEST_DATA.json records their Git tree, modes and all
235 file checksums. HEPTA-login-port-tests.patch follows the two patches above
and adds nine retained login/DPoP regressions, including signed refresh, cache
persistence, refresh failure and expiry-throttle behavior.

Run the complete suite from the repository root on Linux with Python 3.11+,
the repository Rust toolchain, just, and cargo-nextest available:

~~~sh
python3 scripts/qualify_aws_config_login.py --output /absolute/new/output
~~~

An optional --target-dir /absolute/external/cache reuses Cargo build artifacts.
The output directory must be new and outside the checkout. The script copies
the exact vendored source into it, uses the frozen standalone lock and original
test timeout/retry policy in qualification/aws-config-login, compiles and
lists all 270 tests, then invokes the repository's just test entry for all
269 nonignored tests. Upstream's network-dependent real_dns_lookup retains
its original ignore attribute. All nine ported regressions are included.

The script checks the complete discovered and JUnit test identity sets,
retains commands, logs and the executed binary, and detects source,
configuration or binary changes during execution. A separate ordinary consumer
with no development dependencies establishes the production graph; all its
selected external coordinates must match the workspace lock. Its frozen lock
is production-Cargo.lock in the qualification resources. Reviewed standalone development
coordinates are listed explicitly; the old optional HTTP/TLS graph must stay
unselected. Three unrelated Git patches are omitted only after proving they
are absent from the actual selected dependency graph. This qualification
covers the Linux default/login feature graph; it does not claim other
platforms or feature combinations.
