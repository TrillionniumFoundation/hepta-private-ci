# Frozen online comparison scoring

`online_admission.py` admits the complete original online run without a target-file argument.
`score_online.py` reads the sealed scoring file only after that admission succeeds.
The controller remains the predeclared fixed-preference conditional-moment controller:
this experiment does not train the decoder or establish the full endogenous-preference NDU model.

## Command and ordering

Run this command only after the online source, critic weights, all offline decisions, and all
online outputs have been retained and frozen, and after the scoring source has been frozen:

```sh
python score_online.py \
  --artifacts /absolute/path/to/online/originals \
  --bundle /absolute/path/to/online/frozen_bundle \
  --selection-manifest /absolute/path/to/SELECTION_MANIFEST.json \
  --targets /absolute/path/to/scoring_only/TARGETS_sealed_test.json \
  --out /absolute/path/to/a/new/score_directory
```

The output directory must not exist. Admission writes `ADMISSION_PASSED.json` before the first
target read. A successful score writes `ONLINE_SCORES.json`; a failure writes
`SCORING_FAILURE.json` and records whether target reading had been attempted. Failures never
become zero-cost observations or a scientific policy score.

The artifacts directory contains the eleven original files listed by the actor's
`ORIGINAL_ARTIFACT_MANIFEST.json`. The bundle contains the five files listed by
`SOURCE_MANIFEST.json`, including the exact compiled cloud source. The scorer checks every
original and bundle byte identity, the currently imported actor/contract/inference source
identities, the gate and weight freeze marker, and the fixed cohort selection identity.
The source selector stored split metadata at the file level; the actor puts that same frozen
`sealed_test` value on each packet. All other packet fields must agree exactly.

## Admission and costs

Admission checks all 96 policy slots in their declared rotation, then reconstructs each
decision with the same `choose`, seven features, binary64 products, `math.fsum`, clipping,
and strict comparison used online. It binds each decision to that policy's fresh initial
response and permits a refinement record only when that decision selected refinement.
The refinement prompt must contain that same policy's cleaned raw initial response.

The physical record sequence must match the durable attempt sequence exactly. Every call
must be dispatched, synchronously completed, and retained, with no unknown physical effect.
Per-policy counts, input/output tokens, generation wall spans and CUDA event spans are
recomputed from the actual records. The policy and control wall measurements are checked
against their enclosing spans. No unexecuted branch is supplied or scored.

Each policy's real call cost and real policy wall time are reported. Control wall time is
inside policy wall time and is also shown as a diagnostic; it must not be added a second
time. Policy wall time includes evidence writes. Model download/load and the remaining
actor overhead stay in the shared batch record, without an invented per-policy allocation.
The actor wall record ends before final archive creation and external collection/release;
it is not a complete provider billing or allocation-duration measurement.

## Scores and evidence boundary

All three fixed policies and token rates `0`, `1/256`, `1/64` are retained. Each has the full
32-packet summary, all four eight-packet participant summaries, and per-packet text metrics.
Utility uses output-token cost and the frozen UTF-8 byte edit quality. Unicode edit quality,
missing-character accuracy and known-character accuracy remain separate diagnostics.
The global empirical CE uses 80-digit arithmetic and displays 18 significant digits;
no outward-rounded interval or population guarantee is claimed.

Same-seed policy comparisons report actual initial text/token equality and selected-text
equality. They do not assume GPU generation is identical across separate calls. A single
rotated run does not establish statistical significance of timing differences. These are
actual online executions; the earlier 23-policy prefix replay remains a separate result.

## Verification history

`verify_online_scoring.py` executes the actual actor scheduling AST with synthetic calls,
admitting a mixed 148-call schedule and an exact-tie 128-call schedule. It independently
checks the known synthetic scoring outcomes and all three CE rates. Thirteen semantic
mutations are rejected even after refreshing output hashes. A serialized full receipt set
is admitted; a changed original is rejected by the CLI before it can read an unmounted
target file. The final report has 17 checks, zero model calls and zero real target reads.

The first validation failed because it compared file-level split metadata with per-packet
split metadata directly. That failed command and traceback remain in
`online_scoring_validation_v1`. The production check was corrected to attach the already
frozen split to the reference packets; no cohort, prompt, model, policy or score rule changed.
The successful command and logs remain in `online_scoring_validation_v2`.
