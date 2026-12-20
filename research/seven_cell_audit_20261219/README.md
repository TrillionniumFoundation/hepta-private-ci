# Seven-cell audit and frozen CPU studies — 2026-12-19

This directory records an audit of the seven-lineage Python research path, two
completed Colab CPU runs, and a concrete HIA integration plan. The seven lineages
are PERC, MEM, PRED, CTRL, VERIFY, ACT, and LEARN. They are functional roles rather
than seven independently trained foundation models.

## Findings

The current implementation supports a common lifecycle with two trainable
templates (`shared_semantic` and `stateful_temporal`) and deterministic services.
It contains executable training, model adoption, persistence, and replay paths.
The fixtures remain small synthetic tasks. The work does not establish general
recursive self-improvement, an advantage over existing agents, or native HIA
adoption by the seven-cell owner.

The completed repairs are:

1. Reject non-finite semantic objectives and updates before reporting a completed
   training receipt; preserve representable finite means and small CE tails.
2. Freeze the primary comparison before confirmation data are generated; validate
   all arm/case records and aggregate families within each independent seed.
   Raw unbounded MSE remains descriptive, with no new significance claim.
3. Qualify MEM/PRED jointly against the complete population version/epoch
   snapshot, then adopt both in one SQLite transaction. Group replay and failure
   rollback use the original result and observation accounting.
4. Evaluate the actual parent and candidate PERC/MEM/PRED/CTRL/VERIFY circuits;
   preserve the inherited dependency directory in child processes and check
   reported NumPy versions before adoption and after recovery.

The source changes were published on the existing research branch:

| Commit | Change |
| --- | --- |
| [69201f6c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/69201f6c53a6d7dd4940a613779fee4079c590a1) | Semantic numerical correction and frozen confirmation accounting |
| [757cbfe6](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/757cbfe63cf0c8495e19a5162031fe453bef8df7) | Atomic adoption of jointly qualified groups |
| [54c089bd](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/54c089bdb1d7e2bc3307b1321e80c587386e6584) | Actual joint circuit evaluation and child dependency binding |

These commits have not been merged into `main`. The old research branch has
substantial divergent history; integration should carry the reviewed changes
into the current owner line rather than merge all historical branch contents.

## Actual run results

Both executions completed on Colab CPU, returned their evidence archives, and
released the allocated runtime. The times below measure the generated Python
program, not provider acquisition, collection, or the overall audit session.

| Run | Scientific source | Profile | Unit tests | Program wall time |
| --- | --- | --- | --- | --- |
| v1 | `69201f6c53a6d7dd4940a613779fee4079c590a1` | Full study | 36 passed in 7.664 s | 74.469438940 s |
| v2 | `54c089bdb1d7e2bc3307b1321e80c587386e6584` | Owner integration | 42 passed in 10.529 s | 20.873925593 s |

The latest 42 tests include the earlier 36; these are not 78 independent tests.
The v2 profile reruns all unit tests, population integration, and differentiation.
It does not rerun the unchanged finite improvement study.

### Finite improvement study (v1)

The confirmation set has 8 seed groups, 3 families per seed, and 4 arms: 24 paired
cases and 96 model results. The three families within a seed share the task law
and are not treated as 24 independent seeds. Generation 2 was selected on
meta-validation before the confirmation set was generated.

| Arm | Mean observed MSE | Mean adaptation dense MAC |
| --- | ---: | ---: |
| Parent | 0.17576123766188786 | 17,915 |
| Generation 1 | 0.17576123766188786 | 10,191 |
| Generation 2 | 0.17576123766188786 | 5,991 |
| Ordinary search | 0.17576123766188786 | 5,991 |

Every parent/generation-2 paired MSE difference is exactly zero, and the selected
model digest is identical in all 24 cases. Ordinary search selects the same
program, models, losses, and costs. The observed change is reduced adaptation
search work while reaching the same final models. It is not a predictive-quality
gain or evidence of an advantage beyond the ordinary search control.

Mean adaptation savings are 11,924 dense MAC, or 66.5587% of that measured
component. The search itself costs 6,223,436 dense MAC. Dividing by the observed
mean savings gives an illustrative amortization point of 522 similar future
tasks; those 522 tasks were not run. Dense MAC excludes scalar arithmetic, I/O,
and other system work. Energy was not measured, and parent process CPU excludes
cold child process CPU. These figures are not total system speedups.

The confirmation result is `DESCRIPTIVE_ONLY`, with `inferential_claims=false`.
All negative results, ordinary-search equality, and HOLD outcomes are retained.

### Joint circuit and owner (v2)

On the fixed six numerical cues, joint CTRL mean NLL decreases from
0.763306085722319 to 0.00007566185991748826 and action errors decrease from 5/6 to
0/6. Both circuits account for 2,454 logical inference work units. The parent,
evaluation, and recovery processes have distinct recorded PIDs. Both children
report Python 3.13.18 and NumPy 2.3.5, matching the parent NumPy version.

This exercises jointly qualified MEM/PRED adoption and subsequent owner use.
It does not measure real software-agent task performance, global NDU, or
long-horizon self-improvement. ACT and LEARN are bound in the complete source
version vector but are not invoked by the joint numerical evaluator.

The group tests also exercise failure before the second member is persisted and
a real process exit before transaction commit. They do not cover every possible
power-loss point, cross-process serving-session pinning, atomic group rollback,
or transactions spanning external effects.

## Reproduce the frozen inputs from a clean checkout

`build_cloud_job.py` embeds the checked-out Python packages and the exact plan in
one inspectable Python file. It writes with exclusive creation, checks the
262,144-byte input limit, and never submits a cloud job. Run the generated file in
a new empty directory. The runner sets one BLAS thread and installs NumPy 2.3.5
into an isolated target directory if necessary; it does not change the global
environment.

