# Memory-cell lab: executable routes and historical observations

This remains an unsigned experiment and qualification lab. The executable
`examples/memory_cell_lab.rs` uses its explicit local data, model, controls,
retrieval, report and transfer modules. The integration targets
`tests/memory_cell_lab.rs` and `tests/memory_cell_transport.rs` bind those
same local modules through their actual path declarations. They do not route
through a production evaluator or install a model.

The current example contains the real `infer-transfer` command as well as
`smoke`, `run` and `build-smoke`. Transfer decodes the supplied bundle and
retains the original current-revocation input. The command's presence proves an
entry exists; it does not establish an independently retained historical run,
a successful remote transfer, or a production authorization.

Both complete parent documents are retained below. The Source text's strict
corpus and cross-split checks, matched-capacity controls, rejected-candidate
accounting, transfer evidence and requested future observations remain visible.
Its 32-feature/two-head SGD experiment must not be renamed as a different
learning model. A held-out ceiling observation does not prove an advantage.
Query-duplicate checks do not by themselves prove independent source families.

Run IDs, commit/tree hashes, the reported ceiling measurements and workflow
observations in either parent are historical records with their original
scope. Retaining a workflow name here does not reactivate an archived trigger.
The stated snapshot/window criteria, non-production posture and
`superiority_claim=false` are not discharged by merging the document.
No historical training, model trial or transfer is rerun for this prose merge.

## Bound implementation files

- [codex-rs/hepta-intelligence-eval/examples/memory_cell_lab.rs](examples/memory_cell_lab.rs)
- [codex-rs/hepta-intelligence-eval/examples/memory_cell_lab/transfer.rs](examples/memory_cell_lab/transfer.rs)
- [codex-rs/hepta-intelligence-eval/tests/memory_cell_lab.rs](tests/memory_cell_lab.rs)
- [codex-rs/hepta-intelligence-eval/tests/memory_cell_transport.rs](tests/memory_cell_transport.rs)
- [codex-rs/hepta-intelligence-eval/Cargo.toml](Cargo.toml)

## How to read the retained parent documents

The current-interface guide above records the resolved routing and compatibility boundaries. The following Current parent text is retained verbatim, followed by the entire Source16d document in a historical text fence. Original dates, commit identities, migration numbers, test outputs and proposed steps remain attached to their original parent scope. They do not override the guide above or establish a new qualification, activation or execution.

Current parent: `beaa1060ea8ec2b69f2f17cc8b028a7c46c1fcf5`; Source parent: `16d1daa65192b152b232d3536f0a87d1fea7b11f`.

## Retained Current document

<!-- retained-current-bytes sha256:4e2d9dcc27801902b3293ba8ce6c219a2e657c8a641e928d920faf7b7af2192e begin -->

# MemoryCell experimental evidence lab

This executable belongs to `learning.eval` and follows the existing DecisionCell,
HNMF and CNS design. It does not create a Memory OS, production memory writer,
model installer, registered wire format, approval workflow or acceptance issuer.
The default signed production evaluator ingress is unchanged.

Baseline: main commit `78fdb0cf8537e3a84fc6e0a849707559c80881e8`, tree
`2691c833b15a837571c880b822cbcd2bd5aa63d7`. The implementation is split into
reviewable commits: static cells, controls/topology, clean transfer/metrics,
and process-fault mechanics. Each can be reviewed independently in that order.

## Run

From the repository root, with the normal Rust/just/nextest prerequisites:

```sh
just test -p codex-hepta-intelligence-eval --test memory_cell_lab
just test -p codex-hepta-intelligence-eval --test memory_cell_controls
just test -p codex-hepta-intelligence-eval --test memory_cell_transfer
just test -p codex-hepta-intelligence-eval --test memory_cell_faults
cd codex-rs
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- smoke /tmp/mcell-smoke
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- run /path/approved-corpus.tsv /tmp/mcell-run
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- build-smoke "$(git rev-parse HEAD)" /tmp/mcell-builds
```

The process-fault target requires Linux `flock`. Worker tests marked ignored are
explicitly invoked by their parent tests in new processes; they are not missing
coverage. No tests change the current process environment. Output directories
must not already exist. Corpus reads are capped before allocating unbounded input.

The source branch's focused workflow compiled the dependency-free lab/test
sources with `rustc` independently of workspace resolution. That historical
workflow is not activated here and does **not** replace `just test`, required CI
or Architecture qualification.

## What actually runs

The backend is a 32-feature frozen hashed-word encoder and tiny two-readout
nonlinear cells trained with real SGD. It is not Laya, a fine-tuned LLM, a
Transformer LoRA implementation or an installed `neuron.runtime` backend.
Semantic and procedure heads produce separate typed distributions. Inference
accepts a `Query`, which cannot contain target labels. The procedure experiment
composes diagnosis and repair-choice correctness; it does not establish a
learned cross-organ communication protocol.

