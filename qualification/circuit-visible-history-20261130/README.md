# Circuit routing from the observed visible history

Source parent: `48ad021075fbd44663a8166468a151fc28359ed3` (#7559), following the
separate frozen-router numerical refusal patch. This is a research candidate.

## Representation defect and change

The original prompt router consumes only `task.input`, while the Cells consume
the full already-observed `task.messages`. Two requests can have the same initial
prompt and different latest tool results. The old representation maps them to
the same vector, so additional training or merging cannot choose a distinct
route for each of these histories.

Add opt-in `VisibleHistoryRouterPlan`. It hashes the role and lexical tokens in
the existing `visible_request` whitelist, weighs each message by `2**(-age)`
from the newest observed message, then applies the same L2 normalization and
unit bias. It never reads targets, final answers, trajectories, hidden verifier
parameters or future observations. Message recency is an input representation;
it is not physical-time neuron dynamics.

The profile is explicit as `visible_history_role_recency_v1`, the router schema
is `hepta.visible-history-graph-router.v1`, and the online state schema is
`hepta.online-router-history-state.v1`. Fit, cold inference, append and merge all
use these same coordinates. Mixed profiles and relabeled state schemas are
rejected; profile changes require a new fit. History byte/message counts join
the existing independently checked prediction trace.

`RouterPlan`, its serialized fields, its v4 schema, and its default prompt-only
feature rule retain their semantics. Existing source/runtime digest checks
still bind actual code bytes; no old artifact is silently rebound.

Example with the existing bundle entry:

```python
plan = circuit_router.VisibleHistoryRouterPlan(
    circuit_bundle.execution_binding(), feature_dimensions=16, ridge=0.1
)
bundle = circuit_bundle.fit_bundle(
    records, models, graphs, budget, materials, out,
    router_plan=plan, router_update="append",
)
```

## Actual controlled observation

Both arms use the same initial prompt, Cells, declared graphs, 34 router
coefficients, ridge, current visible histories, and call budget. The newest two
tool observations have their order reversed. Providers are explicitly scripted;
the existing repository business verifier actually executes their proposed
patches. Evaluation uses the known authored history semantics, not an independent
generalization cohort.

| Arm | Successful business checks | Training calls | Evaluation calls | Router parameters |
| --- | ---: | ---: | ---: | ---: |
| Original prompt-only | 1/2 | 8 | 4 | 34 |
| Visible history | 2/2 | 8 | 4 | 34 |

This demonstrates removal of the specific input-aliasing failure. It does not
show learned topology or improved Cell weights, and it is not neural model or
real-user efficacy evidence. Feature extraction performs additional work; no
speed advantage or complete system-cost comparison is claimed.

## Validation

The final combined source passed 44 original/new tests in 34.961 seconds. They
cover actual numerical fits/merges, complete repository business verification,
the original public bundle Predictor, cold load, append, merge, profile/schema
drift rejection, zero provider loads/calls on incompatible append/merge, hidden
labels having no effect, observed role/order sensitivity, and trace tampering.
Original router and bundle controls remain included. No neural forward is
performed by the scripted providers in this suite.

Original `just fmt`, scoped `just fmt --check`, and whitespace checks exited
zero. Tested/final source identities are retained; formatting preserves each
source AST. No tests followed final formatting. All 11 data members of the
12-member execution archive were reopened and matched its manifest. Exact-head
hosted CI, full workspace/platform checks and production integration remain
separate requirements.
