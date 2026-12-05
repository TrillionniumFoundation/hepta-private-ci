# WebDriver dependency compatibility patch

This directory derives from the published Mozilla `webdriver` 0.54.0 crate.

- Archive: https://static.crates.io/crates/webdriver/webdriver-0.54.0.crate
- Archive SHA256: `799eea1e97dc3b3505b178be76e301138ced2af3b62490d8d932ace71168a948`
- License: MPL-2.0; original source notices and package metadata are retained.
- Advisory: https://github.com/advisories/GHSA-8wcq-xq25-7fhm

Local changes raise `cookie` from `0.16` to `0.18.3` in the two Cargo
manifests and refresh the package lockfile.
`webdriver` does not call the cookie crate API, so this preserves its protocol
interfaces while letting the Servo worker use the patched cookie release.
The old dependency did not enable encrypted private cookies; this update also
removes the obsolete version from the resolved dependency graph.

Remove the worker manifest patch and this directory when a compatible upstream
webdriver release depends on cookie 0.18.3 or later. Revalidate the upstream
crate tests and the worker with the pinned Servo revision before changing it.

## Repository formatting

The repository's `just fmt` command formats the vendored Rust files with
`imports_granularity=Item`. It expands and orders imports while retaining
their visibility, aliases and conditional attributes; it also applies the
owning crate's normal rustfmt layout. Executable behavior, protocol contracts
and test expectations are unchanged. These local formatted files are not
byte-identical to the upstream archive. The archive checksum above records
the original source separately from these documented local adaptations.
