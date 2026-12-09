# Single priced observations on unseen county groups

This study exercises the existing Python Cell owner and the typed numeric producer in draft #8269. It changes no runtime source. The 0.20 utility price, four ordinary policies, local-head fit and state-held-out evaluation were set before the county table was downloaded. The source was then frozen before any fit. Read RESULTS.zh-CN.md and EXECUTION.json for scientific and operational outcomes.

Run as-run-source.py under Python 3.12 with NumPy 2.3.5 in a clean private directory. It recreates the original fit, ordinary controls, both planned owners, cold process replay and state-cluster analysis. It writes report.json and originals.tar.gz. To execute constituent files directly, use an isolated results directory and the exact script inputs listed in FROZEN.json. The price, measurement domain, software source and public input bytes are pinned. The archived reports and receipts contain machine-specific process IDs and timing; a new run must not be assumed to emit the same raw archive digest.

For the separate sensitivity and margin analyses, pass the existing original archive as the first argument to sensitivity.py or explain_routes.py, followed by the desired JSON destination. These analyses rely exclusively on recorded training parameters, public rows and frozen choices.

The full original archive is available through the link in RESULTS.zh-CN.md and its host coordinates in EXECUTION.json. Git retains the source, train-only router, case-level ordinary choices and scored results. Package size limits remain unchanged.
