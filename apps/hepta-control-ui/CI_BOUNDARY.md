# UI test and CI boundaries

## Combined Source16d execution plan

The combined candidate retains the Source16d product workflow's independent
source-head/base-merge browser and native-presentation lanes, original full
test selections, minimum counts, strict Clippy, fresh JUnit checks and artifact
identity. Stable UI commands use the actually verified Rust 1.99.0; the independent
WASM nightly and backend toolchain reader remain separate. Both complete native
library commands explicitly select the standalone UI nextest configuration.

The current package command graph is authoritative: `npm test` retains the
three JavaScript compatibility files, `test:tooling` runs `test/*.test.mjs`,
and `test:python` discovers `test_*.py`. `npm run check` composes the full package
sequence. These declarations and the new workflow do not constitute browser,
native-window, physical-input, accessibility or connected-owner acceptance.

Current historical 85c/6e571 test classes and fixture hashes remain unchanged.
Additional Source16d classes inspect the live workflow. Original native tests
remain registered, with added mixed-owner tests verifying that an installed
Objective owner keeps the shared Send path while Notes retains its own explicit
callback boundary. No Source or Current test is disabled to combine the APIs.

## Earlier reviewed functional-union checkpoint

The following paragraphs record the earlier functional-union checkpoint and
its then-selected commands. Their original source identities and results remain
historical and do not qualify this combined source tree.

`npm test` retains the existing three compatibility test files. `test:tooling`
now explicitly selects the two normal owner-response helper suites, browser
identity checks, workspace patch relocation, and owned artifact lifetime tests.
`test:python` explicitly selects evidence grouping and native-composition JUnit
contract tests. Neither new entrypoint uses a diagnostic-discovering wildcard.
The existing archived SDK probes and newly unprocessed archived paths remain
outside this reviewed functional execution scope. No archived workflow is
reactivated or represented as a current required check.

The original Page.Route helper and its test remain unchanged. The separate
`hold-original-owner-response.mjs` helper retains the actual original bounded
response through CDP and waits for all accepted response callbacks before
finishing cleanup. Both helpers are test controls; they provide no production
owner authority or physical browser/device acceptance.

Current Rust commands select 1.99.0. The retained UI installer pins nextest
0.9.146. The two complete native-composition test vectors are preserved in
`test/fixtures/native-composition-commands.6e571e5d.json`, projected from workflow
blob `8e112acbb251feba73174e9616d66027de0c004c` at the recorded source commit.
The new Python test checks the fixture hash, origin, both exact commands and the
explicit UI configuration. It does not need an active copy of that old workflow.

The current merge still needs source-bound formatting, Rust tests, and the
explicit normal tooling tests. Declaring these entrypoints or retaining older
receipts does not provide a current passing result. Native renderer, fonts, IME,
accessibility, and browser product acceptance remain separate scopes.

## Preserved earlier integration checkpoints

This integration keeps the current control UI and adds the separate Robrix implementation. Historical test source does not constitute a current qualification result.

## Current entrypoints

The package test selects `test/*.test.js`, the selector already used by `.github/workflows/hepta-lane-b-truth.yml`. At reviewed commit `09f85d7aac4b38b8a14044e988545fde672b201e`, it selects all three existing files: `agentd_bridge.test.js`, `control.test.js`, and `runtime-client.test.js`. Their source and assertions remain unchanged. The selector makes the scope explicit when historical `.test.mjs` diagnostics are added. There is no test-name filtering, added skip, or synthetic passing result.

Lane B is reusable/manual. This integration does not replace or expand that workflow. The consolidated source workflow's JavaScript step selects `apps/hepta-browser/test/*.js` and `apps/hepta-native/test/*.js`, not the Robrix diagnostics. Development-documents selects `scripts/test_hepta_*.py`; repository-integrity names its own `test_hepta_*` suites. Neither selects `scripts/test_ui_product_foundation_ci.py`. The root pnpm workspace lists `codex-cli`, `codex-rs/responses-api-proxy/npm`, and `sdk/typescript`, excluding this independent UI package.

Existing source-registry and gap-closure checks still inspect the current UI owner paths. Formatting and source validation can inspect added files. These routes do not start a UI service or provide renderer acceptance.

## Historical recipe assertions

The original workflow remains in native history at `85c03628f108290a02ae1ee48a6b5711352cbc38:.github/workflows/ui-product-foundation.yml`. An exact copy is retained at `test/fixtures/ui-product-foundation.85c03628.yml.txt`, outside `.github/workflows`, with SHA256 `1593ea0c27030672472b0554d3dc5d426e984ee8cf6bc3190fb71d02492d8f94`. The retired automatic workflow is not reactivated.

The font-delivery test reads and hashes this fixture. Every original assertion about ordering, time limits, evidence retention and verifier behavior remains. The later restored product profile adapts one separate structural assertion: the old blanket ban on an executable path is replaced by exact product-environment, pinned-digest and running-browser identity requirements. Its diagnostic/continue-on-error bans and all six strict product-case checks remain. The original no-custom-path rule remains in Git history and is not described as an equivalent current rule. The fixture checks a historical recipe, not today's CI scheduler or browser.

The Python recipe tests retain all original methods, assertions and local Git fixture logic. Their workflow, synthetic-merge action, dependency tree and authored transport source explicitly bind the original commit. Missing historical Git objects fail visibly: the reader does not fetch them or substitute HEAD. The current read-only graph reader receives that exact historical revision. Action and transport inputs also check their original Git blob identities. The action is identical at the reviewed current commit, but this does not make the old workflow current.

No historical Python or JavaScript test was executed for this review. Keeping original negative cases does not reactivate a workflow, assert their current applicability, or replace a current source/build gate.

