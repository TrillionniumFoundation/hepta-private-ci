# Latest control research and standalone runtime: substantive extension

Audit date: 2026-12-27. All reads below are pinned to `hepta-private-ci` main **beab161a409ec0c621d016065c632a7af905cae3** or `hepta-runtime` research branch `codex/wsp-smallhcsn-standalone-context-20261205-30796` at **9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e**. This is a targeted content audit, not a claim that every runtime file or test was semantically reviewed. No remote effect, GPU fitting, frozen compiler/evaluator modification, or new model-quality experiment was performed in this extension.

## 1. What the latest main actually establishes

The three new experiments use the **same six stored control parameters, four retained free coordinates, two input coordinates, 64 time steps, fixed identity head and eight-update limit**. Their cell is `hepta.hcsn.fixed-H.moving-phase.endpoint-implicit-Euler.v1`, with state `(x,v,b)` and a nonlinear Call/regenerative-Risk field. This is a different operator from the dense input-conditioned frozen-Erlang `(b,ready)` stem.

The actual `QUALIFICATION.json` files were read, including checks, operator constants, channel losses, source identities, retained drift and initial/final parameters. README and THEORY contents explicitly identify all three shared-parameter fitting methods as derivative based. Zero pullback/VJP calls and zero GPU use do **not** make them literal knowledge-to-weight construction.

| Saved experiment | Final margin SSE | Final Risk SSE | Final total SSE | Actual finding |
|---|---:|---:|---:|---|
| Initial common state | 3.8947498863 | 0.0404243728 | 3.9351742591 | Same initial parameters and target |
| Feasible-target aggregate GN | 0.2217170476 | 0.0713423069 | 0.2930593545 | Total falls 92.55%; Risk **increases 76.48%** |
| Euclidean Pareto | 3.8926933400 | 0.0357461448 | 3.9284394848 | Both fall; margin improves only 0.0528%; 61 candidate replays, 53 rejected |
| Common-curvature Pareto | 3.4423880186 | 0.0301667888 | 3.4725548073 | Margin falls 11.61%, Risk falls 25.37%; eight accepted unit steps |

All three preserve the **specific** sixteen-step zero-input retained trajectory with recorded zero drift. This is not retention of arbitrary trajectories. Curvature-Pareto's eight mixing coefficients are all zero: it selected the preconditioned Risk-gradient endpoint throughout, while still evaluating the margin gate. Its result is not evidence of an empirically useful varying interior mixture. These are finite synthetic outcomes, not independently demonstrated foundation-model or general nonlinear architecture advantages.

Primary saved evidence: [feasible qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/feasible_target_control_20261227/results/prespecified/QUALIFICATION.json), [Pareto qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/pareto_shared_control_20261227/results/prespecified/QUALIFICATION.json), [curvature qualification](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/curvature_pareto_control_20261227/results/prespecified/QUALIFICATION.json), [curvature result and preserved comparison](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/curvature_pareto_control_20261227/RESULT.md).

The useful engineering lesson is to keep **actual per-role acceptance gates**, especially Risk/VERIFY, separate from an aggregate scalar objective. Common-curvature theory uses `B = (JQ).T @ (JQ) + 0.001 I`, Cholesky whitening by `L^-1`, and a minimum-norm gradient combination in the common metric. It is not a globally optimal NDU law. It belongs to a separately authorized fitting/optimization path, not to the present literal-programming construction. [Theory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/curvature_pareto_control_20261227/THEORY.md)

## 2. Best supported candidate for explicit nonlinear construction

The strongest directly reusable, **non-fitting** component is the feasible-target experiment's causal inverse-dynamics witness. For an admitted held boundary `bar_b`, desired margin `m`, and previous state, compute:

\[
b^+=(1-\beta)b+\beta\bar b,\quad x^+=b^++m,\quad
v^+=\frac{v+h\epsilon x^+}{1+h\epsilon\gamma},
\]

\[
u=\frac{x^+-x}{h}+\kappa x^++A c(x^+;b^+)+B P(x^+;b^+)+v^+,
\quad \ell=\log\frac{\bar b-b_-}{b_+-\bar b}.
\]

