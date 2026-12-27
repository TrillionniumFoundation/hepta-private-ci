# Isolated checked-arithmetic v4: two existing proof entrypoints

This package supplies a private Python package and a small bootstrap. It does not modify the shared HIA installation, its MCP routing, its catalog, the original candidate, or any proof obligation.

## Exact source closure

The private hepta directory has 54 original files: all 53 files named by the unchanged CHECKER_SOURCE_FILES inventory, plus the original __init__.py. Fifty-two are byte-identical to Hepta commit e8e4620c38ddad64a57a8fc54aed027fb85b82b7; only hia_safe_core.py and hia_safe_core_x64.py use the already reviewed v4 replacements. The 27,325-byte targeted test script is retained unchanged.

Together with the 198-line bootstrap, these are 56 Python files. SOURCE_FREEZE.json adds one file, for 57 source files. The 134-line materializer is transport code and is not placed in the checker package. All sources, hashes, parent Git IDs, import edges and deferred-entry exclusions are retained in the natural bundle.

This is the real closure for targeted tests and validate_safe_core_artifact. It is not a general HIA installation. Deferred emitter, publication, runtime and worker-constructor functions remain in their original source files; this package never invokes them. No import or identity inventory entry was deleted or stubbed. Native helper selectors must be absent, including empty environment keys. The bootstrap fails rather than changing a configured selector or importing an installed fallback.

## One create-only materialization

Use MATERIALIZE_REQUEST.template.json, filling stdin with:
- bundle_utf8: the exact NATIVE_SOURCE_BUNDLE.json text from this bundle;
- original_payloads: either null, or the three entries from ORIGINAL_PAYLOADS.template.json with Root's existing exact contents.

Serialize the envelope once as compact JSON. Its conservative UTF8 upper bound with all three originals is 934,145 bytes, below the enforced 1 MiB stdin cap. The binary contents use ordinary validated base64; the Core source uses its original UTF8. All original hashes are fixed in the materializer. The payloads are inputs only, not claims that final verification has passed. Targeted tests can run without them.

All 56 Python sources undergo builtin compile-only before the first write. No candidate module is imported or run. The fixed private root must be new:
 /home/qian/.cache/ndu-hia-checked-arithmetic-282018-v4

Only source_v1, its hepta subdirectory, and transport_v1 are created. Source and optional original inputs are written with O_EXCL/O_NOFOLLOW, then read back in full twice with metadata equality. One materialization receipt is written last. No run directory is precreated. Any failure leaves its written prefix; there is no cleanup or retry. A receipt saying complete_before_final_receipt is only acceptable together with the successful original H and final readback/close outcome.

## Targeted stage: exactly the existing 40 queries

The existing interpreter is:
 /home/qian/hepta-hia-release-321daf28-6d5c/venv/bin/python

The request uses -I -S -B and a fresh absent pycache_prefix for that run. Only the private source parent and the exact installed Z3 site-packages path are added to sys.path. No .pth file is evaluated. Python, pyvenv.cfg and actual libz3.so bytes are checked before and after. The original Safe Core solver-identity function records the real Z3 binding digest and library digest.

The bootstrap imports the original targeted module and invokes main once with its original --result option. The source's 90-second total, 40 queries, 2-second per-query cap, 216 normal checks and 3 MiB result cap are unchanged. The H request has a separate 120-second outer limit. An original failure/UNKNOWN or incomplete count stays failed; no fallback or second invocation occurs.

The targeted H stdout normally contains two JSON lines: the unchanged original test summary followed by the bootstrap summary. Do not decode the whole two-line stream as one JSON object. TARGETED_RESULT.json is the original producer result. BOOTSTRAP_RESULT.json records surrounding identities and errors. OUTPUT_MANIFEST.json pins the complete retained output set. The targeted source's native_code_executed=false refers to candidate instruction bytes: the real native Z3 library does execute. The wrapper states that distinction explicitly.

## Original-artifact stage: exactly five obligations

After Root accepts the targeted H, materialization and original inputs, invoke the separate artifact request once. The three fixed input pins are in ORIGINAL_PAYLOADS.template.json. The original final ELF and object are supplied as immutable bytes; no new emitter or linker is invoked.

The call is:
 validate_safe_core_artifact(raw_core, original_object, original_final,
     foreign_buffer_exports=(), timeout_ms=60000,
     query_directory=<fresh artifact_run_v1/queries>,
     profile_version=4, artifact_layout=None,
     scalar_instruction_profile=None, final_refinement_strategy=None)

This is the original supplied-byte validator, not validate_safe_core_image or build_safe_core. It retains the original five obligation names and expected SAT/UNSAT outcomes, full assumptions, unproved claims, source identity and solver identity. The complete original input and canonical Core hashes are checked.

The maximum timeout accepted by this original API is 60,000 ms for its shared theory deadline. The outer H is 120 seconds. There is no query retry, partition change or solver fallback. ARTIFACT_RESULT.json retains the original returned validation object, or the original SafeCoreRejected validation/counterexample. Any SMT files already written remain present on failure. H termination can interrupt final output; such a prefix is not a proof.

This stage rechecks Core admission and independent lowering/refinement for the exact bytes. It does not rerun encoding_check; Root must keep and join the original encoding evidence. No strong required claim is waived. Neither stage executes or dynamically loads the target ELF, authorizes deployment, or changes a shared checker.

## Pending actuals and evidence

Every new H/result/acceptance slot is null. The root's existing runtime probe and original emitted Core/object/ELF supply factual pins; they do not claim these new calls passed. Only Root dispatches and publishes normal refs. The author has made no H start, test, Python import, compile, Z3 call, candidate execution, or shared installation modification.
