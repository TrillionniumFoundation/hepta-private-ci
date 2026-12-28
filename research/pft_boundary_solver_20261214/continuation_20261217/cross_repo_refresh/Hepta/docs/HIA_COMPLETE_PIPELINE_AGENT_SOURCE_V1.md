# Explicit complete-pipeline Agent source export

This is an administrator-selected, source-export object route through the
existing twelve HIA Agent tools. It is separate from the five public
build profiles and the module-built classic compiler profile. It does not
add a tool, a caller-selectable filesystem path, an installation alias, or
an execution/adoption route.

## Selection and provenance

The administrator must provide all six fields as one closed selection:

| Field | Meaning |
| --- | --- |
| complete_pipeline_source_profile | hepta.hia.agent.complete-pipeline-source-object.v1 |
| complete_pipeline_source_root | The exact source export used by the fixed worker launcher |
| complete_pipeline_source_manifest | The existing complete workspace compiler build.json |
| complete_pipeline_source_manifest_sha256 | Independent SHA256 of that entire manifest |
| complete_pipeline_source_cold_report | The original successful cold report for the same source export |
| complete_pipeline_source_cold_report_sha256 | Independent SHA256 of that entire cold report |

The source root must equal the configured worker directory. Runtime checks
both the operator read policy and protected paths before accepting the
manifest, cold report and fixed compiler filename. The worker runs only
the fixed isolated source launcher, with -I and -B. Agent tool requests
cannot override these fields or supply an arbitrary manifest.

Selection rereads the official complete source authority, original manifest,
cold report and compiler executable. All eleven cold checks, complete source
identity and compiler image digest must agree. An operator pin is executable
authority, not a proof that the compiler implements its specification.
Selection and retained receipts do not execute or authorize the generated
object.

The original public API refuses other active producers and ambient
HEPTA_HIA_*_MANIFEST variables. This route preserves that check. It never clears
administrator environment variables or enters an old native-helper scope to
make the new producer acceptable.

## Existing tool flow

Read hia_describe and the server-issued profiles/examples. Create a
compile-only context with no baseline, no foreign buffers and the exported
entry name. Its objective requests artifact-byte accounting and
core_admission only.

hia_candidate accepts only import with format core-json: explicit primitive
Core v8, one closed workspace module and the existing scalar export ABI.
It retains the original input, canonical Core, workspace, source context,
source binding, source manifest, cold report, operator manifest and complete
compiler executable. Composite/nominal input remains rejected even when
hosted normalization could produce primitive canonical bytes.

hia_verify supports only a core subject, base_program null and
core_admission. It performs actual whole-Core admission and framing; it does
not claim machine refinement. hia_emit requires at least one such original
receipt for the same context and candidate, canonical codegen and object
output. It calls the actual public build_core_pipeline_object API.

The inner API owns the bounded compiler process, complete output capture,
ELF object symbol checks and two-file publication transaction. The Agent
retains core.o and workspace.receipt.json as full original bytes, together
with the outer context/candidate/source/verification bindings. Retained build
readback repeats the nonempty Core-admission requirement, exact original
joins and object checks. Completed request replay does not invoke the
compiler again; changed original bytes or selection reject the replay.

Evaluation, adoption, rollback, slots, lowering inspection, machine plans,
foreign buffers and other output kinds are unsupported. The old five public
build profiles, default Agent behavior and module-built classic route retain their
separate selections.

## Budgets, failures and evidence

The pipeline retains its limits: at most 20 seconds for its public call,
1 MiB operator manifest, 4,198,400 bytes compiler bundle, 8 MiB input,
1 MiB object and 64 KiB stderr. The Agent passes no more than the remaining
context budget. The producer charges its selection/import preparation
before passing the remaining amount to the unchanged public API; exhaustion
causes no public API invocation. This does not establish a hard real-time
deadline across Python call boundaries or the entire MCP transport.

The inner receipt and all of its false qualification fields remain unchanged.
The outer description separately records default_backend_changed=false and
MCP_transport_qualification_claimed=false. Inner stream hashes, lengths and
completion flags are capture metadata, not retained stdout/stderr bodies;
the outer diagnostic never invents an inner stderr body.

On failure the original exception, cause and actual pipeline_capture remain.
Any observed partial files and failure diagnostics are retained separately.
A receipt or accepted request is not permission to execute a target.

## Validation scope

CompletePipelineAgentSourceTests defines eight finite Source methods. They
require the real regenerated source authority, schema and service/store
logic. Only the bottom process edge is controlled; data-only ELF and cold
fixtures are explicitly labelled Source observations. These controls cover
the real public API call path, original-byte custody, restart replay,
structured-domain refusal, missing/cross-context receipts, failure rollback
and preparation-budget exhaustion. They cannot qualify the real compiler or
MCP transport.

The current catalog preserves all twelve caller input schemas. Its two new
result branches require the explicit complete-pipeline marker and leave every
previous result schema as the complete unselected branch. Existing v8/v9
compiler-family discovery and explicit export order remain unchanged.

The separate `CompletePipelineAgentNativeTests` entry requires the final
matching-source cold report and a new evidence directory. It builds the real
complete compiler bundle, launches the fixed worker with `-I -B`, and sends
discovery, artifact, context, candidate, verify and emit requests. Every request
uses a fresh worker process. Three additional fresh workers replay the original
candidate, verification and emission requests and must return the exact retained
responses. `strace` observes one actual sealed-descriptor compiler execution
during emission and zero during all three replays. The original process traces,
requests, responses, object and inner receipt are retained. No process edge is
mocked in this native entry, and missing cold inputs or tracing support fail the
gate instead of skipping it.

Run the complete source controls and actual native entry separately:

```bash
python -B tools/run_hia_unittest_gate.py tests.test_hia_complete_pipeline_agent.CompletePipelineAgentSourceTests
HEPTA_HIA_CORE_MODULE_GRAPH_COLD_REPORT=/absolute/current-cold.json \
HEPTA_HIA_COMPLETE_PIPELINE_AGENT_EVIDENCE=/absolute/new-agent-evidence \
python -B tools/run_hia_unittest_gate.py tests.test_hia_complete_pipeline_agent.CompletePipelineAgentNativeTests
```

The Runtime's paired source must separately admit the six-field closed
selection, fixed launcher, read/protected-path policy and terminal markers.
This repository's worker-protocol run is not an MCP transport run. Source,
native and MCP qualifications require their own completed evidence for the
final source identity; catalog presence alone is not qualification.