Shared rank 8, static 2x4 and dynamic models have exactly the same number of
trainable scalars. Shared rank 16 and static 2x8 are a second matched pair, not a
free capacity improvement. Every trained arm uses the same 8,000,000 declared
training-operation-estimate ceiling. Dynamic parent, rejected split candidates,
accepted children and pooled-retraining merge candidates all debit the **same**
meter. Merge retrains permitted source examples; it does not average arbitrary
weights. A valid outcome is no structural change. The present router is a fixed,
observable two-domain partition, not a discovered general topology.

The nonparametric controls combine BM25 and the same frozen feature encoder's
cosine channel using reciprocal rank fusion. Scan ceilings 64 and 256 expose a
retrieval-budget curve. This transparent control is not a claim of state-of-the-art
RAG. Rebuilding its small index on each query is charged in read estimates and
latency, rather than hidden. Production comparisons must include an independently
tuned, cached/indexed strong retrieval system. All arms can use the same training
corpus and observable query; no arm sees future target labels in training or
selection. Retrieval is read-only and returns source references, not authority.

## Input and source cuts

`data::HEADER` is the exact TSV schema. Fields are:

```
episode root split time scope commit environment evidence domain semantic procedure text
```

`time` is an integer UTC Unix second. Splits are `train`, `select`, `future-a`,
`future-b`, `retention`. Training, selection and the two future observation ranges
must be strictly chronological. Correlated source roots cannot cross splits;
repeated IDs and scope mixing reject. Labels and domains are bounded to the
explicit 4-class / 2-domain pilot. All relevant environment/conditional information
must be represented in the query text; metadata fields are evidence bindings,
not hidden privileged model features. The importer validates shape and partition
invariants, **not** authenticity, consent, training authorization or independence
of caller-supplied root names. Real owner admission is still required.

`smoke` is an explicitly synthetic mechanics fixture. `build-smoke` generates
80 controlled Rust programs and invokes the actual compiler 400 times: the
unrepaired program and four repair candidates per case. Exactly one repair must
compile. It retains the source, stderr, exit status, compiler identity and generator
commit. The commit field identifies the generator revision, not a production
project source commit. These are observed compiler outcomes on generated programs,
not production build history or two future calendar windows. `run` accepts an
externally admitted corpus, but cannot independently certify it.

## Reports and interpretation

`protocol.txt` is written before training/selection. `report.json` contains all
seven controls over two held-out windows plus old-task retention: separate head
and joint accuracy, source-root mean accuracy, simultaneous 95% Hoeffding bounds
with 21-way Bonferroni correction, NLL, Brier, ECE, measured query p50/p95/p99,
training/query operation estimates, training time, amortized training cost,
parameter and serialized artifact bytes, scans and evidence-reference counts.
`storage.txt` measures actual retained file bytes, including all model arms,
the original corpus and (when generated) compiler observations. Source data is
not silently erased or omitted to manufacture a compression ratio.

Repeated rows sharing one root count as one cluster. Root independence remains
an assumption requiring independent source admission. Operation estimates are
not FLOPs, wall time, GPU accounting or a proof of equal total lifecycle cost.
The workflow additionally retains observed process CPU/RSS timing when available.

Model artifacts contain tensors and training-root lineage, not replay examples,
raw observations, task labels, KV caches or predecessor working state. Evaluation
reloads them before use, and a separate child process verifies artifact-only
transfer. This is a minimal clean Agent, not an integrated Agentd deployment.

The numeric screen is deliberately conservative and separate from qualification.
It cannot override the HNMF requirements of three independently admitted snapshots,
two real future calendar windows, sufficient independent samples, retained old-task
performance, citation precision, revocation correctness and signed independent
qualification. A reference to a source is not proof of entailment; unmeasured
`citation_entailment_precision` is **null**, never silently 1.0.
`production_qualified` and `superiority_claim` remain false in this unsigned lab.

## Failure exercises and remaining production boundaries

The persistent fault model runs real child processes under an OS lock and injects
exit before or after synced atomic snapshot publication. It exercises duplicate
operations, conflicting payloads, checkpoint CAS, prepare/commit split crashes,
lost acknowledgement, migration fencing, interrupted handoff, update-time
revocation, transitive descendant support and stale backup restore. The current
revocation/fence file is separate from the cell backup and checked before reads
or new publication. Blocking an affected artifact is not proof of selective
weight erasure. These are one-host filesystem protocol tests, not a multi-host
network partition, Byzantine protocol, physical power-loss, production owner
migration or model-unlearning certificate.

