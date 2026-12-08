# Exact transport and startup review checklist

Status: PRETEST source. Four new pure data tests are written but not executed.
No native, learning, policy child or SQLite task invocation has occurred.

The entry module is `experiments.stateful_tool_mapping_v1.startup` and requires
Python `-I -S -B`, with only the explicitly reviewed project root inserted by
the outer launcher. `prepare --path ABS_LAUNCH_SPEC --sha256 EXACT_SPEC_SHA`
does no native or task dispatch. Its spec fields are schema, root, run_id,
native_binary, native_build_receipt, native_source_manifest,
initial_batch_task and clock_policy. File references are exact `{path,sha256}`.
The schema is `hepta.fixed-mapping-eight-call-launch.v1`. Initial task is the
ordinary batch task with `[14]`, exact old14 inputs and two original windows.
The original native binary/build/source and producer host config must match
the root-reviewed actual gate. Missing runtime pins cannot be filled with
placeholder digests or described as passed.

Only after that gate does `execute --path ABS_PREPARED_ROOT --sha256
EXACT_PREPARED_SHA` run the single fixed trajectory. It creates one RUN-INTENT;
there is no resume/retry option. A failed/unknown launch is reconciled from its
original directory, never by rerunning the same request or changing its ID.

After either a normal or failed returned run, the archive code enumerates every
listed public/audit byte, creates one deterministic tar, then reads and hashes
every member. It preserves failures and partial controller/native/process
records. The archive has an exact roster, original lengths and SHA values.
Signer custody and private SQLite/owner state remain in the owner directory;
the export does not claim to contain them or distribute keys. Public policy
copies never receive any of the audit originals beyond their strict stdin.

`RESULT.json` records task mechanism/cost before archive work. The distinct
archive return records index/compression/full-readback cost; final stdout also
reports root CPU through return. Timers overlap only where explicitly nested;
no nested CPU is added to reaped-process totals. A successful task with failed
archive remains an incomplete delivery, returns nonzero and retains both
original reports. Partial task decisions are counted from persisted originals,
not just from a Python function that might fail before returning its list.

The third actual probe is checked against the complete fixed prefix before
native training, including allowed values and the bijection. This owner-side
data admission receives only public bodies and does not inspect private
mapping. It cannot create a probe outcome or a native current-use capability.
