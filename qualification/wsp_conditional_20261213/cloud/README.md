# Reproducing the public-model experiments

Use a fresh working directory per job. Only public weights and public data are downloaded. Both completed tasks ran via HeptaRuntime on Colab. The MATH-500 run used a Tesla T4, PyTorch 2.14.1+cu130 and Transformers 5.24.1. The Fashion task uses PyTorch on CPU. Source and returned artifact SHA-256 values are in the corresponding receipt files under results. These are compute provenance summaries, independent of model quality.

Run multi_repair.py or final_tokens.py directly. Both save intermediate state, including any exception, to result.json.gz. A file by itself is insufficient evidence of completion. The score scripts require a complete record. Each command below is run in the relevant job directory, with SRC set to this source directory.

```bash
python3 -B "$SRC/multi_repair.py"
gzip -dc result.json.gz > fashion.json
python3 -B "$SRC/score_fashion.py" fashion.json fashion_summary.json
```

```bash
python3 -B "$SRC/final_tokens.py"
gzip -dc result.json.gz > qwen.json
python3 -B "$SRC/score_qwen.py" qwen.json qwen_summary.json
```

When using a captured job log, read_result.py takes the log, the original submitted Python source, and a new JSON output path. It checks the intent, source and compressed artifact digests before unpacking. To reproduce sensitivity calculations from the two completed records, see [diagnostics](diagnostics/README.md). The diagnostic input hashes refer to the uncompressed JSON files as extracted by read_result.py. Re-serialized JSON can have different file hashes.

The Qwen evaluation uses canonical teacher-forced suffixes after a fixed beginning of an answer box. The separate generate.py driver is a short, greedy continuation experiment without a supplied beginning of the answer. It has a 40-token cap and a literal box-content criterion with whitespace removed. It does not implement the long reasoning protocol used for the published p50c numbers.
