# Codex and Hepta package builder

This package contains the implementation behind `scripts/build_codex_package.py`.
The top-level script is the stable executable entry point; these modules keep the
package-building logic split by responsibility.

Run the builder through `just`:

```bash
just assemble-codex-package --help
just assemble-codex-package --variant codex-app-server
just assemble-hepta-package --target x86_64-unknown-linux-gnu
just assemble-codex-package --target x86_64-unknown-linux-gnu
```

The builder creates a canonical Codex package directory:

```text
.
├── codex-package.json
├── bin
│   ├── <entrypoint>[.exe]
│   └── codex-code-mode-host[.exe]
├── codex-resources
│   ├── bwrap                             # Linux only
│   ├── zsh/bin/zsh                       # supported Unix targets only
│   ├── codex-command-runner.exe          # Windows only
│   ├── codex-fs-helper.exe               # Windows only
│   └── codex-windows-sandbox-setup.exe   # Windows only
└── codex-path
    └── rg[.exe]
```

The package directory is the primary artifact. Archive formats such as
`.tar.gz`, `.tar.zst`, and `.zip` are serializations of that directory.

If `--target` is omitted, the builder uses the release target for the current
host platform. On Linux, that default is a musl target to match Codex release
artifacts; pass a GNU Linux target explicitly for native glibc local builds. If
`--package-dir` is omitted, the builder creates a new temporary directory and
prints its path after the package is built.

The `--variant` flag selects the package entrypoint. Supported variants are
`codex`, `hepta`, and `codex-app-server`. The `--package-version` flag sets the version in
`codex-package.json`; it defaults to `[workspace.package].version` in
`codex-rs/Cargo.toml`.

The `hepta` variant selects the existing `hepta` Cargo binary and records
`variant: "hepta"` and `entrypoint: "bin/hepta"` in `codex-package.json`
(`bin/hepta.exe` on Windows). It retains the shared layout and helper names
required by the CLI. The release archive helper accepts an explicit
`--bundle hepta` and produces `hepta-package-<target>.tar.gz` and
`hepta-package-<target>.tar.zst` from that entrypoint. Existing `primary` and
`app-server` bundles keep their current entrypoints and artifact names.

`just build-hepta-for-release` selects the existing Bazel
`//codex-rs/cli:hepta_release_binaries` target. These entrypoints prepare the
current CLI package; they do not enable `hia-native`, add a qualified HIA
platform, register a desktop app, or publish a release. The release workflow,
installer source, and platform qualification still require explicit Hepta
integration before those artifacts become a supported distribution.

## Source-built artifacts

Artifacts built from this repository are built by the package builder in one
grouped `cargo build` command per package when they are needed and no prebuilt
override was provided:

- all targets: the selected entrypoint, unless `--entrypoint-bin` is provided
- all targets: `codex-code-mode-host`, unless `--code-mode-host-bin` is provided
- Linux targets: `bwrap`, unless `--bwrap-bin` is provided
- Windows targets: `codex-command-runner`, `codex-fs-helper`, and `codex-windows-sandbox-setup`,
  unless the corresponding prebuilt helper flags are provided

The default cargo profile is `dev-small` because local iteration should favor
fast, small builds. Release jobs should pass `--cargo-profile release` and an
explicit target. Release jobs that already built and signed/notarized the
entrypoint should pass `--entrypoint-bin` so the package contains that exact
binary instead of rebuilding it.

Release jobs should likewise pass `--code-mode-host-bin` so the package contains
the signed host executable beside the signed entrypoint.

Release jobs that already built package resource binaries should also pass the
corresponding resource flags: `--bwrap-bin` for Linux packages, and
`--codex-command-runner-bin`, `--codex-fs-helper-bin`, and `--codex-windows-sandbox-setup-bin` for
Windows packages. This keeps package archive creation as a pure staging step
after signing instead of rebuilding resources.

When the builder source-builds an entrypoint for a Darwin or Linux target, it
downloads and verifies the matching Codex-built V8 release pair before invoking
Cargo and sets `RUSTY_V8_ARCHIVE` plus `RUSTY_V8_SRC_BINDING_PATH` for that
build. Windows targets keep Cargo's release-build MSVC artifact path. Explicit
overrides remain authoritative when both variables are already set. Set
`V8_FROM_SOURCE=1` to leave the build with the `v8` crate source-build path.

`rg` is not built from this repository, so the builder fetches it from the
DotSlash manifest at `scripts/codex_package/rg`. Downloaded archives are cached
under `$TMPDIR/codex-package/<target>-rg` and are reused only after the recorded
size and SHA-256 digest have been verified. Pass `--rg-bin` to use a local
ripgrep executable instead.

The patched zsh fork used by `shell_zsh_fork` is fetched from the DotSlash
manifest at `scripts/codex_package/codex-zsh` when the selected target has a
matching prebuilt artifact. Downloaded archives are cached under
`$TMPDIR/codex-package/<target>-zsh` and installed at
`codex-resources/zsh/bin/zsh`. Pass `--zsh-bin` to package a prebuilt, signed
executable, or `--zsh-manifest` to use a different DotSlash manifest, such as
the manifest published with a standalone zsh artifact release.


## Qualified HIA component packages

Package the exact production CLI admitted by a complete current native owner
qualification with the canonical builder:

```bash
just assemble-codex-package --target x86_64-unknown-linux-gnu \
  --hia-qualification /absolute/native-validation/summary.json \
  --hia-compiler-root /absolute/qualified-hepta-source \
  --package-dir /absolute/installed-hia-cli \
  --archive-output /absolute/installed-hia-cli.tar.gz
```

The input must be a successful current `hia/validate.py` run in `native` or
`default` consumer mode with the complete consumer gate enabled. Default mode
retains the Rust reference feature mode. The source commit, tree, compiler lock,
full plan, current target provenance, executable feature mode and retained
artifact hashes must match. The ordinary matrix admission replays the selected
native archive, naming, shared and source-layout gates, every prepared source
batch, and applicable SQLite v6/v7 and complete consumer evidence.

`--hia-compiler-root` supplies the exact compiler checkout required to replay a
prepared native source producer. `--entrypoint-bin` cannot override the qualified
CLI. Helpers and resources use the existing package builder and prebuilt helper
flags. The selected CLI is copied unchanged; `hia-components.json` binds those
installed bytes to the source and qualification summary.

This profile supports the GNU Linux x86-64 `codex` variant and keeps the admitted
CLI instead of rebuilding it with a different release profile. The package
contains the product host and HIA components and records
`whole_product_rewritten: false`. A successfully staged component package does
not establish whole-product rewrite completion.
