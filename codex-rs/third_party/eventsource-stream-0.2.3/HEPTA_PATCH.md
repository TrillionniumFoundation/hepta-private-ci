# eventsource-stream 0.2.3 BOM patch

This directory vendors the official `eventsource-stream 0.2.3` crate.

RUSTSEC-2026-0733 reports that a leading UTF-8 BOM (`U+FEFF`, three bytes)
is skipped with `&string[1..]`, which panics because that index is not a
character boundary. No crates.io release contains the upstream fix.

The only source change is the unreleased upstream patch from
https://github.com/jpopesculian/eventsource-stream/pull/10: skip
`BOM_LEN` bytes (`'\u{feff}'.len_utf8()`) instead of one byte. A regression
test covers a stream that starts with a BOM.

License files are the standard MIT and Apache-2.0 texts matching the crate's
`MIT OR Apache-2.0` declaration; the published crate archive does not ship
them.
