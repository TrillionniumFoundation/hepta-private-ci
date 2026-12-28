# Syntect codec and YAML maintenance

This is the complete published Syntect 5.3.0 package, with its original assets,
license, tests, and additional test inputs recovered from its recorded upstream
commit and four exact submodule commits. `HEPTA_SOURCE.json` records the original
archive checksum, file hashes, functional patch, later lint fixes, and formatting.
Each additional fixture has an independently verified Git blob ID and SHA-256 in
the referenced `UPSTREAM_FIXTURE_SOURCE.json` receipts.

The restoration layer is recorded in `HEPTA_RESTORATION.json`. It binds the
complete original16 source snapshot, preserves the earlier maintenance evidence,
and records the later writer repair as an exact, separately reviewable patch.
Historical validation records do not qualify this restored source identity.

## Maintained implementations

The normalized manifest aliases `bincode` to maintained `bincode-next =3.2.0`
with `std` and `serde`, and aliases `yaml-rust` to `yaml-rust2 =0.11.1`. All original
Syntect feature names and runtime entry points remain available.

The small private codec adapter explicitly selects the legacy little-endian,
fixed-width encoding used by the original bincode 1 free functions. Its private
writer now writes directly, advances after partial writes, retries `Interrupted`
in the same way as `Write::write_all`, and returns `WriteZero` or another I/O error
without a pending buffer or a second write during adapter destruction. The
historical buffered adapter could retry an already accepted prefix during `Drop`
after an explicit flush returned an error. Three additional ordinary writer
regressions cover a recovering error, zero progress, and `Interrupted`; all five
original regressions remain byte-for-byte intact.

The decoder and legacy encoding configuration are unchanged. Existing Syntect
compression and outer writer finalization are also unchanged; this repair does
not claim to surface errors suppressed by a caller-owned writer's `Drop` or an
outer compression finalizer.

The historical differential record rejected bincode-next 3.1.1 because a
truncated vector could be accepted and recorded the corresponding 3.2.0 result.
The retained regression tests check every truncated boundary and failing writer;
they and the new cases still require fresh qualification for this restored tree.
Existing dump bytes, syntax/theme assets, supported regex backends, and YAML
loading remain supported. No advisory ignore or feature removal is introduced.

## Explicit local API differences

This maintenance patch changes the concrete error type of seven dump functions
from bincode's boxed `ErrorKind` to `Box<dyn Error + Send + Sync + 'static>`.
`ParseSyntaxError::InvalidYaml` and its `From` implementation now use the
maintained `yaml_rust2::scanner::ScanError`. Code that explicitly names the old
dependency types must migrate; this is not claimed to preserve those nominal
types or every dependency-specific error message.

The repository's two consumers were reviewed. `codex-tui` uses the highlighting,
parsing and theme APIs without naming these error types. `two-face` uses inferred
dump results and `unwrap`. Their actual syntax and theme consumers were covered
by the recorded historical differential program; the restored tree still needs
fresh runtime qualification. Fixed current consumer source was also reviewed.

The original public API snapshot is preserved in `HEPTA-original-public-api.txt`.
The maintained snapshot is reconstructed with exactly the seven dump-return and
three YAML-type entries described above. Its 184 `serde` to `serde_core` path
occurrences are the same trait reexports under the current common dependencies:
an independently built, unmodified original Syntect implementation proves this
exactly, with the same nightly and public API tool. No other public item changes
are accepted. `HEPTA_API_REVIEW.json` and `HEPTA-api-maintenance.patch` record the
review. The original `public_api` test function and its equality assertion remain.

## Historical validation and fresh qualification

`HEPTA_VALIDATION.json` preserves the original qualification record and evidence
hashes: 630 codec corpus cases, all six syntax assets, 57,820 onig highlighting
lines, 39 themes, 44 failure/reader/writer cases, and 20 YAML cases. That record
reported 124 tests with onig and 124 with fancy-regex, the original public API
assertion, both canonical workspace locks, strict cargo-deny, and a configured
Bazel dependency query. These are historical results, not results for the
restoration or the writer repair. Original format/check, complete native suites,
public API equality, current consumer qualification, and official lock updates
remain separate gates for the final source identity.

The repository workspace lock controls production dependency resolution. This
excluded vendor also has a canonical standalone lock for its original test
suite; the published historical lock is retained as `HEPTA-original-Cargo.lock`.
Its local nextest profile retains the repository's 30-second slow-test period,
two-period termination threshold and one retry. There are no test exceptions.
The original manifest's four regex dependency optimization settings remain.

From `codex-rs`, with the repository tools installed, the standalone suite is
addressable directly:

```sh
just test --manifest-path third_party/syntect-5.3.0-maintained-codec/Cargo.toml \
  --locked -p syntect --all-features --lib --test error_handling
just test --manifest-path third_party/syntect-5.3.0-maintained-codec/Cargo.toml \
  --locked -p syntect --no-default-features --features default-fancy,metadata \
  --lib --test error_handling
rustup toolchain install --no-self-update --profile minimal nightly-2025-08-02
just test --manifest-path third_party/syntect-5.3.0-maintained-codec/Cargo.toml \
  --locked -p syntect --test public_api
```

The API test selects `public_api::MINIMUM_NIGHTLY_RUST_VERSION` from the locked
public-api dependency to build rustdoc JSON. Confirm and prepare that exact
toolchain and its documentation dependencies before a timed run. The nightly in
the command above is the historical record, not permission to change the test's
selection. Keep `UPDATE_SNAPSHOTS` absent so the original equality assertion
cannot rewrite its oracle. The recorded qualification used one build job,
disabled incremental compilation and debug information, and preserved the
upstream regex optimization settings.

## Verbatim syntax inputs

Five recovered `.rs` files are language inputs, including deliberately invalid
syntax, rather than compiled crate implementation. The exact formatter guard
must be restored with this family: only the five full paths, byte lengths and
SHA-256 values are protected. Missing files, byte changes and symlinks are errors.
Unregistered neighbors and all real `src` and `tests` Rust files continue through
normal formatting. The complete inventory and upstream Git blob identities are
in `HEPTA_VERBATIM_FIXTURES.json`; this is not a directory-wide exemption.

The archived non-grammar fixtures are listed in `fixture-custody/raw-evidence-storage.json`.
The `syntest` example checks their stored and original digests and reads a private
copy while reporting the original logical file paths. The included fixture
helper checks both compressed and original lengths and hashes and retains the
private output directory through the example run. It does not need the separate
historical repository archive-restoration scripts. Grammar and metadata inputs
stay at their original paths because
`gendata` uses those paths when building deterministic packs.

## Reproducing the restoration layer

The three historical patches remain in their original adjacent
`.patch.evidence.gz` carriers. Decode them into a separate directory and verify
the decoded SHA-256 values in `HEPTA_SOURCE.json` before replay. They describe an
earlier maintained snapshot: the original16 branch also contains seven later
file changes plus fixture support. `HEPTA_RESTORATION.json` lists those stages,
so the three historical patches alone are not advertised as a complete
regenerator for the final subtree.

For an exact restoration, first recover the whole subtree from the fixed
original16 commit or the pinned full-source index in that record. Apply
`HEPTA-restoration-writer.patch` from the repository root to its two exact
before-images, then verify the recorded after-image Git IDs, SHA-256 hashes and
lengths. The README/source-record additions document this layer without replacing
the historical receipts. If the official formatter changes either writer file,
regenerate this exact repair patch and its recorded after-image pins before
integration. Keep the three original evidence carriers and all original test
oracles unchanged.
