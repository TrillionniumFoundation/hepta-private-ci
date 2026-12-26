<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.svg">
    <img alt="Model-Space Programming for Zero-Gradient Repair of Foundation Models" src="assets/banner.svg" width="100%">
  </picture>
</p>

<p align="center"><b>English</b> · <a href="assets/README_zh.md">简体中文</a> · <a href="assets/README_zh-Hant.md">繁體中文</a> · <a href="assets/README_ja.md">日本語</a> · <a href="assets/README_ko.md">한국어</a> · <a href="assets/README_th.md">ภาษาไทย</a> · <a href="assets/README_tr.md">Türkçe</a></p>

<p align="center">
  <a href="https://arxiv.org/abs/2612.20369"><img alt="arXiv 2612.20369" src="assets/badges/arxiv.svg"></a>
  <a href="https://huggingface.co/datasets/dengzhe-hou/Model-Space-Programming"><img alt="Hugging Face" src="assets/badges/hugging-face.svg"></a>
  <a href="https://github.com/dengzhe-hou/Model-Space-Programming"><img alt="GitHub" src="assets/badges/github.svg"></a>
  <a href="https://dengzhe-hou.github.io/Model-Space-Programming/"><img alt="Website" src="assets/badges/website.svg"></a>
</p>
<p align="center">
  <a href="scores/per_run.csv"><img alt="Scores" src="assets/badges/scores.svg"></a>
  <a href="LICENSE"><img alt="Code License" src="assets/badges/code-license.svg"></a>
  <a href="https://creativecommons.org/licenses/by/4.0/"><img alt="Data License" src="assets/badges/data-license.svg"></a>
  <a href="https://www.python.org/downloads/"><img alt="Python" src="assets/badges/python.svg"></a>
</p>

**Model-Space Programming (MSP)** lets an agent repair a pretrained model without computing parameter gradients. A single patch can change the weights, the architecture, or both. It can also make the model abstain when the input lacks the evidence needed to answer.

This repository contains the code and [per-run scores](scores/per_run.csv) for *MSP: From Weight-Space Programming to Model-Space Programming for Zero-Gradient Repair of Foundation Models*.

## 🔥 News

