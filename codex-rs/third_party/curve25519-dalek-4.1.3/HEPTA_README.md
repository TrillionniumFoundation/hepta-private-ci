# Curve25519 Dalek v4 maintenance backport

The workspace still has dependencies that require the v4 API, and there is no
published v4 release resolving [RUSTSEC-2026-0620](https://rustsec.org/advisories/RUSTSEC-2026-0620.html).
This source is based on the published 4.1.3 crate. `HEPTA_SOURCE.json` records
the official archive checksum, the omitted files, and hashes of the retained
source before and after the backport.

The affected AVX-512 implementation and all of its dispatch branches are
removed. The serial, Fiat, and AVX2 implementations remain the same, apart from
the dispatch that selects them. Explicit requests for the removed backend fail
the build. This preserves the v4 API and wire formats. The separate v5
dependency uses the published 5.1.0 fix.

Remove the backport once every v4 consumer can use a maintained fixed release.
No Cargo Deny advisory exception is needed.
