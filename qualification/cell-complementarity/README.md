# MEM/PRED complementarity qualification

This study extends the redundant six-cue fixture with an initial goal cue, delayed
factual calibration, varying actions and a switching challenge. It directly imports
unchanged `hepta_cells`/`hepta_pred1` at
`b98332e42a15986c576b7adbdaf6bd53a10c4d65`.

Read [PROTOCOL.md](PROTOCOL.md) for hypotheses, negative controls, the informed
filter's extra prior, matched functional baseline and limits. Models export original
compatibility bundles/checkpoints for joint-adoption integration, not a new owner.

## Reproduction

Extract `scripts/hepta_cells` and `scripts/hepta_pred1` from the fixed commit to
a directory containing those packages. UPSTREAM.json checks all 51 Python files
before import. NumPy is the only non-stdlib dependency. One BLAS thread was used.

```sh
HEPTA_CELL_SOURCE_ROOT=/absolute/path/to/scripts python -B -m unittest discover \
  -s qualification/cell-complementarity -p 'test_*.py' -v
python -B qualification/cell-complementarity/run.py prepare \
  --source-root /absolute/path/to/scripts --output /absolute/new/run-directory \
  --protocol-commit EXACT_PUBLISHED_PROTOCOL_COMMIT
python -B qualification/cell-complementarity/run.py confirm \
  --source-root /absolute/path/to/scripts --output /absolute/new/run-directory
```

Prepare finishes all models and writes MODELS_FROZEN.json before confirm. Both
validate frozen source hashes. Artifacts are create-only; confirmation can resume
fully written/hash-checked reports. A partial NPZ without a report requires explicit
reconciliation, not overwriting or re-selection.

## Integration API

After verifying upstream source and importing this directory, call
`models.load_models(condition_directory, episode_id="serve:0")`.
Keys mem_parent/mem_candidate are original SemanticComponent objects;
pred_parent/pred_candidate are original TemporalComponent objects. MODELS.json
binds real parameter/configuration, lineage and file digests.

Initial goal logits belong in bounded circuit state or exact owner receipts;
original semantic state contains counters only. PRED consumes one cursor per
observation and predicts without advancing state. The runner checks a fixed
streaming/JSON prefix against batch equations. Durable recovery belongs to separate
owner integration. Evaluator truth is in named fields of one trusted-runner record,
not independently secured storage; focused tests verify it does not enter serving.