Production integration must reuse cognitive.store/read for evidence, existing
inference.control for real serving, learning.operator for training, neuron.runtime
for checkpoints, learning.artifacts for tensor lineage and the existing CNS/Circuit
owners for graph generations. Do not relabel this lab snapshot as an owner store
or its unsigned outputs as signed evaluation records. Do not inflate the existing
4096-scalar ParameterProposalV2 to fit a real adapter. LongMemEval and LoCoMo need
their native task adapters and real model/provider runs; this four-label pilot
must not report fabricated scores for them.

<!-- retained-current-bytes end -->

## Source16d historical document (verbatim)

The full Source text below preserves its original claims and procedures for comparison. Its APIs and commands must be interpreted using the explicit routes in the guide above.

<details>
<summary>Open the complete Source16d parent document</summary>

<!-- retained-source-bytes sha256:d6306f834f55d04611415b99736cc47ad1e280c1604618d9111c0793e12e2260 -->

````text
# MemoryCell experimental evidence lab

This executable belongs to `learning.eval` and follows the existing DecisionCell,
HNMF and CNS design. It does not create a Memory OS, production memory writer,
model installer, registered wire format, approval workflow or acceptance issuer.
The default signed production evaluator ingress is unchanged.

Baseline: main commit `78fdb0cf8537e3a84fc6e0a849707559c80881e8`, tree
`2691c833b15a837571c880b822cbcd2bd5aa63d7`. Reviewable commits separate static
cells, controls/topology, clean transfer/metrics and process-fault mechanics.

## Run

From the repository root, with the normal Rust/just/nextest prerequisites:

```sh
just test -p codex-hepta-intelligence-eval --test memory_cell_lab --test memory_cell_controls --test memory_cell_transfer --test memory_cell_faults --test memory_cell_transport
cd codex-rs
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- smoke /tmp/mcell-smoke
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- run /path/approved-corpus.tsv /tmp/mcell-run
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- build-smoke "$(git rev-parse HEAD)" /tmp/mcell-builds
cargo run -p codex-hepta-intelligence-eval --example memory_cell_lab -- infer-transfer /tmp/mcell-smoke/transfer-input /tmp/predictions.tsv /path/current-revocations.txt
```

The process-fault target requires Linux `flock`. Its ignored worker entry point
and the clean-process worker are explicitly invoked by their parent tests; they
are not untested coverage. No tests mutate process-global environment. Output
directories and prediction files must not already exist. Corpus and transport
reads have explicit byte limits.

The workflow uses repository formatting, strict scoped Clippy and `just test`.
A separate job compiles the exact dependency-free sources with `rustc` and retains
experiment outputs. Neither path replaces the existing required CI/Architecture
gates. The retained workflow has read-only repository permissions, pinned action
commits, and no source-writing or automatic model-selection job. Temporary
source-preparation workflows used during implementation are removed.

## What actually runs

The backend is a frozen 32-feature hashed-word encoder and tiny two-readout
nonlinear cells trained with real SGD. It is not Laya, a fine-tuned language model,
a Transformer LoRA implementation or an installed `neuron.runtime` backend.
Semantic and procedure heads produce separate distributions. Inference accepts
a `Query` without target-label fields. Joint diagnosis/repair scoring does not
establish a learned inter-cell communication or cross-organ execution protocol.

Shared rank 8, static 2x4 and dynamic models have exactly the same number of
trainable scalars. Shared rank 16 and static 2x8 are a second matched pair, not a
free capacity increase. Every trained arm uses the same 8,000,000 declared
training-operation-estimate ceiling and maximum 256 epochs. Actual consumed
budgets can differ and are reported. Rejected dynamic candidates remain charged
to the same meter as their parent and successors. A merge candidate retrains on
permitted examples, never blindly averages weights. No structural change is a
valid outcome. The current router is a fixed observable two-domain partition,
not a discovered general topology or online distributed training algorithm.

The nonparametric controls combine BM25 and cosine similarity from the same
frozen encoder with reciprocal-rank fusion. Scan ceilings 64 and 256 expose a
retrieval-budget curve. This small transparent control is not state-of-the-art
RAG. Its per-query index rebuild is included in observed latency and estimates.
A production comparison must also use an independently tuned cached/indexed
retrieval baseline. All arms have the same eligible corpus and observable query.
Future and retention target labels are absent from training and selection.
Retrieval returns source references, not fact or effect authority.

## Inputs and source cuts

`data::HEADER` defines an exact twelve-column TSV schema:

```
episode root split time scope commit environment evidence domain semantic procedure text
```

`time` is a UTC Unix second. Splits are `train`, `select`, `future-a`, `future-b`,
`retention`. Training, selection and future collection ranges must be strictly
chronological. Source roots cannot cross splits. Duplicate episode IDs, exact
cross-split queries and scope mixing reject. Labels/domains are bounded to this
explicit 4-class/2-domain pilot. Conditional information needed by a model must
be in its query; metadata bindings are not privileged hidden model features.

