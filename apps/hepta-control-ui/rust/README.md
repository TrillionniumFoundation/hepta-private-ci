# Rust UI workspace

This standalone workspace retains `core`, `web` and `robrix-ui` and its
normally generated lock. The Robrix-derived Rust/Makepad renderer shares the
bounded core. The retained Rust DOM application keeps its authenticated
controller, transport, recovery and tests.

Host checks use Rust 1.99.0. From `apps/hepta-control-ui`:

```sh
npm test
npm run test:robrix:rust
npm run test:rust
npm run build
npm run test:tooling
npm run test:python
```

`npm test` retains the JavaScript contract tests. The Rust script uses the
repository's `just test` entry with the explicit standalone manifest and
nextest configuration, a 60-second case budget and zero retries. Browser
packaging and SDK checks require the exact built artifact; source compilation
does not qualify rendered pixels.

Run `npm run desktop` for the staged shared native preview with verified font
resources. Platform development libraries are required. Direct unprepared
`cargo run` is not a resource-complete build.

The WASM packager independently retains `nightly-2026-10-02` and
`rustc 1.101.0-nightly (c36f14571 2026-10-01)`. Exact SDK transformations,
licenses, source guards and resource hashes remain part of the build contract.
Keep generated HTML, glue, WASM and fonts from one verified build. See the
[application guide](../README.md) for the gateway modes and qualification limits.

The existing shared `chat` public types retain their original identity;
`robrix_chat` remains a public alias for existing renderer callers. Browser and
desktop staging both retain the two real `apps/hepta-ui-shared` source files and
their repository-relative layout. The old automatic UI workflow is archived.
These commands are explicit manual entrypoints and do not reuse historical
source/merge, physical-input or native-rendering acceptance results.
