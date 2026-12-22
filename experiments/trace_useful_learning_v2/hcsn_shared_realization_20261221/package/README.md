# HCSN shared realization: proof and saved diagnosis

[Full Chinese proof, results and cost](METHOD_AND_RESULTS_ZH.md); [independent mathematical/code review](INDEPENDENT_REVIEW.md).

[Summary](analysis/SUMMARY.json), [all 1024 candidate/sample pairs](analysis/PER_SAMPLE.csv), [source member identities](analysis/USED_INPUTS.json), [protocol](ANALYSIS_PROTOCOL.json), [execution](EXECUTION_RECORDS.json).

The 1024 pairs reuse the same 256 samples across four fixed candidates. This is post-outcome F64 saved-arithmetic diagnosis, not new training or independent confirmation. A failed sufficient condition is not a proof of actual loss increase.

Python 3.10+ standard library only. From this complete directory, choose a new output path:

    python3 analyze_saved_realization.py --archive original/RAW_RESULTS.zip --protocol ANALYSIS_PROTOCOL.json --output /absolute/new/output

Zero new full HCSN/dynamics forwards, training steps or regression solves. Actual new arithmetic: 1280 affine-head reconstructions, 1024 target-logit calculations, 2304 softmax/CE calculations. See [manifest](MANIFEST.json), [checksums](CHECKSUMS.sha256), [original archive](original/RAW_RESULTS.zip) and [retrieval](RETRIEVAL.json).
