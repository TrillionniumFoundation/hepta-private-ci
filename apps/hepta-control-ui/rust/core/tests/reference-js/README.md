# Frozen JavaScript differential reference

These six modules are exact historical reference bytes from `768c52943abbf473c96ec72d4b30de1f57c4e824`. `SOURCE.json` records each original path, Git blob and SHA-256, together with the upstream oracle identity. Their imports form a closed, local set of pure validation and projection functions.

They are used only by the existing `../generate-differential.mjs` data generator. Run `node rust/core/tests/generate-differential.mjs --check` from the application directory to compare its deterministic output with the existing checked-in fixture. The checker does not rewrite the fixture. These reference modules have no production package exports and are not copied into the Makepad application or its generated browser package.

The current `apps/hepta-control-ui/src` implementation and its compatibility tests remain independent. Historical reference behavior is not a statement of current product authority, transport, renderer, or host acceptance.
