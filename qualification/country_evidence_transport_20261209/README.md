# Does sufficient numerical evidence change the chosen country?

The public Gapminder table supplies two historical numerical measurements for each case. The ordinary deterministic controller resolves the initial interval whenever possible and buys at most one numerical observation otherwise. Qwen3-0.6B scores full country names through the original causal language-model head. All methods see the same initial view and the same chosen tool output. The original country names replace the constant letter choices observed in the earlier Palmer Penguins study. No protected labels fit any model parameter.

The 36 disjoint country pairs contain 12 development cases and 24 held-out cases. Ambiguity is deliberately structured so the full arbitrary-precision arithmetic check can recover exactly six incorrect midpoint answers on the held-out panel. The reversal and matched null contexts measure dependence on textual presentation and candidate-name priors. The covered interval operation, model, split, source hashes and cost cap are frozen in this directory. The earlier post-hoc letter diagnostic is distinct from the new country experiment.

- [Held-out decisions, order reversal and actual costs](RESULTS.zh-CN.md)
- [Frozen protocol](PLAN.md)
- [Score and tool estimands](ESTIMANDS.zh-CN.md)
- [Original public data and license](ATTRIBUTION.md)
- [Compute provenance](PROVENANCE.json)
- [Per-policy results](scored/summary.json)
- [Prior study, train-only label-free centering](previous/mechanism_results.json)

## Replay the reduction without a model

Read the original case records from the sealed artifact path named in PROVENANCE.json. In a clean directory containing the original `results` subdirectory, use Python and NumPy:

```sh
python score_country.py unpacked/results rescored
python audit_observations.py unpacked/results rescored
python position_diagnostics.py rescored
python redetect_budget.py rescored
python null_report.py unpacked/results rescored
python causal_pair_check.py unpacked/results rescored
python report_country.py unpacked/results rescored REPRODUCED.zh-CN.md
python annotate_panel.py rescored REPRODUCED.zh-CN.md
```

Running the actual model separately requires the full pinned external Qwen checkpoint and its seven exact functional files. The project includes only the small original tokenizer configuration, source data, experiment and measured evidence. With the compatible Torch/Transformers software in the provenance file, run `python model_study.py /absolute/path/to/verified/model fresh-results`. The output directory must be new. Each of 288 forwards evaluates a batch of two real country-name continuations. No sampling or model updates occur. Teacher forcing means that the 576 candidates are scored sequences, not 576 free-form generations.

The ordinary arithmetic baseline uses the same original source. The numerical difference tool does the subtraction before emitting evidence; success using that output should be attributed to the tool plus solver. A matched null response can remove some country-name prior but consumes another real model call. Averages over both display orders require both contexts. Costs presented for an individual policy are reconstructions from the actual shared potential outcomes.

The zero-model source-only sentinel was executed before the cloud campaign, with 108 actual read-only SQL statements of its own. It is recorded separately from the 108 evidence reads in the formal model experiment. Run `python check_source_only.py` to repeat it independently.

The earlier original evidence used by `previous/diagnose.py` is already retained in the parent qualification/real_table_evidence_value_20261209 directory. To reproduce its label-free train-offset fit, copy or link its NATIVE_AND_BACKEND_ORIGINALS.tar.gz, tasks.json and score_only.json into `previous/` in a disposable checkout, then run that script. These files are intentionally not duplicated.
