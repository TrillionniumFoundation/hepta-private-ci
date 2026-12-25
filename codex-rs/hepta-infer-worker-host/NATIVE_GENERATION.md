# Native text/JSON portfolio execution

`AppServerModelDriver::run_generation` runs the finite completion controller on
the existing asynchronous Agentd/App Server path. Every physical step uses the
original `run` boundary, final-use authorizer and durable native journal.

This profile is a structural text-output contract. It checks actual JSON bytes,
declared field names, string values, non-whitespace content and byte bounds.
It does not establish semantic accuracy, media decoding or calibration of the
supplied transition probabilities and utility values.

## Fixed profile

`NativeGenerationProfileV1::from_json` accepts at most 128 KiB. A profile has
1–8 named text fields, up to 256 states and up to 8 refinements per state.
At least one field must be required. Output is bounded by a declared limit of at
most 16 KiB; the final assembled prompt must also fit the native 32 KiB limit.
Every declared state must have a constructible JSON object within its output
limit, including all minimum field contents, names and encoding overhead.
The numerical model has the completion solver's additional work, budget and
horizon limits. JSON parsing and structural checks happen in `from_json`;
numerical validity and feasible completion are checked once when
`run_generation` constructs its execution owner, before native reservation or
model execution. The CLI has already opened its authority and journal by that
later admission point.

Each field occupies one bit, in declaration order. A state's `field_mask`
identifies its exact set of present fields. Masks must be unique. The initial
state has mask zero because no generated output has yet been observed. Emission
is allowed only in states containing every required field. Optional fields let
different completed output portfolios have different modeled utilities.

Every emission and refinement contains a fixed `instruction`. The runtime
selects that instruction by the solver's exact action and state. It includes the
task, profile digest, session, version and previous observed candidate in the
actual prompt. Callers cannot supply a different payload for a selected action
or supply a successor/completion label.

Before creating the execution owner, the runtime checks prompt capacity for
every declared state/action with the actual task, fields, instruction and
session. It uses the maximum version width and reserves twice the declared
output byte limit for embedding a prior valid JSON output as a string. The
same renderer constructs admitted and actual prompts. This conservative rule
can reject a profile whose typical shorter outputs would fit; a declared
16 KiB output maximum alone exhausts the 32 KiB prompt allowance before its
envelope is included. Choose a tighter output limit when appropriate. Capacity
rejection causes no modeled attempt, native reservation or provider dispatch.

The following small profile first generates a required answer, then emits it:

```json
{
  "schema_version": 1,
  "fields": [
    {"name": "answer", "required": true, "minimum_bytes": 1, "maximum_bytes": 2048}
  ],
  "states": [
    {
      "field_mask": 0,
      "emission": null,
      "refinements": [{
        "cost_units": 2,
        "utility_charge": 0.0,
        "instruction": "Generate the answer field for the task.",
        "outcomes": [{"probability": 1.0, "next_state": 1}]
      }]
    },
    {
      "field_mask": 1,
      "emission": {
        "utility": 1.0,
        "cost_units": 1,
        "instruction": "Emit the final answer JSON object."
      },
      "refinements": []
    }
  ],
  "initial_state": 0,
  "budget_units": 3,
  "horizon": 1,
  "utility": {"kind": "expected_value"},
  "maximum_output_bytes": 4096
}
```

The alternative utility spelling is
`{"kind":"entropic","risk_aversion":0.5}`. The example's deterministic
transition is a declaration for an executable contract example, not an empirical
claim that a language model always produces valid JSON.

## Observation and recovery

The runtime first requires `NativeRunOutput::succeeded`, including exact native
terminal correlation and observed owner authority. It then parses the real
output. Duplicate fields, extra fields, non-string values and unsupported
successor masks fail the session. Emission must preserve the selected state's
exact field set. Completion is bound to the digest of those actual output bytes.

