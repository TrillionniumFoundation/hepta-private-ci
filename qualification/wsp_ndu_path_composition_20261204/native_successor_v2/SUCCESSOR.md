# Dependency-only successor after the retained offline failure

The original PLAN.md is preserved byte-for-byte. This document and the new
PLAN.json explicitly supersede its offline-only preparation condition. They
do not modify any path fixture, original Rust source, native driver, arithmetic
readback, tolerance, or expected result.

The v1 durable job `1a240bc64de-e37d-92ec` failed before compilation or native
execution. Its offline lock step returned exit 101 after 0.072842 seconds;
overall runner time was 0.203555 seconds. The first resolution error concerned
missing `zeroize 1.8.2`. A subsequent read-only cache inspection established
that exact original versions `ed25519-dalek 2.2.0`, `rustix 1.1.4`, and `zeroize
1.8.2` have neither cached crate archives nor extracted sources on ROG. The
other three direct versions were present. V1 remains a failed preparation,
never a successful native semantic qualification.

This successor predeclares those three exact version/checksum pairs from the
original retained Cargo.lock. Fetch only their official static.crates.io crate
archives, at most 2 MiB each and 60 seconds in aggregate. Verify each original
checksum before extraction; reject links, duplicate members or path traversal.
Store them inside this task's vendor directory and add explicit Cargo patches
to those directories. The global Cargo cache is not changed. No arbitrary
version upgrade, registry source substitution, dependency code execution during
fetch, or semantic-source patch is permitted.

Then perform one offline lock/build with the original 120-second aggregate
compile budget and one 15-second native execution. The original three native
crate source trees remain byte-identical. Direct archive bytes and extracted
members are rechecked against the predeclared checksums before and after build.
Retain the final dependency receipt and resolved Cargo.lock. If another actual
dependency issue appears, preserve that evidence rather than silently changing
this plan. The single semantic candidate/fixture set is still unchanged.
