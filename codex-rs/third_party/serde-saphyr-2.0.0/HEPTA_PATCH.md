# Opt-in manifest scalar compatibility

This is the complete published `serde-saphyr 2.0.0` crate. Its official archive is
https://static.crates.io/crates/serde-saphyr/serde-saphyr-2.0.0.crate, SHA-256
`a253edfdea34032da21af84e16fcc94f4c7a6ba237f9f3bc2dbf43cea8535c44`.
The upstream license, original manifest, tests and examples remain intact.
The change log, contributing, security and Grafana notes have local
whitespace edits. The README retains its current fenced example bytes. The archive above
retains the exact original bytes, including all fenced example whitespace.
Four Rust doc-comment hard breaks use backslash notation rather than trailing
spaces; their original lines in the same archive render identically.
Five test sources encode YAML line-ending spaces as explicit Rust escapes.
Each compiled fixture emits exactly the original bytes; the published crate
above remains the source for the unmodified test files.

The added `hepta-legacy-scalars` feature is disabled by default. The first-party
`codex-utils-yaml` dependency and this candidate's Bazel library explicitly enable
it. All existing upstream feature definitions and dependency declarations are
unchanged. Without the new feature, the published scalar behavior is preserved;
a separate actual test verifies mixed-case boolean/null, uppercase radix,
underscored integer and large-integer inference in that mode.

The compatibility changes are confined to `src/parse_scalars.rs` and
`src/de/deserializer.rs`:

- Strict boolean and null inference uses the exact spellings accepted by the
  previous manifest parser. Arbitrary mixed case remains a string.
- Integer lexical checks reject uppercase radix prefixes and underscores in the
  compatibility mode. The same helper is used by scalar parsing and integer key
  fingerprints, so key comparison cannot silently merge a string with an integer.
- Untyped inference tries 128-bit integer visitors after the 64-bit range. The
  private Value-like visitor rejects unsupported integer widths, as the previous
  parser did. Literals beyond even the 128-bit range retain the old finite-float
  or string fallback; there is no blanket rejection of every large decimal.
- Leading-zero decimal integers remain strings in untyped positions. Floating
  overflow remains a string unless an explicit numeric tag requires an error.
  Only the legacy parser's exact YAML infinity and NaN spellings are non-finite.

The private first-party projection additionally preserves semantic duplicate-key
checks, application tags, ordinary merge keys and binary-tagged strings. No old
parser is retained in its final dependency graph; no advisory is ignored.

The earlier v3 candidate, its 19-case evidence and its eight-test result remain
preserved. A frozen 37-case differential probe then demonstrated 15 additional
numeric differences in v3. The repaired candidate matched all 37 actual old-parser
outcomes. Those outcomes were frozen into golden tests, the temporary legacy test
dependency was removed, and all nine utility tests passed with a locked graph
containing neither `serde_yaml` nor `unsafe-libyaml`. One additional isolated
no-feature test passed five upstream-default checks. Every invocation used the
repository's `just test` entrypoint and the existing compatibility target cache.

This is bounded compatibility evidence. It does not claim equivalence for every
YAML grammar or target type. Full consumer regressions, coherent Cargo/Bazel locks,
and the unchanged dependency scan remain separate promotion gates.

## Separate M9B4 source-encoding candidate (2026-11-26)

This separate candidate starts from repository commit
`4ffa56f6d0be94e68d23d1bfe72aa2cbfd50d479`. In
`tests/test_suite/y_M9B4.rs`, only the raw-string representation of the YAML
input is replaced by the ordinary escaped Rust literal
`"|\n literal\n \ttext\n\n\n"`.

The input remains exactly 20 bytes, including its space before the tab and all
three terminal LF bytes. The test name, `#[test]`, parser call, failure message,
and expected-output assertion are unchanged. The test is neither skipped nor
renamed, and its integration-target and feature definitions remain unchanged.
`SOURCE_WHITESPACE_20261126.json` binds the original and candidate identities
and records the static byte correspondence.

This is a new sixth source-encoding candidate, separate from the historical
five-fixture compilation statement above. That earlier evidence is preserved
verbatim and does not establish an execution of M9B4 at this new source identity.
The original crate archive checksum, license, compatibility implementation,
and all earlier receipts remain unchanged.

Preparation of this candidate performed no host program, formatter, Rust or YAML
parser, compilation, test, model, optimizer, or CI execution. It establishes no
new Windows or native qualification; an actual targeted M9B4 verification would
require its own separately authorized, exact-source receipt.

## Ordinary typed YAML compatibility

The workspace wrapper enables three default-off compatibility switches only for
its ordinary typed from_str/from_slice entry points. They preserve the original
consumer contract for raw text and explicit empty documents, unsigned integer
styles and ranges, unit enum payloads, and empty sequence/map documents. The
PassThrough duplicate policy delegates ordinary typed mappings to their target
visitor. It does not change the default Error policy or the existing LastWins
buffering implementation.

Validation, scalar_mapping, strict_frontmatter_mapping, and strict-tag typed
entry points keep the previous private Node and strict options. Their duplicate
rejection, explicit-tag rules, normalized-key checks, recursion/alias/event/scalar
budgets and parser validation remain active. The scanner, tag validator, retained
alias events and budget traversal are unchanged. No public Value API is added.

The two compatibility helper modules retain the original branch source. The ten
original regression functions retain their value, failure and resource-boundary
assertions; dynamic-value observations use the existing private Node interface.
All current wrapper tests and projection tests are kept byte-for-byte. This source
composition is not a claim that Cargo or the native tests have been executed.