The manifest's `base_commit` records the pre-publication checkout provenance.
It is not the identity of the patched scientific source. Preserve the historical
values below to rebuild the original embedded payload bytes. The package files
come from each scientific source commit; the exact plan is supplied by the audit
tooling revision. The per-file SHA-256 manifest binds both parts. The commands
below copy that plan and the runner templates into each detached source checkout.

```bash
git clone --branch research/seven-cell-numerics-20261213-3f9c \
  https://github.com/TrillionniumFoundation/hepta-private-ci.git hepta-cell-audit
cd hepta-cell-audit
AUDIT_REV=$(git rev-parse HEAD)

git worktree add --detach ../hepta-cell-v1 69201f6c53a6d7dd4940a613779fee4079c590a1
git -C ../hepta-cell-v1 checkout "$AUDIT_REV" -- research/seven_cell_audit_20261219
python3 ../hepta-cell-v1/research/seven_cell_audit_20261219/build_cloud_job.py \
  --runner-version v1 --suite full \
  --base-commit b98332e42a15986c576b7adbdaf6bd53a10c4d65 \
  --output ../hepta-cells-v1.py

git worktree add --detach ../hepta-cell-v2 54c089bdb1d7e2bc3307b1321e80c587386e6584
git -C ../hepta-cell-v2 checkout "$AUDIT_REV" -- research/seven_cell_audit_20261219
python3 ../hepta-cell-v2/research/seven_cell_audit_20261219/build_cloud_job.py \
  --runner-version v2 --suite owner \
  --base-commit 69201f6c53a6d7dd4940a613779fee4079c590a1 \
  --output ../hepta-cells-v2.py
```

| Frozen input | Bytes | SHA-256 |
| --- | ---: | --- |
| v1 job | 179,875 | `04e5b8cec11f358f01817e9e1ae01d67d9d4ea4c0f1a3510996d76137078ec1c` |
| v2 job | 187,266 | `d87cbbae64b32f97b3b7f1b2940caf175291b8022db6050f8ce76d275214d160` |

Run either generated input with Python 3.13.18 for the closest recorded
environment. For example, from the clone directory:

```bash
mkdir ../hepta-cell-run-v2
cd ../hepta-cell-run-v2
python3 ../hepta-cells-v2.py
```

The result directory contains `result.json`, logs, source and evidence manifests,
checkpoints and raw observations, and `evidence.tar.gz`. Observed source identity
does not guarantee bit-identical outputs across Python, BLAS, architecture, or
hardware changes; compare the recorded environment as well as numerical results.

`cloud_runner_v1.py` preserves the actual historical runner. In v1, nested
population processes replaced `PYTHONPATH` and did not record their NumPy
versions. The top-level v1 NumPy record cannot establish those child versions.
The v2 source fixes this gap and records/checks both children. Reproducing a v1
input does not retroactively fill that missing observation.

The current v2 full profile allows up to 660 seconds in its stage limits before
the initial dependency probe and packaging. A provider's outer deadline must
allow cleanup and packaging as well; do not place that profile inside a shorter
deadline without harmonizing its limits. The actual v2 owner profile omits the
270-second improvement allowance and completed within its 600-second reservation.
The historical v1 limits are retained for input reproducibility. On external
termination no runner can promise a final archive; ordinary caught stage failures
retain logs and a failed report.

## Files and evidence

- [THEORY.md](THEORY.md): conditional layout equivalence, a joint-utility
  counterexample, standard smoothness and bounded-score bounds, and conditions
  distinguishing finite search from a recursive-improvement claim.
- [HIA_INTEGRATION_PLAN.md](HIA_INTEGRATION_PLAN.md): fixed native source,
  numerical/ABI contracts, owner responsibilities, and a minimal MEM Q12 route.
- [results/RESULTS.json](results/RESULTS.json): public run summary and scope.
- [results/CONFIRMATION_ROWS.csv](results/CONFIRMATION_ROWS.csv): all 96 arm/case
  observations with original model identities and costs.
- [results/PROVENANCE.md](results/PROVENANCE.md): frozen input, published source,
  and archive relationships; per-file source manifests are preserved alongside it.
- [improvement_plan.json](improvement_plan.json): the preselected study plan.

The complete collected archives are preserved separately, including source,
datasets, checkpoints, logs, negative controls, and original reports. Their
identities are recorded in the public provenance. Private cloud routing receipts
are kept in the private evidence bundle and are not committed here.

## Audit coverage and remaining work

The fixed main inventory contains 12,595 tracked files at
`45f4d808197b04a6a68ba4b2ac3d6f0c80944573`. Inventory enumeration is not a claim of
line-by-line review of all those files. The deep review covers the seven-cell
packages, corresponding integration paths, and selected main/HIA owner contracts.

The seven-cell package is on a divergent research branch. Current main also has
CellRole contracts, shared feature storage, a Q24 multimodal affine stem, and
conditional Agentd owner spawning. Those are useful integration foundations, but
they are not proof that the whole train–evaluate–adopt–serve loop is connected.

The next work requires measured gates: real held-out agent tasks; current-product
owner and serving-session version binding; independent evaluation and full cost
accounting; long-horizon continual learning; matched-budget ordinary search and
fixed-improver baselines; and a native MEM build followed by real owner next-use.
The HIA plan separates product-source builds from the unavailable hosted worker,
so service availability need not block an independent native build.

No Rust source was changed in this audit. The local source snapshot did not
contain `codex-rs` or `just`, so `just fmt` was not run. Colab tests are actual
validation, not a substitute claim that the protected main CI has passed. The
first code commit had no observed GitHub Actions run at the time it was queried.
