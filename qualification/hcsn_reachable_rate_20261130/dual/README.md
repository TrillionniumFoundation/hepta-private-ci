# Dual-modality category retrieval

This study evaluates two physically separate digit encoders on all 2,200 held UCI Spoken Arabic Digit utterances and all 1,797 held UCI Optical Recognition of Handwritten Digits images. Relevance is shared digit identity. The empirical findings and the limitations of this common-label task are in REPORT.zh.md.

Run from a Python 3.12 environment containing NumPy 2.3.5, SciPy 1.17.0 and PyTorch 2.6.0 CPU. The first invocation uses authenticated GitHub CLI read access to this repository to fetch the eight exact source blobs named in vendor_sources.json. It also downloads two public UCI archives and checks their SHA-256. An existing byte-identical source tree can be passed to `python prepare.py --source-cache PATH`.

```bash
bash reproduce.sh
```

The script trains every deterministic learner once and all stochastic arms at three fixed seeds, for both modalities. It runs both directions of retrieval over all 3,953,400 held pairs, validates saved row scores using an independently implemented AP, and emits individual-run timings. The root outputs and run/ belong to the new execution. The reference/ directory contains the original aggregate scores and independent numerical checks; hardware and numerical library builds may change exact floating-point predictions. The study checks consistency between predictions and metrics for each new run. Github Actions uploads all predictions with a distinct commit, run and attempt identifier. Artifacts are retained for 30 days under the configured retention policy. The repository keeps a compact original aggregate and hash manifest independently.

## Data

E. Alpaydin and C. Kaynak, Optical Recognition of Handwritten Digits. [UCI data and licensing](https://doi.org/10.24432/C50P49).

M. Bedda and N. Hammami, Spoken Arabic Digit. [UCI data and licensing](https://doi.org/10.24432/C52C9Q).
