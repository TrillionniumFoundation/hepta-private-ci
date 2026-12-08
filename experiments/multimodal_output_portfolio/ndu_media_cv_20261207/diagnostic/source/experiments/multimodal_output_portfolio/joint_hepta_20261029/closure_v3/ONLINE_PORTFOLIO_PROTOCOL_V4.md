# Initial-public planning and a paid online continuation chooser

Status: specified before reading the current formal CAL outcomes; not executed.
This is a new study. It does not replace, append to, or reinterpret the frozen
38,400-request sampled headroom population.

## Question and primary comparisons

The current offline study tests whether the realized shared-draft state helps
choose a continuation. It does not charge a deployed Q query, and its global
static control uses one schedule across all sources. This follow-up executes the
choice inside the live request and adds a contextual open-loop planner that can
choose an entire no-prefix schedule from the initial public input.

The five prespecified arms are:

| Arm | Actual decision time | Information used | Committed work |
|---|---|---|---|
| `stop0` | After encode | No predictor query | STOP and delivery |
| `global_fixed` | Before the request | Existing TRAIN_STATIC-selected schedule | One of all 41 schedules, common across sources |
| `initial_public_q41` | After encode, before any content transition | Complete initial public vector | One entire legal schedule; subsequent innovations do not change it |
| `paid_prefix_input_history_q5` | After a paid shared transition | Initial latent/public information plus current deterministic history | One of STOP/image/audio/video/text, then STOP |
| `paid_prefix_innovation_q5` | After a paid shared transition | The actual realized public prefix state | One of the same five continuations, then STOP |

The primary contrast is `paid_prefix_innovation_q5` minus
`initial_public_q41` on full-invocation CE. The direct information-ablation
contrast is innovation minus paid input/history. Innovation versus global fixed
and STOP0 remains mandatory. The contextual planner versus global fixed is also
reported. All four ancestors and every negative contrast remain in the report.

Even a positive result establishes performance for these fitted finite policies,
not optimality over all state-dependent or multi-step policies. The innovation
arm still pays a fixed shared prefix; it does not implement an initial decision
whether to acquire that prefix.

## Frozen inputs and fitting

Retain the same four original width-32, depth-1 mean-forward checkpoints and their
file/tensor pins. No generator, encoder or actor optimization is performed. The
sampled core, terminal emission, service tariff, budget 140, horizon 2 and
`logical_zero` resource observation remain explicit execution-profile choices.

The two Q5 heads are the already TRAIN-fitted innovation and input/history heads
from the parent study's `FROZEN_BEFORE_CAL.json`. They are imported by exact array
identity into a new policy schema. Their values are not selected, refitted or
tuned using the parent's CAL results.

For each ancestor, fit a new Q41 head using every row of the parent's independent
TRAIN_STATIC population: 32 sources, four draws per source, and all 41 schedules.
One feature row is the initial encoded state plus complete public input and
logical metadata after the encode fee: remaining 130 service credits, initial
140, step 0 and horizon 2. No prefix or future noise enters this vector. The 41
labels are each schedule's mean `exp(-2 * full_invocation_return)` over all four
draws, including failed requests. Source IDs are used only for grouping and for
constructing the registered public input, never as predictor coordinates.

Use the same fixed float64 ridge objective, lambda .001, unpenalized intercept,
TRAIN-only coordinate means/scales and exact constant-coordinate handling. A new
output-count-aware schema supports 41 columns; do not change or pretend that the
old five-output loader already restores a 41-output head. Four-fold source-held-
out diagnostics use `source_id % 4`, with no hyperparameter search or action
selection from CAL. Negative affine predictions are counted and reported; their
ranking is not clipped or transformed. Exact ties use the frozen canonical
schedule order.

Historical fixed-policy labels do not contain the new Q41 query cost. They are a
declared training proxy. Only the fresh online DEV measures the actual policy's
complete charged return. The different output counts also have different
allocated parameters and MACs; there is no parameter-equality claim. Actual
feature/query time is charged in both contextual arms.

Before any fresh DEV source is constructed, a separate binding receipt must pin
the parent TRAIN seal, every original and imported head, the new Q41 heads and
normalizers, all source code, the execution profile, the fresh seed plan and all
global static choices. A missing or changed parent seal fails admission. The
binding values are materialized after the parent study completes; their
population and selection rules are fixed by this document now.

## Fresh DEV population

Use namespace `closure-v4-sampled-online-portfolio-20261207`, role `DEV`, and the
registered data namespace suffix `/dev`. Construct 32 new sources, four prefix
draws and four separately seeded future draws per source, all four ancestors and
all five arms. This is exactly 10,240 actual complete runtime invocations and at
most 40,960 delivered modality files.

Seeds depend on this new namespace, ancestor identity, source ID, prefix draw,
future draw and stream tag. They never depend on the chosen arm or schedule.
Policy, prefix-core, continuation-core and terminal-emission seeds are distinct
int63 values. The first actual content transition uses the prefix stream, later
content transitions use the continuation stream, and final emission uses its
own stream. A STOP0 request leaves both core streams unused. No raw seed, future
state, private target, observer result or file path is passed to a selector.

