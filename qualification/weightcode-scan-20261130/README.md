# WeightCode SCAN reproduction — 2026-11-30

## Measured outcome

The unmodified public author harness reproduced the published SCAN child checkpoint bit for bit. No LLM was called and no gradient update was performed in this reproduction. The pretrained base and the previously synthesized editor were downloaded from the authors; their original training and LLM synthesis were not repeated.

| Fixed arm | Changed weights | New commands, correct / 2,568 | Old commands, correct / 1,000 |
|---|---:|---:|---:|
| Base | 0 | 0 | 996 |
| Published embedding + readout edit | 257 | 2,563 | 996 |
| Embedding only | 128 | 0 | 996 |
| Readout only | 129 | 683 | 996 |
| Permuted delta, same support, seed 20261130 | 257 | 0 | 996 |

The base contains 803,975 parameters. The full edit improves new-command exact match to 99.8052959502% with zero fixed/broken changes on the 1,000 old commands. The permutation arm shuffles the changed coordinate values within each edited tensor; the single bias coordinate is necessarily unchanged. Its post-rounding L2 update norm is 9.7396017085, versus 9.7396017175 for the published edit. This is one fixed permutation seed, not a multi-seed distribution.

`author_result.json` is the complete unmodified harness result. `ablations.json` contains the complete fixed-arm measurements and model hashes. `ablation_plan.json` was written before the local held-out scores were returned. This is a mechanism audit of a known published program; it is not an independent blinded discovery experiment. No variant was selected or tuned from the test scores.

## Pinned inputs

- Author source: https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a
- Source commit: `297c24db4b63c09a78d3552ac5f90865eaf95c9a`; no tracked source modifications.
- Dataset: `Boom5426/WeightCode`, revision `4c27541829737b8a4c438634d12792043409706d`.
- Dataset SHA256SUMS file: `31edb7a83866bb9950e527a8f2d7d55826089a75552f1a34efa6a8247faba0e4`.
- Base NPZ bytes: `f19aa83484a31a61c13843ef736b9f2451a233e1ee6c53e7c7955d19099b25bf` (3,234,154 bytes).
- Base canonical tensor hash: `9cee872c639d5d419cf759c9cff80ec86462b5533fdb64252220efd0a93126bc`.
- Editor source: `b003c6b9e7a03a3d367633b600cb2ca8cac11cde428ea12b55bdc60362fc5320`.
- Rebuilt/published child canonical tensor hash: `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`.
- Held-out test tensor hash: `32f4aea890601a2193db6b704c3475fe3408812b391f79a455f1e9a15d6c393a`.
- SCAN source commit: `c4b756cbc010d75c912f16c42c8f15dc6b7e6c8f` from https://github.com/brendenlake/SCAN.

The harness validates every download against its pinned digest, rebuilds the test split, verifies the editor source before execution, and compares the resulting child to the published tensor hash. `provenance.json` records every downloaded HF file digest. `scan_fetch.json` records every SCAN source digest.

## Runtime and cost accounting

Measured environment: Linux x86-64, Python 3.12.14, NumPy 2.3.5, four CPU/BLAS threads; no PyTorch or GPU dependency.

| Phase | Observed wall seconds |
|---|---:|
| First HF manifest / model / session / editor download | 53.9367 |
| First SCAN text-source download | 17.1504 |
| Unmodified author replay + complete held-out evaluation, with downloads cached | 74.7864 |
| Five fixed evaluation arms, including repeated base and full child | 59.6670 |

The first two download phases plus author reproduction total 145.8735 seconds. The published editor's local output reports 50.7174 seconds for its update procedure, including forward-pass diagnostics. Clone time, human/agent inspection time, peak RSS and training costs were not measured; do not treat the table as a full setup-cost or BP-speed comparison. Detailed timing records are included.

## Reproduce

The WeightCode author source uses the MIT license; SCAN source data carry their upstream BSD license. Both source license texts are included. Checkpoints and datasets are not redistributed in this evidence package. Prepare Python >=3.12 with NumPy (the measured run used NumPy 2.3.5), then:

```bash
git clone https://github.com/Gen-Verse/WeightCode.git /tmp/weightcode-source
git -C /tmp/weightcode-source checkout --detach 297c24db4b63c09a78d3552ac5f90865eaf95c9a
python run_reproduction.py --checkout /tmp/weightcode-source --out /tmp/weightcode-scan-run
```

The command runs the author's `weightcode.application.cli.main` with `--threads 4 reproduce scan`. The author harness executes this reviewed, published, source-hash-checked program without bubblewrap by default. The same harness supports `--sandbox-python` when a suitable sandbox interpreter is available. It must not be used to execute an arbitrary freshly generated program without isolation.

The author result prints a run directory under `/tmp/weightcode-scan-run/runs/`. Use that exact directory for the predeclared ablations:

```bash
python run_ablations.py --checkout /tmp/weightcode-source --evidence /tmp/weightcode-scan-run --run /tmp/weightcode-scan-run/runs/RUN_DIRECTORY_FROM_OUTPUT
```

The wrappers pin the author source commit. The ablation wrapper refuses to proceed unless the author reproduction passed and the reconstructed child matches the published hash. Models and datasets are intentionally fetched from their pinned public sources; this evidence directory contains only small text/JSON files and the two wrappers.

## Transfer to Hepta

The tested program reuses a network that already knows the command grammar and the composition rules for walk/look/run. It writes the jump embedding from their centroid and writes an I_JUMP head row plus bias from the existing readout and diagnostic margins. All 257 edits retain the architecture and forward code. The complete grammar is known, and diagnostic forward passes include generated grammar commands without held-out target labels.

The local ablations support a coordinated representation/readout mechanism. They do not establish a universal algorithm for acquiring arbitrary missing capabilities, replacing all BP, creating a foundation model, or improving the current Hepta checkpoints. The next relevant Hepta step is to select a concrete existing representational defect, bind its parent/model-family/feature semantics, apply a reusable program, and verify independent new-task benefit plus old-task retention through the actual Q24 cold-load / adoption / final-use path. A same-budget BP comparison must include LLM synthesis, diagnostics, feature extraction, validation, serialization and distribution.

## Research sources

- WeightCode v2, 2026-11-26: https://arxiv.org/abs/2611.25476v2
- MIT WSP author report, 2026-11-02: https://rikiyat.github.io/blog/weight-space-programming/
- WeightLoop v2, 2026-11-14: https://arxiv.org/abs/2611.07319v2
- Test-time regression, JMLR 27(169), 2026: https://www.jmlr.org/papers/v27/25-0903.html

