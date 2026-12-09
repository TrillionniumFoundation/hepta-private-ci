# Real table evidence value in a frozen language model

This qualification asks whether one more read of an actual public table is worth its cost for a fixed Qwen model. The answer action is one of four catalogue rows. The optional tool reads the unranked target column for those rows. Initial evidence, answer options, latency counters and SQL results are available per case.

The 80 questions use 320 distinct rows from the CC0 Palmer Penguins table. Training uses 32 questions, validation uses 16 and testing uses 32. The supplied Qwen3-0.6B checkpoint and tokenizer match the original Hepta asset revision. This package adds no default runtime, cloud deployment or production model promotion.

## Read the results

- [Held-out decisions and costs](RESULTS.zh-CN.md)
- [Frozen protocol](PLAN.md)
- [Decision rule and observable gains](DECISION_THEORY.zh-CN.md)
- [Interpretation of evidence, second answers and costs](INTERPRETATION.zh-CN.md)
- [Per-policy and per-query records](scored/summary.json)
- [Source and backend identities](PROVENANCE.json)

The Kaggle submission attached the declared public model variant. Its tokenizer configuration did not match the pinned project input and its journal had zero language-model forwards. The successful CPU run used the project’s read-only local checkpoint. Original records preserve both scopes and the same-request cloud transport reconciliation.

## Recompute the offline score

Use Python 3.11 or later with NumPy. Work in this directory. The original archive includes the full observations, all next-token logits for allowed choices, prompt strings, complete SQL views, timing records and original model and LM-head hook counters. The per-stage output stores restricted logits and the unrestricted top token and its identity. It omits the rest of the vocabulary logits.

```sh
python unpack_verified.py NATIVE_AND_BACKEND_ORIGINALS.tar.gz NATIVE_AND_BACKEND_ORIGINALS.tar.manifest.json unpacked
python score.py unpacked/results reproduced
python check_observed.py unpacked/results reproduced
python observed_costs.py unpacked/results reproduced
python budget_reference.py reproduced
python coverage_uncertainty.py reproduced
python report.py unpacked/results reproduced REPRODUCED.zh-CN.md
python append_results.py reproduced REPRODUCED.zh-CN.md
python answer_diagnostics.py unpacked/results reproduced REPRODUCED.zh-CN.md
```

The first study commit carries the complete original frozen source, fixed queries and withheld score-only labels. The model runner consumes the public CSV and the fixed unlabeled queries. The scorer reads the separate labels after the run. To reproduce model emissions with the original CPU software in an empty output directory, run `python run_model.py /absolute/path/to/exact/qwen/checkpoint fresh-results cpu`. File validation occurs before inference. The original process used offline mode, two compute threads, one interop thread, eager attention, CPU float32, disabled thinking and deterministic constrained next-token choices. Other software or hardware can change inference and timing. The actual observations remain available without downloading the model.

The teacher uses offline executable truth. The ranker makes a batch allocation among known queries. The natural stop/look, missing-row and direct-answer policies can also act per arrival. The same frozen language model supplies the ordinary comparison. The measured full-coverage stratum repeats existing numeric evidence; the partial-coverage strata receive new numbers as well as another answer opportunity. A pure-information contrast on each question would require another preregistered intervention.
