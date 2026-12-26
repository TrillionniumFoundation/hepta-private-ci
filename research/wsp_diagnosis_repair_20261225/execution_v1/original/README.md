# From Diagnosis to Repair: An Empirical Study of Weight-Space Programming

Can an editor diagnose a faulty image classifier from the evidence it receives, choose which parameters to change, and repair the classifier while preserving recall on other classes? This repository contains the MNIST and Fashion-MNIST study, its editor protocols, and conventional numerical comparators. It covers two MLPs and a small CNN. The public records include failed submissions, abstentions and execution failures.

**629 unique editor sessions · 147 validation-accepted repairs · 133 held-out successes.** The 216-session matched panel uses 18 source checkpoints. Several sessions share each source. A held-out success requires a strictly positive gain in balanced test accuracy and at most two percentage points of recall loss on every class, after passing the corresponding validation rule. [Results report](submission_analysis/REPORT.md) · [Session data](submission_analysis/inventory.csv)

**Authors** — Fabian Schmeisser, Nauman Riaz, Khola Naseem, Nabeel Khalid, Andreas Dengel, Sheraz Ahmed  
**Affiliations** — RPTU Kaiserslautern-Landau and DFKI Kaiserslautern  
**Correspondence** — Fabian Schmeisser, fabian.schmeisser@dfki.de  
**arXiv identifier** — forthcoming

## Reproduce the paper from records

From the repository root, this command uses only the Python standard library. It verifies source hashes, resolves session IDs to prompt configurations, prints the principal counts and writes the grouped counts to `outputs/tables/`.

```bash
python -m scripts.reproduce
```

For the figures, comparison tables and paired bootstrap, the tested platform is Linux x86-64 with Python 3.10.15. A CPU suffices, and the analysis-only environment requires neither the image datasets nor editor access.

```bash
python3.10 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m scripts.tables
python -m submission_analysis.figures
python -m review_followup.figures
python -m submission_analysis.uncertainty
```

The two figure commands write five final-analysis PDFs and four original comparison PDFs to `outputs/figures/` and `outputs/original_figures/`. The bootstrap uses the released joint correctness arrays for 4,000 paired, class-stratified replicates. The [reproduction guide](docs/reproduction.md) maps paper sections to commands and records. [Fresh-checkout verification](docs/verification.md)

## Numerical quick start

For data preparation, training, numerical editing and evaluation, extend the same environment with the CPU wheels. The paper's historical runtime versions and the tested release versions are recorded separately.

```bash
python -m pip install 'sympy>=1.13.3' 'typing-extensions>=4.10' filelock networkx jinja2 fsspec
python -m pip install --no-deps --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchvision==0.23.0
python -m pip install -r requirements-numerical.txt
python -m scripts.study prepare --dataset MNIST
python -m scripts.study prepare --dataset Fashion-MNIST
```

Preparation downloads the official train/test files through torchvision, verifies their SHA-256 digests, and reconstructs the original validation and balanced repair partitions. Use `--offline` with pre-populated torchvision raw files in `data/`. Here is a small-MLP workflow. The output filenames must be unused.

```bash
python -m scripts.study train --seed 1001 --variant BASE --output-dir outputs/training
python -m scripts.study corrupt --checkpoint outputs/training/1001/BASE/model.pt --fault BIAS --target 7 --output outputs/bias.pt
python -m scripts.study repair --checkpoint outputs/bias.pt --method bias-outlier --output outputs/deployed.pt
python -m scripts.study evaluate --checkpoint outputs/deployed.pt
```

Training the example is optional. The corresponding historical source is supplied at `confirmatory/checkpoints/1001/BASE/model.pt`. The control identifies the bias outlier without receiving its index. The repair command deploys the source if its candidate fails validation. The separate evaluate command reports balanced accuracy, recall and confusion on validation and test.

## Run one editor session

The following example selects a published Gemma 31B MNIST opening with frozen biases. Previewing it uses the numerical environment and makes no inference call.

```bash
python -m scripts.editor --session 2556d4285639431db10ea6e04922727f --show-prompt
```

For live inference, prepare MNIST first, configure the separate Linux worker and model runtime described in the [editor guide](docs/editors.md), and run the same session ID without the preview flag. Each invocation gets a new directory under `outputs/editors/` containing the record and deployed checkpoint.

```bash
python -m scripts.editor --session 2556d4285639431db10ea6e04922727f
```

Open-weight editors require local model files and GPU inference. Astra requires access to the named proprietary model through the historical Codex app-server interface. Each session ID fixes the source, opening, disclosure, evidence, parameter permissions and recorded inference settings. Full historical transcripts and proprietary model availability limit exact replay. All paper analyses above work offline from the released results.

## Repository map

| Location | Contents |
|---|---|
| `configs/`, `prompts/` | Per-session settings, source metrics, deduplicated exact initial messages and worker-visible architectures |
| `scripts/`, `harness.py`, `worker.py`, `astra/`, `qwen/` | Entry points, open and proprietary editor adapters, isolated numerical worker and controller |
| `network.py`, `train*.py`, `confirmatory/`, `fashion_panel/`, `runs/` | Historical architectures, source training, split manifests, compact target checkpoints and numerical controls |
| `review_followup/`, `submission_analysis/` | Frozen numerical methods, published results, diagnosis annotations, candidate histories in tabular form, reproducible figures and statistics |
| `docs/`, `tests/` | Artifact availability, editor setup, licensing status and software checks |

## Citation

```bibtex
@misc{schmeisser2026diagnosis,
  title  = {From Diagnosis to Repair: An Empirical Study of Weight-Space Programming},
  author = {Schmeisser, Fabian and Riaz, Nauman and Naseem, Khola and Khalid, Nabeel and Dengel, Andreas and Ahmed, Sheraz},
  year   = {2026},
  note   = {Manuscript in preparation}
}
```

Machine-readable citation metadata are in [CITATION.cff](CITATION.cff). The repository includes the [Apache License 2.0](LICENSE). [Licensing and external resources](docs/licensing.md)