Here `beta = -expm1(-lambda*h)`; all coefficients and field definitions are declared physics. The actual experiment's `construct_targets` authors these controls before any fitting. Its `physical_replay` then consumes each preceding **solved** state, rather than teacher-forcing the prescribed state. Recorded maximum state/output discrepancy is **3.3306690738754696e-16**, equation residual **1.1102230246251565e-16**, with strictly positive boundary-reachability and static-image gaps. [Construction and free-replay source](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/feasible_target_control_20261227/run.py), [inverse and reachability theory](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/beab161a409ec0c621d016065c632a7af905cae3/tools/hcsn/feasible_target_control_20261227/THEORY.md)

This supplies an executable nonlinear temporal operator with explicit coefficients and a verified finite replay. It does not supply a generally useful learned representation or a billion-parameter foundation. Turning the witness into a state-feedback controller is a sensible next implementation: compute the same equations from the admitted current state and target at each step. Disturbance robustness, unknown dynamics and task advantage against suitable controls remain untested.

The associated PFT constraint matters: physical per-time feasibility does not imply representability by a shared affine weight matrix. The retained shared design is **128×4**, rank four; its raw-control range residual is **3.4884349795563407**. Because this task's identity head and margin/Risk geometry are injective, exact membership in that retained design image is necessary and sufficient for exact zero SSE. The numerical residual is not itself an exact nonmembership proof or an output-error lower bound. Authored control operators, added admitted features or a new representation can enlarge the admissible model class; silently relaxing anchors cannot.

Our current protected lane computes `Bx` independently of the nonlinear complement. Therefore it cannot demonstrate this temporal operator's benefit. A new typed dynamic head must actually consume a declared physical state/operator output. The existing `phase_primitives.py` already separates first-hit, endpoint probability, renewal count and moment inversion, but its two-state law must not be relabeled as the runtime's six-bin/three-refractory-phase law.

## 3. Runtime branch: substantially richer physics, narrowly bounded deployment surface

The actual `weight_smallhcsn` implementation has eight neurons, six ticks, six active spatial bins, three refractory stages and one unused state. Each neuron carries probability and signed-mark mass. At ticks 0/2/4 it recomputes drift/cost, a scalar QVI boundary root and physical operators. Boundary changes remap mass; a full reset CTMC produces repeated-event counts; a killed-event generator separately produces first-hit probability; a discounted reward resolvent produces continuation value. Upper spatial outflow is reflected in this fixed implementation. These are finite operators with fixed equations, not a general QVI solver. [Physical source](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn/physics.rs), [actual six-tick graph](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn/model.rs)

Each of four receivers emits five named features: analytic continuation, **single-lower-boundary first hit during this tick**, signed event-count rate, event-count rate and normalized active margin. First hit includes boundary-remap events and is not lifetime first hit across all six ticks. A private, non-deserializable producer witness binds exact F32 feature bits, artifact/profile/input/evaluator identities, emitted tick 5 and operator-refresh tick 4. Probability range checks alone cannot turn a reset count into a first-hit probability. This is an especially valuable contract to preserve in the new stem. [Profile semantics](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/docs/weight-runtime/SMALLHCSN_PROFILE.md)

Actual public pure interfaces are:

```rust
bind(manifest: &[u8], artifact: &[u8], input: &[u8]) -> Result<BoundModel>
inputs(raw: &[u8]) -> Result<Inputs>
evaluate(&BoundModel, &Inputs, &Deadline) -> Result<Output>
evaluate_traced(&BoundModel, &Inputs, &Deadline) -> Result<(Output, Vec<TickTrace>)>
```

`bind_hidden_candidate` additionally requires the existing opaque `PreparedPlan`; a serialized semantic receipt is not authority. The opt-in `evaluate_research_traced(..., ResearchGraph)` explicitly identifies changed graph topology. Its final-tick tied-receiver-mark option is a graph change, not a pure weight edit, and does not alter the normal sender40 route. [Exports and bindings](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn.rs)

