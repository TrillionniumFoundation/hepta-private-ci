# Quantized Memory head editing: retained execution evidence

The implementation compiles a bounded fixed-feature affine proposal into a complete HMCELL3 integer artifact. Acceptance checks actual integer constraints, strict logit preservation, both numerical L2 budgets and the exact complete-head drift bound. The numerical proof is in ../QUANTIZED_HEAD_EDIT.md.

## Actual source and results

The executed source was base 02690b6b74aa445ff540759b8cbbbbdf504adf5b plus the six-file overlay in source-review-v2/SOURCE_FREEZE.json. The original tested_source_commit is null. Final ordinary commits f1fe61f1b0be12fa7ace15dfb6229da6d275a6ed, bf171be297485c657104e519af4aa177f5ca943e and 23d4fa4a5917475272c445976a004580cb9823a5 bind the subsequent formatted implementation, eight new control groups and reviewed mathematical text.

The actual just test selection ran 28 cases: 28 passed, zero selected cases skipped, and 286 cases excluded by the filter. The new edit module contributes eight groups; the remaining twenty are related Memory and affine regressions. Nextest run 516840fe-671b-48e3-9fb6-873b17da0252 took 0.356 seconds for the selected suite; the enclosing command including compilation took 5.42309625 seconds. These are verification timings, not a training-speed comparison.

The new groups cover integer layout and cached/full prediction equivalence, exact preservation, half thresholds and integer unreachability, distinct input identities under hidden collisions, overflow and both L2 checks, whole-head drift, input/decoder limits, and four actual model-port execute calls. Those four calls use two queries and independent source/candidate fixture configurations with two real output heads. They are not same-owner adoption, a four-head router experiment, user-data learning or a foundation-model evaluation.

The isolated leaf contains three crates and 222 bound source files. Its workspace/lockfile/configuration derivation and original recipes are retained. This is not a full-workspace validation. No dependency was changed. just fix completed successfully without source edits. just fmt changed only import ordering and formatting in four files; the full 24,481-byte post-test diff was reviewed. No test ran after either command.

## Original failures and corrections

All earlier attempts remain intact:

- controls-v1 failed before any compiler/test/model execution because the version-discovery PATH omitted the actual rustup directory.
- controls-v2 reached compilation, which rejected an ambiguous child-test assert_eq macro import. All 61 diagnostics had that cause; zero tests ran. The sole source correction explicitly imports pretty_assertions::assert_eq. No assertion, fixture value or acceptance threshold changed.
- controls-v3 successfully ran all 28 selected tests, but its outer collector returned 2 because it looked for JUnit under the shared Cargo build directory. The original actual JUnit was in the leaf workspace's target/nextest/local directory. Read-only reconciliation verified its exact run ID, creation interval, expected case set and failures/skips without rerunning tests. The original unsuccessful collector record was not rewritten.
- the source publication script committed implementation and controls, then stopped at the documentation whitespace check. A terminal blank line was removed before the separate proof commit; original text and failure are retained.

The independent source and mathematical reviews are included. The latter required accounting for ordered-map deduplication O(n p log(n+1)+n k) and explicitly marking future owner-specific integration. Both corrections are in the final proof; original versions remain archived.

## Package and scope

MANIFEST.json binds memory-edit-evidence-v1.tar.gz. ARCHIVE_INDEX.json within it lists exact payload hashes and original paths. The bundle includes full tested-source bytes, original command/stdout/stderr/JUnit, authoritative process states, source freezes, exact recipes/configurations, post-test style changes, independent reviews and normal source commit receipts. Build caches and unrelated files are excluded.

The method solves a constrained frozen-representation head problem. It does not change the hidden map, resolve conflicting targets on an identical hidden row, prove integer global optimality, replace whole-network BP, measure a matched-quality training advantage, authenticate external source grants, or adopt/reward a model. The planned Memory-to-router and original-provider-result owner integrations retain their own execution and authority gates.