Step request IDs are derived from the caller's existing request identity and
step version. The profile and task are also bound into the actual native payload.
Reopening the same journal reconstructs the finite decisions from the journal's
original observations; it does not authorize repeat dispatch of an uncertain
step. Changing a profile under the same request identity creates a native payload
conflict. Keep the original profile, task and native connection configuration for
recovery.

The returned report separates declared modeled units from each native step's
observed token count. Every charged attempt retains its version, action, request
identity and modeled cost. If the native boundary returns an error without an
observation, that final step has `execution: null` and the report's `stop_reason`
records the error. These attempted costs include pre-dispatch rejection and do
not assert physical usage. Unknown physical use remains unknown. Cancelled, failed,
unsupported or indeterminate executions do not complete the task or cause an
automatic retry. Task/profile admission errors return before modeled spending.
After capacity admission, an accepted refinement's valid
bounded JSON fits every subsequent action envelope; numerical feasibility and
the local owner state preserve later decision admission. Process termination
or output I/O failure still requires recovery from the durable journal.

The process integration test uses real Agentd/App Server processes and an
independent test final-use authority with mocked provider responses. It tests
execution, actual byte projection and recovery. It is not neural quality or
production-provider qualification evidence.

## Explicit V2 completion of the observed candidate

`NativeGenerationProfileV2::from_json` accepts a separate envelope with
`schema_version: 2`, `completion_mode: "seal_observed_native_candidate"`, and
`profile` containing the complete V1 profile object above (including its nested
`schema_version: 1`). `AppServerModelDriver::run_generation_exact_candidate`
executes this envelope. V1 and its `run_generation` behavior remain unchanged.

In V2, the terminal utility values the most recent successful refinement's
existing output. The terminal cost is the declared modeled cost of checking and
sealing that candidate. It is still charged; it is not a provider token charge,
measured local latency or monetary bill. The nested emission instruction is
retained in the configuration digest and conservative capacity admission but is
never sent to a model by V2 Emit. Operators must supply values for this explicit
local completion interpretation, rather than treating a fresh generation's
utility or physical cost estimate as a validated local estimate.

The entire V2 envelope, including mode and all nested numerical parameters, has
a distinct digest. That digest replaces the prompt-visible profile digest
before the first Refine; it also binds the final decision and completion.
The existing business request and step version still determine request IDs.
Changing mode, task, session, profile or native connection under an existing
identity therefore cannot silently dispatch a differently configured replacement.
An existing native payload mismatch is rejected before another provider call.

Each Refine still traverses the original final-use authorizer, exact worker
generation and durable native boundary. After the output passes the declared
state projection and transition, V2 retains the actual `NativeRunRecord` and
the resulting session snapshot. Emit requires that exact candidate snapshot,
principal, generation, model alias, source request/revision and output digest;
it prepares and commits through the same owner. It does not call `run`, reserve
a new native execution, synthesize an ordinary request or create a new grant.
It is internal local completion, with no new external delivery authorization.

The V2 report has `schema_version: 2`, `completion_mode`, and `completion` with
the genuine owner receipt, source snapshot, exact output bytes and phase.
Emit's `execution` is deliberately null; its `request_id` identifies the local
completion record. Source token usage remains an optional observation, including
None. A model alias is not an immutable weight identity, and historical
`ObservedReady` is not a current owner-health assertion. The receipt refers to
the Refine execution's usage; it is not an additional amount to add to that step.

Only a committed receipt completes the controller. A known preparation rejection
stops without completion; an uncertain journal write or attempted commit error
reports indeterminate. A returned Prepared receipt is not success. Cancellation
before new local completion rejects it; already committed matching history may
be read back. Recovery preserves the original source in committed receipts even
if the native record later gains usage evidence. Thus the latest Refine step may
contain newer usage while the completion retains its exact historical source.
An uncommitted preparation whose source has changed is never silently replaced.

The CLI process regression includes both modes, exact output/source binding,
same-identity reopening, a controlled local usage update after commit, and
mode/task/utility-only conflicts without extra provider calls. These remain
bounded mocked-provider functional tests, not model quality or production
deployment evidence.
