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
their repository-relative layout. The old automatic recipe remains a hash-bound historical fixture. The separate
Source16d product workflow retains source/merge and native-composition gates
with the same explicit Rust 1.99.0/configuration consumers. These manual
entrypoints do not reuse historical physical-input or rendering results.

Local draft recovery uses `ChatWorkspace::archive_local_drafts` and
`ChatWorkspace::from_local_draft_archive`. The bounded archive includes all
local rooms and selections in the anonymous partition and the four named
partitions retained by the original workspace. It excludes owner sessions,
signatures, remote thread bindings, timeline events and delivery state. A
restored workspace starts in its anonymous partition; a named partition is
selected only by a later authenticated `install_owner` call. The archive's
principal strings are routing labels and provide no authority. The host owns
private file storage, atomic replacement and migration, while an active IME
composition defers checkpointing.

The original App Server history can contain input from another client, including
images, local images, audio, local audio, skills and mentions. The text projection
retains the original item/turn identity and text while showing fixed inert labels
for these nontext parts. It never expands media, opens a path, fetches a URL,
invokes a skill or derives permission from a reference. Unknown input variants
are explicitly labelled unsupported. This observation support does not add
attachment composition or execution support. Original history/turn/notification
byte bounds still apply before projection; oversized content is not made small
by merely replacing its eventual display with a label.