## Manual Robrix entrypoints and retained diagnostics

The package retains original named build, lint, browser, desktop, font and product commands as explicit manual entrypoints. The original Rust test command has the separate name `test:robrix:rust`; `check` includes both that command and the compatibility tests. Declaring commands does not run or qualify them. No installation or test lifecycle hook is added.

Historical `.test.mjs` sources and assertions remain present but are not included in the compatibility selector. Five original SDK artifact probes describe the old `rust/target/robrix-build/workspace` layout: `makepad-cjk-font`, `makepad-ime-router`, `makepad-instance-layout`, `makepad-network-memory`, and `makepad-widget-borrow`. They are not qualification of the adapted staging layout. Their old success/failure records and exact original source remain retained. This integration does not run, repair or improve their failure/reproduction payloads.

## Locks and qualification

Normal Cargo updates now supply both Rust locks. The independent UI workspace retains exact serde `1.0.230`, serde_json `1.0.157` and Makepad revision `337566c8b25d47f7e4fff6a202157b65bf183330`. Its lock contains 164 package records after adding the Robrix member.

The backend update starts from the current complete 1530-package lock. It adds only the gateway's edges to existing `rustix 1.1.6`, `serde 1.0.229` and `sha2 0.10.9`; all package identities and external checksums are preserved. Both complete `cargo metadata --locked` commands returned 0. The original UI formatter and check also passed on the resolved UI source. These are dependency and formatting results, not compilation or runtime acceptance.

Compilation, browser/native acceptance and physical IME/accessibility behavior remain pending their own source-bound qualification. Source retention, recipe hashes and historical tests do not provide those results.

## Restored product-profile source

The source retained from `98b40cb04a23a36a07212ef7d826024f37536057`
adds an explicitly selected, hash-bound Linux browser profile and passive API
request diagnostics. The original six status cases and ten SDK transport arms
remain mixed manual checks. No new automatic CI route or package selector is
added. The old workflow's browser installer and extra test step are retained
in that original commit, not copied into `.github/workflows`. The original
85c recipe fixture and its expected hash stay unchanged.

No browser, SDK fault arm, Windows fixture, Rust test or Bazel analysis was
executed for this source review. Runtime version strings, hashes and retained
test source identify the intended inputs; they do not record a current pass.

## Bounded owner-route test control

The strict product fixture keeps the existing Page.Route path and its actual
fetched response. Its control helper bounds registration, readiness, fetch,
verification, release and exact-handler removal waits at 5000 ms each. These
are test-control deadlines, separate from the Rust owner's deadline. A timed
out Playwright operation can still complete later; its record keeps the
deadline and actual operation settlement separately. Late registration gets
another bounded removal attempt. This is not proof of cancellation or
physical cleanup.

The fixture still verifies the 200 response and exact NotAttached observation,
then releases the held response before requiring the runtime response to
finish with null. The existing cancellation, rendered-state, font and request
assertions remain. Both an original scenario error and cleanup errors remain
observable. The helper is not a production owner or an execution grant.

The original CDP Fetch helper and its eleven fake-CDP cases at
338fb6d8a4873cabdf2929615ef211a5c0deead1 remain in native history. They are not
registered as tests of the current Page.Route adapter. In particular the old
raw-body length/hash and detach observations are not new current results.
The separate source-only normal fixture is
test/hold-owner-response-normal.test.mjs; it uses in-memory response and route
objects without a browser, network or injected failure. It is not added to
the compatibility test selector.

The one-off cargo policy evidence workflow at
3c210354052ddc8405d59ad54ae5ad24deaefb55 also remains only in native history.
Its fixed-source commands, failure propagation and seven-day artifact
declaration do not qualify current policy, availability or runtime behavior.
No browser, historical mixed control, policy command or new normal fixture
was executed for this static adaptation review.

## Retained shipping SDK extraction check

The original `d18e1642` shipping-byte extraction helper and its four regression
controls are retained at `tools/http-boundary-sdk.mjs` and
`test/http-boundary-sdk.test.mjs`. The helper checks the ordinary build manifest,
Makepad revision `337566c8b25d47f7e4fff6a202157b65bf183330`, four unique ordered
method boundaries, and the exact compact HTTP method fragment SHA-256
`4694a1d1de93b18c2eb14efdbccc8e13fe6fc2eeea106676c7dee236689bb9d1`.
It preserves the shipped method bytes, including nested closures and cancellation.

After an ordinary UI build, the separate artifact check is available through
`node --test apps/hepta-control-ui/test/http-boundary-sdk.test.mjs` from the
repository root. The compatibility selector remains `test/*.test.js`; this
post-build `.mjs` control is outside that selector. Source retention and syntax
validation alone do not qualify a current packaged artifact or browser run.

The current product transport controls load the entire leased
`WasmWebBrowser` SDK and keep their existing ten transport cases. The six product
status cases and pinned product-browser identity checks also remain unchanged.
They use a different entry point from the retired 96-case HTTP diagnostic.

The retired `verify-http-boundaries.mjs` driver, its browser-compatibility page,
and the old automatic UI workflow remain in native Git history. Restoring that
driver would also require its retired HTTP/proxy/browser dependencies and an
adaptation to the current `recordProductBrowser` identity API. Its old
`recordPinnedChromium` import is not a current entry point. The one-job
`76388d27` / `50e3bdfa` cargo-deny log retrieval workflow likewise remains in
history; its fixed October job and raw ANSI artifact are historical diagnostics.
The archived `ui-product-foundation.85c03628.yml.txt` fixture stays byte-for-byte
unchanged with SHA-256
`1593ea0c27030672472b0554d3dc5d426e984ee8cf6bc3190fb71d02492d8f94`.
