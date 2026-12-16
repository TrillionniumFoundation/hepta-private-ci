# HIA native components

This directory restores 44 checked HIA component sources and their build and
compatibility tests from commit `c51d6b43e34fcad84dede68f4824ed89780e31b4` onto the
current product mainline. `joint_module_roles.json` records each selected source
blob, hash, entry profile and intended consumer. Existing historical source and
experiment records remain in Git history; their test results are not current
qualification results.

## Build contract

`toolchain.json` pins the exact Hepta compiler revision and the module inventory.
`codex_baseline` identifies the original Rust oracle revision, not the moving
product branch. Twenty-five modules use Core v8 and nineteen use the v9 word
memory extension. The v9 extension must remain available when updating the pin.
The supported native link target is currently Linux x86-64 GNU.

```sh
python3 hia/build.py --hepta-root /absolute/path/to/Hepta --output /absolute/path/outside/this/repository/native44
```

The normal path builds three native compiler generations (B1, B2, B3), requires
identical compiler bytes, compiles every locked component, and writes namespaced
ELF objects, static archives and source-bound link records. `--seed-only` is an
explicit development mode and cannot satisfy the Cargo native link contract.

Each consumer enables `hia-native` and supplies `CODEX_HIA_NATIVE_LIB_DIR` pointing
to that exact build directory. The shared Cargo helper checks the source, compiler,
archive, target and ABI bindings before linking a captured artifact. It does not
silently use a different compiler or substitute a Rust implementation for a
failed native reply. Rust consumers retain host I/O, allocation and the remaining
product responsibilities during migration.

## Validation and migration

Use the current compiler and current consumer tests to qualify a new tree. The
Python ABI programs under `tests/` support independent native execution and
source-bound original Rust oracles. Some historical-oracle drivers additionally
need their explicitly recorded old Git objects and dependencies. They must not
be counted as current-product acceptance merely because their source is present.

Run affected Rust packages through `just test -p <package>` for both feature
selections. The full release, stateful owners, durable recovery, platform matrix,
installation and legacy retirement remain separate acceptance requirements.
Three components (`utf8_boundaries`, `uuid_matches`, `template_parser`) are
retained only for comparison; their successors own the intended product paths.

The canonical product architecture, domain ownership and development process
remain in `docs/DEVELOPMENT.md` and its existing registries.