The current session surface is deliberately small: **40 editable sender drive/bias parameters**, eight neurons, 80 queries, nine raw features, two choices, artifact ≤131,072 bytes and raw input ≤65,536 bytes. The other ten tensor payloads remain protected. It cannot admit a 0.1B/0.5B/1B model. The original explicit-file binding and session sender binding have different permitted edit scopes; neither is a general large-model loader. [Exact bound layout](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn/bound_io.rs), [session](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/docs/weight-runtime/SMALLHCSN_SESSION.md)

Its semantic map also prevents misleading parameter accounting: of 192 stored recurrent coordinates, the canonical mask/program makes 48 structurally eligible and 144 inert. Sender mark weights have no arithmetic path to final scores in the original boundary-only/receiver-only graph; raw boundary weights are inactive in its QVI mode. Structural eligibility is not measured causal benefit. Raw heads are not certified Call/Put, Belief, learned Continuation Q or global NDU outputs. [Semantic map](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn/semantic.rs)

## 4. Compiler, quality gate and recovery implications

`smallhcsn_compile` binds 480 explicit query/choice/slow-tick rows and canonicalizes their order before solving a **supervised 10×4 quadratic fit**, with ridge 0.02, protected-key penalty 0.25 and a norm constraint. It checks represented-F32 radius after materialization. This is useful source-bound editing engineering; its zero model forwards do not make it zero-compute or literal authored knowledge. Protected keys are a quadratic penalty in this solver, not the exact nullspace preservation used by our discount patch. [Native compiler](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_artifact_smallhcsn_compile.rs), [actual objective/fit](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_smallhcsn_proposal_math.rs)

The existing transaction separately evaluates parent, candidate and restored parent; checks actual physical residuals, declared MSE reduction and nondecreasing correct count; performs the exact inverse even for an accepted candidate; and requires fresh restored outputs to match parent bytes. Persistent owner/session/journal bindings remain essential. The finite NDU planner chooses within a small assumed law and budget; it does not verify caller utility/probability calibration or activate the candidate. [Execution](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/src/mcp/weight_artifact_smallhcsn_execution.rs), [finite policy](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/docs/weight-runtime/SMALLHCSN_FINITE_POLICY.md)

Qualification must remain precise. The native-compile document reports eight executed synthetic controls for an isolated pure-math kernel, but explicitly says that author had **not yet typechecked, compiled or run the integrated wrapper/session controls**. Finite-policy/session controls are authored requirements, not recorded passes. This extension inspected source and documents, not a successful Rust CI or MCP execution receipt. [Native compile status](https://github.com/TrillionniumFoundation/hepta-runtime/blob/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e/docs/weight-runtime/SMALLHCSN_NATIVE_COMPILE.md)

## 5. Consequence for the common stem and next evidence

The defensible architecture is a shared, typed operator stem with separate protected symbolic rules and explicitly stateful physical features. PRED can consume admitted first-hit/renewal distributions; CTRL can use the known inverse-control operator; VERIFY checks equations, per-role quality and provenance; ACT only proposes effects; MEM retains source-bound exact facts separately from decaying phase state; LEARN prepares reversible patches. PERC still needs an authenticated frontend. These are proposed role bindings, not capabilities established merely by naming head columns.

The next meaningful direct-programming experiment is a **predeclared state-dependent task**: same current input, different admitted histories, different required physical response; compare the explicit stateful primitive with a state-reset/ablated counterpart, retain the direct analytic solver as a baseline, and evaluate actual replay. That can establish a bounded temporal capability without fitting. It cannot by itself establish that a large dense body is useful; the analytic baseline may be equally accurate and much cheaper.

No audited latest result closes the broad claim that direct literal weights yield a generally superior nonlinear foundation model. The closed pieces are specific: finite physical realization, constrained edit feasibility, truthful semantic separation, CPU-authored operators and actual finite replay. Large-model runtime admission, source-authenticated frontends, useful seven-family differentiation, independent task advantage, and autonomous improvement remain distinct open evidence requirements. Existing fixed-profile limits and frozen evidence should be preserved while a new explicitly versioned stem profile is qualified.
