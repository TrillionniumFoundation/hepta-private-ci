# ZIP 9.1.3 feature repair

Source: the unmodified registry archive
<https://static.crates.io/crates/zip/zip-9.1.3.crate>, verified against the official
Cargo registry index checksum
`1156b39d142a34b999c2310a50455e0cb3760bf7efad0122f796d813bee26ccb`.
Upstream commit: `af2ed2a3e12af1fdd733b1886b3e9067bf510be5`.
The original MIT license and all 66 registry files are retained.

The vendored `SECURITY.md` removes seven trailing spaces without changing
its rendered policy. The exact original text is available from the
checksummed registry archive above (file SHA-256
`ac1630e1d2329e74e6d3e690bae60d05190febdd639c6b930091246c99849f40`).

The two Cargo manifests retain the original ZIP feature-isolation repair:
the optional, default-disabled `bzip2` dependency directly declares
`features = ["bzip2-sys"]`, and `bzip2-rs` activates `dep:bzip2` and
`_bzip2_any` without a dependency-feature forwarding edge. The strong
`bzip2/bzip2-sys` edge also activates ZIP's same-named `bzip2` feature and the
dependency's default Rust backend. Weak forwarding avoids that activation, but
the original cargo-deny 0.19.0 negative control omitted the active C backend
from its package listing. The direct declaration is the original branch's
adopted repair, now composed with the retained 9.1.3 source.

This explicitly chooses the existing C backend whenever this vendored package
uses bzip2. An independent Rust-only backend profile is not claimed equivalent.
All nine workspace archive features and the current resolved package versions
are retained; no archive or cryptographic implementation is changed. Original
9.0.0 observations remain in `qualification/zip-feature-isolation/` and establish
only their recorded source/tool identities. The combined 9.1.3 candidate still
requires its real locked Cargo and cargo-deny graph check:
`python3 scripts/check-zip-feature-isolation.py --offline --check-deny`.
See <https://doc.rust-lang.org/cargo/reference/features.html#dependency-features>.

The repository-required `just fmt` also mechanically formatted 37 upstream Rust
files. `HEPTA_FORMATTING.json` records the exact before/after hashes, sizes and
formatter. No Rust behavior, extraction policy, codec, archive format,
cryptographic behavior, or cargo-deny rule is changed by this local patch. The workspace preserves AES,
bzip2, deflate, deflate64, LZMA, PPMd, time, XZ and Zstandard support. The upstream
9.1.3 release also contains its published extraction and cryptographic fixes:
<https://github.com/zip-rs/zip2/releases/tag/v9.1.3>.

`BUILD.bazel` provides a production library with the same resolved features and
the upstream README needed by `include_str!`. It does not invent upstream test
resources omitted from the published crate. The existing first-party ZIP
compatibility tests and unchanged full cargo-deny policy still must execute.
The immutable candidate recipe inventories every file and requires regenerated
Cargo and Bazel locks before qualification or integration.