- **2026-12** Preprint released on [arXiv (2612.20369)](https://arxiv.org/abs/2612.20369) alongside the research code, the [MSP-Bench v1 data](https://huggingface.co/datasets/dengzhe-hou/Model-Space-Programming), and the [project page](https://dengzhe-hou.github.io/Model-Space-Programming/).

## MSP-Bench

Fine-tuning on scarce data can erode skills that a pretrained model already has. Some failures also stem from the information a model can represent or the outputs it can produce. Uni-Mol uses pairwise distances to describe molecular geometry, but two mirror-image molecules can have identical distances. Cellpose-SAM assigns each pixel to a single instance, so it cannot mark a pixel as belonging to two overlapping cells.

<p align="center">
  <img src="docs/assets/img/fig1-teaser.png" width="100%" alt="Model-Space Programming and the four ways a patch can respond to a repair task">
</p>

**MSP-Bench** tests patches on 23 tasks with fixed data splits and acceptance criteria.

- **Track B** covers 16 controlled tasks on ResNet-50, CLIP ViT-B/16, ModernBERT-base and a small MLP. Four tasks each test weight edits (W), architecture edits (A), joint edits (J) and abstention (R).
- **Track A** covers seven failures found in public checkpoints across remote sensing, speech, vision, vision-language retrieval, long-context language and audio-visual question answering.

An editing agent or forward-only solver inspects the public model source and a small calibration set, then submits a standalone `apply_patch.py`. MSP-Bench checks the patch in two stages.

1. **Cold generation** regenerates the patch from source in a network-isolated sandbox using only calibration data.
2. **Cold evaluation** applies the sealed patch to the original checkpoint and scores it on held-out data.

Both stages enforce zero parameter gradients and record changes to parameters, buffers and architecture. Deterministic rules score abstention from individual query records.

## Results

On the 11 architecture and joint tasks, fixed-architecture baselines passed 0 of 11 tasks. Coding agents made three attempts per task and passed up to 28 of 33 runs. The following values come from Table 1 of the paper.

| Method | Track B (12) | Track A (5) | 50/50 Mean | Pooled (17) | Arch.+Joint (11) | Track B Abstain (4) |
|---|---:|---:|---:|---:|---:|---:|
| Original | 0.0% (0/12) | 0.0% (0/5) | 0.0% | 0.0% (0/17) | 0.0% (0/11) | 75.0% (3/4) |
| Always-Refuse (dummy) | 0.0% (0/12) | 0.0% (0/5) | 0.0% | 0.0% (0/17) | 0.0% (0/11) | 75.0% (3/4) |
| FWSP (cert. A3) | 33.3% (4/12) | 20.0% (1/5) | 26.7% | 29.4% (5/17) | 0.0% (0/11) | N/A (no abstain) |
| GPT-6.2 Astra‡ | 88.9% (32/36) | 53.3% (8/15) | 71.1% | 78.4% (40/51) | 84.8% (28/33) | 100.0% (12/12) |
| Claude Opus 5.5 | 69.4% (25/36) | 26.7% (4/15) | 48.1% | 56.9% (29/51) | 72.7% (24/33) | 100.0% (12/12) |
| Gemini 4 Neon | 77.8% (28/36) | 40.0% (6/15) | 58.9% | 66.7% (34/51) | 75.8% (25/33) | 100.0% (12/12) |
| DeepSeek V4 Pro | 75.0% (27/36) | 20.0% (3/15) | 47.5% | 58.8% (30/51) | 63.6% (21/33) | 91.7% (11/12) |
| Qwen3-Coder-Next | 13.9% (5/36) | 0.0% (0/15) | 6.9% | 9.8% (5/51) | 15.2% (5/33) | 66.7% (8/12) |
| Weight-first (cross-validated) | 50.0% (18/36) | 13.3% (2/15) | 31.7% | 39.2% (20/51) | 27.3% (9/33) | 91.7% (11/12) |
| Few-Shot LoRA (cert. A3, grad. ref.) | 25.0% (3/12) | 20.0% (1/5) | 22.5% | 23.5% (4/17) | 0.0% (0/11) | 0.0% (0/4) |

The primary repair score is the equal-weight mean of Track B and Track A. Abstention uses 12 runs per agent on the four Track B abstention tasks, where the original model and the Always-Refuse dummy reach 75.0% unrepaired. Baselines ran once per task. Few-shot LoRA uses gradients and is listed as a gradient reference. The GPT-6.2 Astra row (marked ‡) comes from a clean rerun after a shared tool fix.

## Quick start

This release archives the code that produced the paper results. The statistics behind Table 1 run anywhere with Python and NumPy.

```bash
git clone https://github.com/dengzhe-hou/Model-Space-Programming.git
cd Model-Space-Programming
pip install numpy
python msp_bench/aggregate/recount_tier1.py          # writes scores/tier1_recount.json
python msp_bench/aggregate/assemble_paper_receipt.py # writes scores/paper_numbers.json
```

`scores/per_run.csv` holds one row per run with its pass decision and gate results. The two scripts recompute every Table 1 cell, the paired bootstrap intervals and the other paper numbers derived from it.

Running the two-stage cold check itself needs Linux, a GPU, Apptainer 1.5.3 or bubblewrap, and network namespaces. Copy `msp_bench/config.example.yaml` to `msp_bench/config.yaml`, set the paths, and install `requirements.txt`. Most of this code still expects the original lab layout, and [STATUS.md](STATUS.md) lists what remains before it runs elsewhere. We plan to make it portable in later releases.

## MSP-Bench data

The Track B task data are on Hugging Face under CC BY 4.0. They include calibration and test inputs, the small task checkpoints and fault deltas, the scoring targets, and the per-run scores.

```bash
pip install huggingface_hub
hf download dengzhe-hou/Model-Space-Programming --repo-type dataset --local-dir msp_bench_data
```

For older installations that provide `huggingface-cli`, use the following equivalent command.

```bash
huggingface-cli download dengzhe-hou/Model-Space-Programming --repo-type dataset --local-dir msp_bench_data
```

The pretrained backbones (ResNet-50, CLIP ViT-B/16 and ModernBERT-base) are not redistributed. `manifest.json` in the dataset pins the source and revision of each one. Track A data are not hosted either, and the preparation scripts in `tasks/track_a` rebuild them from the original sources. The Track B test targets are public, so blind scoring on these splits is no longer possible.

## Reproduce the paper figures

The data figures of the paper can be redrawn from the summary values in `figures/data/synced_summary.json`.

```bash
pip install matplotlib numpy
python figures/gen_fig3_leaderboard.py   # Figure 3, repair and abstention results
python figures/gen_fig4_unimol.py        # Figure 4, Uni-Mol case study
python figures/gen_fig5_cellpose.py      # Figure 5, Cellpose-SAM case study
```

Outputs are written to `figures/out` as PDF, SVG and PNG. Figures 1 and 2 are diagrams and are not generated by code.

## Contribute

[Report a correction](https://github.com/dengzhe-hou/Model-Space-Programming/issues/new?template=correction.yml) · [Suggest a method](https://github.com/dengzhe-hou/Model-Space-Programming/issues/new?template=method.yml) · [Propose a task](https://github.com/dengzhe-hou/Model-Space-Programming/issues/new?template=task.yml) · [Task template](community/task_template/)

Try a small repair and recount an existing submission with Python 3.9+ and the standard library.

```bash
python community/task_template/example.py
python community/results.py evaluate --csv scores/per_run.csv --arm astra_clean
```

The [contributing guide](CONTRIBUTING.md) explains how to package and check your own run outcomes. [Community results](https://dengzhe-hou.github.io/Model-Space-Programming/#community) are self-reported and kept separate from the published results.

## Repository layout

```text
msp_bench/
  check/                 two-stage cold check, sandboxes, zero-gradient and state checks
  scoring/               Track B scoring, acceptance replay, baseline policy, centered R²
  aggregate/             Table 1 recount and paper numbers from scores/per_run.csv
  config.example.yaml    paths, sandbox settings and editor budgets
tasks/
  track_b/               specs, thresholds, builders, adapters and cold configs (16 tasks)
  track_a/               task interfaces, preparation scripts, scorers and id lists (7 tasks)
reference_patches/       one reference apply_patch.py per Track B task
baselines/               FWSP, few-shot LoRA and Always-Refuse
controls/weight_first/   Weight-first gated control
figures/                 scripts and summary data for Figures 3 to 5
scores/                  per-run results and the numbers printed in the paper
third_party/             WeightBench subset and third-party notices
docs/                    project page
STATUS.md                what runs outside the original lab environment
```

## Links

- [Paper on arXiv (2612.20369)](https://arxiv.org/abs/2612.20369) ([PDF](https://arxiv.org/pdf/2612.20369))
- [Project page](https://dengzhe-hou.github.io/Model-Space-Programming/)
- [MSP-Bench on Hugging Face](https://huggingface.co/datasets/dengzhe-hou/Model-Space-Programming)
- [Per-run scores](scores/per_run.csv)
- [Reproduction status](STATUS.md)
- [Questions and issues](https://github.com/dengzhe-hou/Model-Space-Programming/issues)

## License

The code in this repository is released under the [MIT License](LICENSE). The MSP-Bench data on Hugging Face are released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Third-party models, datasets and code keep their original licenses, which are listed in [THIRD_PARTY.md](THIRD_PARTY.md).

## Citation

See also [`CITATION.bib`](CITATION.bib).

```bibtex
@article{hou2026msp,
  title         = {{MSP}: From Weight-Space Programming to Model-Space Programming for Zero-Gradient Repair of Foundation Models},
  author        = {Hou, Dengzhe and Yamada, Kazunori D.},
  journal       = {arXiv preprint arXiv:2612.20369},
  year          = {2026},
  eprint        = {2612.20369},
  archivePrefix = {arXiv},
  primaryClass  = {cs.LG},
  doi           = {10.48550/arXiv.2612.20369},
  url           = {https://arxiv.org/abs/2612.20369}
}
```
