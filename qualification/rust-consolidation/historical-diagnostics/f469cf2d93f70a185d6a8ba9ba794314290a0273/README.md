# Historical Rama DNS boundary regression

This directory preserves the exact regression from source commit f469cf2d93f70a185d6a8ba9ba794314290a0273 and branch automation/3322-rama-bazel-cargo-patch-regression-20261023-0144.

## Original contract and observed result

The original test requires the local rama-dns 0.3.0-alpha.4 Cargo patch, its vendored BUILD file, selective Bazel exclusions, and the then-current explicit i18n-config workspace member.

The unmodified test was executed with Python 3.14.3 on the isolated actual c175e6162b587e05a8a8632332c53480ff9ebedd candidate tree 763c288ddb995d0831c152a4a771e9b556834160. It ran one test and returned exit 1 with one error, KeyError: 'rama-dns'. The source and every declared input were unchanged before and after execution. The failure is retained; it is not a passing qualification.

## Current replacement

At review base c802bf9f152a2796a33042cdb95e5265ebc55a1f, Cargo.lock resolves registry rama-dns 0.3.0; the old alpha.4 patch and directory are absent. MODULE.bazel consumes the current Cargo manifest and lock and retains explicit Rama build-script configuration: GNU target headers, exec-platform libclang, and the Windows GNU dnsapi link patch. The checked-in Bazel lock records rama-dns_0.3.0.

The current Cargo workspace no longer lists third_party crates as explicit members, and .bazelignore deliberately excludes the third_party subtree. Restoring the obsolete test's local dependency and exclusion assumptions would change that current design.

## Preservation boundary

The original Python file keeps its complete byte content, Git blob, mode and all six assertions. MANIFEST.json contains the original commit's complete raw record and parent, exact source/current input identities, the observed failing invocation, and the current checked-in replacement facts.

The archived file is outside the active .github/scripts discovery directory. Its relative repository-root lookup belongs to its original location; inspect or execute it only in an explicitly reconstructed original checkout, not by treating this archive directory as a current source root.

All existing files at the review base remain unchanged. Publication must retain the original commit ancestry. This change does not restore an old dependency, install an active test, change required gates, or claim Bazel build, Rust, DNS behavior or platform qualification.
