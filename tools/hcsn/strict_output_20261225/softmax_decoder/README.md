# Fixed probability decoder: all 648 registered SHD heads

This stage adds a fixed `T=1` softmax after the existing linear classifier. It completes the probability-validity check for every reconstructed head, preserves the original logit-based classifier, and records probability quality separately from the earlier physical target geometry.

## Result

All **324 head pairs / 648 heads** were reconstructed. Every query and retention hit count agrees with the frozen phase-1 record. There were no reconstruction failures. Every evaluated probability row passed the FP64 simplex check; the largest row-sum error was **6.67e-16**. No probability-argmax rounding mismatch occurred in these SHD batches. The independent arithmetic check deliberately includes a rounding counterexample, so this observation is not a universal machine-arithmetic claim.

Protected anchors had maximum logit drift **9.49e-15** and probability drift **5.83e-16**, within the measured half-logit perturbation bound. All **648** decoded support batches violated at least one original paired target interval; the largest violation was **0.69734**. The decoder changes the output interpretation and does not transfer the linear minimax or physical interval guarantees.

The following aggregate counts are **repeated exposures** across the registered heads, not independent new examples. Query has 287,064 exposures per method; retention has 414,288. All methods use the same fixed decoder and no query calibration.

| Head | Query correct | Query NLL | Query Brier | Retention correct | Retention NLL | Retention Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Before edit | 181,500 | 2.638533 | 0.905554 | 236,628 | 2.664124 | 0.909176 |
| Target-only edit | 245,049 | 2.525565 | 0.888796 | 240,745 | 2.661614 | 0.908827 |
| Strict-output edit | 241,546 | 2.573191 | 0.896302 | 236,805 | 2.686806 | 0.912415 |

Strict-output NLL and Brier were worse than target-only in **all 324 pairs**, for both query and retention. Query hit counts improved in 25 pairs, tied in 7, and decreased in 292. All twelve fixed protection/interval conditions are retained in `SUMMARY.json`; no favorable subset was selected.

`THEOREM_ZH.md` proves global real-valued simplex validity, smoothness, argmax-set preservation and the half-logit perturbation bound. `QUALITY_ZH.md` explains the representation issue: applying `T=1` softmax to an already valid 20-class simplex vector caps the largest probability at **0.125161**, with NLL floor **2.078154** on that exact domain. The empirical query comparison is reported independently because its raw linear scores are not constrained to that domain.

## Interrupted run and timing coverage

The original process ended after **313 complete pairs**. Its saved weight bytes were verified against all 626 recorded head hashes before continuation. The remaining **11 pairs / 22 heads** then completed; no completed head was refitted. Original source, partial records and stdout are preserved in `evidence/`.

The known reconstruction time summed over all completed heads is **142.554888 s**. This is a lower bound on the full lifetime cost: the original runner saved aggregate factor, decoder, forward, evaluation and wall clocks only at final completion, and work in the interrupted next pair was not recorded. These fields remain unknown rather than being reconstructed from file timestamps.

The continuation took **9.638218 s** in full, including **8.326914 s** of reconstruction, **0.106678 s** of factor construction, **0.233788 s** of timed query/retention forwards, **0.023288 s** of timed query/retention decoding, and **0.007937 s** of timed label evaluation. Anchor and support diagnostics and file work remain included in full wall time. These continuation timings are not a full-panel decoder benchmark or a training-speed claim.

All 648 head arrays remain in the private cache described by `evidence/head_cache_receipt.json` (99,532,928 bytes); the full result contains their individual SHA256 values. The source/inputs regenerate them. Large redundant weight arrays are not committed to Git.

## Reproduce

Dependencies: Python 3, NumPy, SciPy, PyTorch and threadpoolctl. Recorded execution used Python 3.12.16, Torch 2.10.0+cpu, CPU 4 and one thread per numerical backend. The exact cache SHA256 is `11d2881fcade00b5e11876a920f1fb42d50bcf9d67d733d549ee20dc8a06f052`.

The parent directory's `prepare_dependencies.py` restores the immutable 59031e4 preprocessing and 829c8f4 editor dependencies. Current `main` must not be assumed to contain the deleted paired-renewal files. Keep the current decoder source in its repository location and pass the returned isolated `baseline_root`:

```bash
python3 tools/hcsn/strict_output_20261225/prepare_dependencies.py \
  --git-repository . --out /tmp/hcsn-fixed-replay
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 tools/hcsn/strict_output_20261225/softmax_decoder/check.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 taskset -c 4 \
  python3 tools/hcsn/strict_output_20261225/softmax_decoder/replay.py \
  --cache /path/to/price-targets.pt \
  --baseline-root /tmp/hcsn-fixed-replay/baseline/tools/hcsn \
  --out /tmp/hcsn-new-decoder-replay
python3 tools/hcsn/strict_output_20261225/softmax_decoder/summarize.py \
  --result /tmp/hcsn-new-decoder-replay/result.json --output /tmp/hcsn-summary.json
```

`taskset` describes the Linux measurement profile, not a requirement of the mathematical decoder. `--resume` is reserved for an unfinished directory with a complete record prefix and matching cached head hashes; a completed result is never overwritten. A fresh replay records complete clocks. The published resumed result explicitly retains incomplete historical timing coverage.

## Files and scope

- `decoder.py`, `check.py`, `CHECKS.json`: numerical API and independent log-softmax/arithmetic checks.
- `replay.py`, `PROTOCOL_ZH.md`: frozen design and continuation-aware reconstruction.
- `SUMMARY.json`, `evidence/replay_result.json.gz`: aggregate and full head-level results.
- `evidence/interruption.json`, original source archive and partial records: interrupted-run provenance.
- `THEOREM_ZH.md`, `QUALITY_ZH.md`: proofs and remaining representation/encoder questions.

There was no new feature learning, query-temperature fitting, head selection, HIA activation or production adoption. This stage establishes a valid classification decoder and measures its consequences. End-to-end encoder quality and training-time superiority need their own matched experiments.