For each source/prefix/future block, interleave all four ancestors and five arms
in a fixed shuffle derived from order seed 9700502 and the block identity. Each
arm reruns its own complete request and pays its own prefix. Do not copy a saved
post-prefix state or reuse another arm's output to avoid computation. Run eight
complete four-source blocks of 1,280 requests on one qualified physical CPU
environment, with one Torch/BLAS thread and a declared nice value. The actual
environment and process boundaries must be frozen before DEV; they are not
assumed equivalent to the parent study's cost law.

Compute CE by averaging full-population `exp(-2R)` before taking the logarithm.
Use 2,000 paired source-cluster bootstrap replicates with seed 9700503, retaining
every model, arm and draw of a source in each resample. Report nominal intervals
without an unannounced multiplicity or hardware-independence claim. No DEV
early stopping, seed replacement, arm deletion or hyperparameter change is
allowed. Failures remain in every relevant population and selected failure mass.

## Minimum implementation boundary

Add new modules and a new profile; leave all prior runtime and evidence snapshots
unchanged. Suggested responsibilities:

| New component | Contract |
|---|---|
| `portfolio_ridge_v4.py` | Owned, read-only float64 parameter arrays; explicit 5/41 output count; exact import provenance; `predict(public_vector)` only |
| `online_portfolio_policy_v4.py` | Closed registered policy types; fixed canonical argmin; a Q41 choice commits its complete schedule; Q5 choices occur only after the actual shared transition |
| `sampled_portfolio_runtime_v4.py` | Runtime-owned initial/prefix state, budgets and four RNG streams; live policy queries inside measured execution; original registered observer only after real delivery/readback |
| `fit_online_portfolio_v4.py` | Reverify every parent TRAIN_STATIC row/file and parent Q5 seal, recompute only initial public features, fit Q41 and freeze all policy state before DEV |
| `evaluate_online_portfolio_v4.py` | Full fresh population, interleaving, per-request full-invocation meter, complete archives, all arms and failures |

The current closed sampled runtime accepts only its registered strategies. Do
not monkeypatch its actor, pass an arbitrary target-aware callback, or execute a
private branch before deciding a live action. A new closed executor/profile is
required. Its public selector interface accepts only a copied numeric public
feature vector and the canonical feasible action/schedule set. The runtime owns
all source identity, observers and RNG state, and never exposes them to the
selector.

The runtime may cache the initial public feature vector inside the measured
request for the paid input/history arm. After the real shared transition it
replaces all noisy ordered-state coordinates and feedback descendants with the
initial values while retaining the current deterministic history, exactly as in
the parent Q5 training view. The current shared-only/no-verify prefix is the only
profile for which that information-ablation mapping is certified.

Each query receipt records feature-schema and head identities, the public-vector
hash, the complete predicted value vector, canonical choice, query start/end
CPU/wall, state digest before and after, and RNG digests before and after. Query
execution must leave model/state/streams unchanged. The next action ledger
interval already spans selection plus action computation, so feature/query work
is included exactly once in that physical charge; separate query timings are a
diagnostic subset, not an additional fee to sum again. Service credits for a Q
query are zero under this profile, while its actual CPU/wall is priced. The
outer full-invocation timer covers preflight identity checks, directory setup,
queries, generation, codecs, readback, observer and audit work through return.

Initial public input/registered target construction and policy-file loading are
outside the per-request timer and enter whole-process cost. All online feature
construction, normalization, matrix multiplication, argmin, state/RNG guards and
query serialization remain inside it. An admitted query exception is a retained
failure with the work already performed fully charged; no private fallback
schedule or success-only retry is allowed.

## Qualification before fresh DEV

Required actual tests include:

1. Exact Q5 parameter-import prediction equality; Q41 normal equations, complete
   source folds, frozen array restore and rejection of changed source/head pins.
2. A Q41 choice commits its schedule even when later innovations change, and
   never calls the post-prefix Q5 head. The innovation Q5 head sees the actually
   executed prefix; the blind view is invariant across its prefix draws.
3. Runtime query arguments contain no source IDs, targets, raw seeds, observers
   or future arrays. Queries do not advance any RNG or mutate generation state.
4. With the same chosen action path and four-stream plan, actual delivered media
   hashes match an independently executed fixed path; the online request still
   retains its extra measured feature/query costs. Bitwise output equality does
   not imply equality of physical cost.
5. STOP0 and static arms execute no Q query. Legal schedules respect complete
   STOP/delivery reserves; a query fault and a late observer fault retain their
   entire cost/failure mass. Empty or missing successful outputs cannot pass as
   delivered four-file requests.
6. A separate integration namespace covers every arm/ancestor, exact planned
   grid, all four delivered files, actual query counts, frozen pre-DEV identities
   and complete archive readback. It does not consume the fresh DEV namespace.

Do not begin this study until the parent 38,400-request run has completed,
the new source and runtime pass qualification, the complete pre-DEV binding is
sealed and a physical measurement window is available. This protocol makes no
claim that the chooser will win; a negative result is retained with the same
comparisons and complete cost boundaries.