The importer validates shape, size and partition invariants, not authenticity,
consent, training authorization or independence of caller-supplied source roots.
Near-duplicates and template families require stronger source-group admission in
real experiments; unique IDs or changed literals do not prove independence.

`smoke` is a synthetic mechanics fixture. `build-smoke` generates 80 controlled
Rust programs and invokes the actual compiler 400 times: original plus four
repair candidates per case. Exactly one repair must compile. Source, stderr,
exit status, compiler identity and generator commit are retained. The commit
field identifies the generator source, not a production-project commit. These
are observed results on generated programs, not production build history or two
future calendar windows. `run` accepts an externally admitted corpus but cannot
independently certify its lineage or observation dates.

## Reports and interpretation

`protocol.txt` precedes training. `report.json` contains all seven arms over two
held-out windows and old-task retention: separate head and joint accuracy,
source-root mean accuracy, simultaneous 95% Hoeffding intervals with 21-way
Bonferroni correction, NLL, Brier, ECE, observed query p50/p95/p99, training/query
operation estimates, training time, amortization, parameter/artifact bytes,
scans and evidence-reference counts. Repeated rows with one root count as one
cluster; independence of roots still needs external verification.

`storage.txt` measures all retained regular files, including the original corpus,
all model controls, transport copies and any compiler observations. Original
data is not omitted to manufacture a compression ratio. Operation estimates are
not FLOPs, GPU accounting or proof of equal total lifecycle cost. CI also retains
aggregate process CPU/RSS/wall-time observations and SHA-256 manifests, with
branch head, actual tested merge/tree and integration base recorded separately.

The numeric dynamic-vs-static screen is separate from qualification. HNMF still
requires three independently admitted snapshots, two real future calendar
windows, sufficient independent samples, old-task retention, citation precision,
revocation correctness and independently governed qualification. Source-reference
existence is not proposition entailment: unmeasured citation precision is null,
not 1.0. This unsigned lab keeps `production_qualified` and `superiority_claim`
false even when a numeric screen passes.

The initial corrected-fixture run (Actions run `37785256105`) used PR head
`b1edf291aa2f76d7f3b9252e04c96e5a051a9ecd`. The archived `source-head.txt` records
the tested merge commit `7e5a6764ff87c920eb7a1d264f99bba2f146ab9c`, and
`source-tree.txt` records tree `7fdf70c8104b630e14bce7c5df45ad059c1300cb`.
This run found no dynamic-over-static or cell-over-retrieval advantage: static
cells, dynamic cells and both retrieval arms scored 100% on the
synthetic future/retention windows; shared rank 8 scored 96.875%, 95.3125%, 98.4375%
respectively. All arms scored 100% on the controlled compiler microbenchmark.
This is a ceiling/insufficient-discrimination result, not a superiority finding.
No model or topology was tuned against those final held-out scores in this change.

## Clean transfer and fault exercises

Model artifacts contain tensors and training-root lineage, not replay examples,
task labels, raw observations, KV caches or predecessor working state. Evaluation
reloads artifacts before use. A child-process test verifies artifact-only transfer.
Two additional fresh GitHub runners receive only a model and unlabeled queries;
a separate verifier receives expected outputs afterward and checks parity.
A newer revocation view is then published, and two fresh restore runners must
reject the old model copy without producing a prediction file. This tests real
cross-runner artifact transport and ordered revocation, not an Agentd deployment
or multi-host consensus algorithm. Revocation authority is supplied by the test
harness, not authenticated by an installed production owner.

The filesystem fault model runs real child processes under an OS lock, including
exit before/after synced atomic snapshot publication. It covers duplicate delivery,
payload conflicts, checkpoint CAS, split prepare/commit crashes, lost acknowledgement,
migration fencing, interrupted handoff, update-time revocation, transitive lineage
and stale backup restore. Current fence/revocation state is separate from the cell
backup and rechecked. Blocking a model is not selective erasure of its learned
weights. The writer-fault exercises are one-host filesystem tests, not network
partition, Byzantine, physical power-loss or production-owner migration evidence.

## Remaining production and research work

Reuse cognitive.store/read for evidence, inference.control for serving,
learning.operator for actual model training, neuron.runtime for state,
learning.artifacts for tensor lineage and existing CNS/Circuit owners for graph
lifecycle. This change does not connect those production paths or provide a real
Laya/LoRA artifact adapter. Do not inflate the existing 4096-scalar proposal format
or reclassify these lab snapshots as authoritative owner state.

LongMemEval and LoCoMo still need native task adapters and real model runs; this
four-label pilot reports no scores for them. Stronger retrieval baselines,
predeclared non-saturated tasks, learned composition and lesion tests, source-family
holdouts, true longitudinal collection, distributed owner fault tests and independent
acceptance remain necessary before claiming a general adaptive memory system.

````

</details>
