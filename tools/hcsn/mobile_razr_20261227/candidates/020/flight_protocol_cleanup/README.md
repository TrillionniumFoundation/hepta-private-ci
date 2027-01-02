# Flight020 scoped prepare protocol and normal empty-close overlay

This is a HOST-qualified candidate for combining with product 568766020. It has not been installed or exercised on the phone by this agent. The parent is the exact final019 JAR `1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65`.

## Actual failures and bounded changes

Flight019 requested a 12,000 ms first prepare while the server's unaffiliated Request deadline ceiling remained 10,000 ms. The phone returned `REQUEST_DEADLINE_TOO_LONG` before model inference or business input. The new server hook admits only the first actual authenticated, typed Ctrip/user10 prepare in the existing GeneralAppLaunchBudget owner. The maximum is 12,000 ms, bounded by the original 21,500 ms permission preparation and lease, with at least 6,000 ms retained for following phases. Original request-object identity, original bytes, original deadline and lease remain checked on every use. Unowned requests and other operations retain their original caps. This does not extend any historical or in-flight request.

The normal close response already reported current live-task and Recents absence, unchanged protected history and a drained broker. The client still passed the 44-field response to a 42-field recovery parser. It then rejected it with `RECOVERY_FIELDS_DIFFER`. The new normal-only route requires the existing private, root-peer-bound NormalCleanupReply constructor and its original same-thread, current-resource, exact-response-object, immutable-response and single-use claim checks. It adds a cloned phase validator using the receipt's captured original interval. The legacy recovery validator and all its original methods remain unchanged.

The parser recognizes only the declared retained-empty marker, `NOT_STARTED`, empty owned tasks, known live and Recents absence, no foreign or unknown identity, exact activation metadata, finished scoped surface-retirement diagnostics, and two current history reads within the captured close interval. It accepts either no policy failure or the exact bounded closing-census `PROFILE_MONITOR_LIFETIME_CHANGED` event with matching method chain and captured request/lease interval. All other policy failures remain refusals. Original operation-failure and cleanup-failure checks are retained. Surface shutdown diagnostics cannot independently prove absence or permit resumed model/input execution. The existing later worker-drain/model-cleanup/final-publication logic is not changed.

The capability-less legacy path still refuses the original historical response. Serialized JSON cannot create a current normal-close capability. The historical failed task RESULT and all raw phone evidence remain unchanged; normal recovery of that old task was separately performed and verified by ROOT.

## Exact implementation boundary

The joint overlay has seven classes: four replacements and three added helpers. No package assets, model weights, native libraries, keys, Android resources or other parent entries change. Three original methods receive narrow hooks; three new methods are exact original clones with the documented normal-close substitutions. All existing fields, methods, synthetic accessors and handlers remain present. The ASM verification reverses the declared changes and compares the complete original class structures.

`CLASS-DELTA.json` contains every before/after class SHA. `SOURCE-MANIFEST-r2.json` pins all Java sources, ASM tools, tests and build/qualification drivers. `FREEZE-FLIGHT020.json` and `HANDOFF.json` bind the final JAR, overlay, complete qualification and original counterexamples.

## Qualification and scope

The final-JAR runner compiles the same tests against the exact supplied final JAR and checks every overlay class SHA before execution. Current coverage is 315 distinct checks: joint server budget36, budget inverse31, normal close57, normal inverse17, unchanged client budget84, and original client inverse90. Six separate controls execute the original019 classes and reproduce their expected refusals. Repeated runs are not added to this count.

The normal-close behavioral fixture uses the unchanged historical phone response, the actual private NormalCleanupReply constructor, actual claim/parser/finally-retire code, and explicitly synthetic HOST resource/root-peer/clock ports. These ports never appear in the production overlay and confer no phone authority. The tests cover wrong thread/peer/current resource, changed or copied response, reuse, original deadline and lease, unknown diagnostics, failed shutdown worker, stale history, altered protected history, foreign tasks and unknown identity. They do not prove a new Ctrip query succeeds or that 12 seconds is sufficient on the next phone run.

Two development failures are preserved: normal-build-r1 failed JVM verification after a new cloned method lost an initial frame; r2 recomputes frames only for that new method. qualification-final-r1 stopped on the inherited suite's `check_count` reporting schema; the r2 runner reads that existing field without changing a test or assertion. Neither failed report is relabeled as passing.

## Final combination qualification

Run `qualify_final_jar_r2.py` with `--jar`, `--jar-sha256`, `--inputs-sha256` from HANDOFF, and a new create-only `--out` directory. It performs only HOST compilation and JVM checks. It does not sign, install, contact the phone, call ADB or operate any app. Other independent020 deltas may coexist as long as these seven qualified class bytes remain exact.

The normal-only parser deliberately does not generalize to active business input, nonempty owned tasks, a scoped wake activation, or other latched policy failures. Those paths retain their prior admission and recovery behavior.
