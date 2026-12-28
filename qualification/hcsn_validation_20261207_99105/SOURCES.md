# Source identity and evidence boundaries

Research cut: 2026-12-07, America/New_York. Execution receipts use UTC.

## Repository pins

All links below identify code or evidence, rather than claiming every linked artifact was rerun.

| Surface | Exact commit | Review role |
|---|---|---|
| main | `494689d10dde0883f9140b9ed6c42f1c97833fac` | Complete tracked-file byte inventory; targeted neuron, shared-encoder, publication and readiness semantics |
| latest rollover continuation | `bd31fb9d98cefd22d77af819d6af3b0e22f7334a` | This work's immutable parent; math, full-law/clock models, sealed context heads and prospective VarPro protocol |
| closed-loop certificate | `fd29c60b50bd730042a8ebcd3f3a63615504ad11` | Native FP32 error scope, including finite measured feedback trajectories |
| error contract | `df92003d9adf487552b83de5584ffbc740394641` | Numerical/readout error contract |
| message budget | `acea280fe62b516c4f0a97c7c498d1fbf2bab174` | Native population source and precision/staleness trade-offs |
| weight trajectory audit | `e9bac946448c9f25d96f4a480d5174fd3d21ad23` | Earlier weight editing and Q24 bridge evidence |

The main blob manifest, all remote branch refs observed at retrieval, and complete changed-path lists for the five research heads are in `audit/`. That inventory is not a semantic proof or a full security audit of all application code. No claim is made to have read all historical branch contents.

## Primary literature

1. Zhiguo He and Wei Xiong, **Rollover Risk and Credit Risk**, *Journal of Finance* 67(2), 391–429, 2012. [Author PDF](https://www.princeton.edu/~wxiong/papers/rollover.pdf). Debt/equity/free-boundary pricing and rollover losses; it does not itself define repeated neural reset or a separate regenerative put force.
2. Wunderlich and Pehle, **Event-based backpropagation can compute exact gradients for spiking neural networks**, *Scientific Reports* 11, 12829, 2021. [Paper](https://www.nature.com/articles/s41598-021-91786-z), [author preprint](https://arxiv.org/abs/2009.08378). Conventional hard-threshold SNNs already have event-gradient methods within their differentiability conditions.
3. Dao and Gu, **Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality**, ICML 2024. [Proceedings](https://proceedings.mlr.press/v235/dao24a.html). A serious linear-time sequence-model baseline; no HCSN superiority follows from avoiding quadratic attention alone.
4. Takehi, Teoh, Zhang and Khattab, **Sparks of Weight-Space Programming**, 2026-11-02. [Author research post](https://rikiyat.github.io/blog/weight-space-programming/). Early demonstrations of agent-authored weight programs; distinguish pretrained-agent knowledge and experiment/search cost from target-network gradient cost.
5. Li et al., **WeightCode: Installing New Capabilities into Neural Networks via Weight-Space Programming**, arXiv:2611.25476, v2 dated 2026-11-26. [Paper](https://arxiv.org/abs/2611.25476), [official code](https://github.com/Gen-Verse/WeightCode). Task-specific capability installation into trained networks; its strict no-label-optimization protocol is different from a fitted ridge head.
6. Lin Yao, **Do We Really Need an LLM for Weight-Space Programming? A Unified Forward-Only Optimization Framework and Its Capability Boundaries**, arXiv:2611.34612v3, 2026-12-02. [Paper](https://arxiv.org/html/2611.34612v3), [official implementation](https://github.com/synsis/weight_space_programming). Analytic forward-statistics operators and frozen-feature limits; a preprint, not independent verification of the present network.
7. Theodore O. Cochran, **How Much of a Weight-Space Edit's Gain Does an Inference Configuration Recover? A Preregistered Check on Qwen3.5-0.8B**, arXiv:2612.05890, 2026-12-03. [Paper](https://arxiv.org/abs/2612.05890). The 82% configuration comparison, remaining 7.85-point accuracy difference and 5.9-fold generated-token cost belong to that particular preregistered setup.

## Model-editing implementation evidence

- [ROME `compute_v.py`](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)
- [MEMIT `compute_z.py`](https://github.com/kmeng01/memit/blob/main/memit/compute_z.py)
- [AlphaEdit `compute_z.py`](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)

These target-vector routines contain gradient-based optimization even though the final matrix update has an analytic expression. The final solve and the whole editing pipeline are different claims.

## What this session actually reran

- All 54 previously sealed context heads on the two previously specified holdout populations, all nine arms and seven conditions: 756 encoder calls and 1,512 head rows. Their saved-head arithmetic and exact serialized budget verifier passed.
- The previous clock archive verifier against the saved 216 evaluation rows and 216 saved fitted-head rows, without refitting.
- New HX admissibility and projection counterexamples, Green-kernel integration checks and fixed numerical stress cases; subsequent cross-review failures and repairs are preserved.
- New protected-weight and square-root ridge regression tests, including rounded installed-weight checks.
- Exact-rational native mixing and reinjection-order reference-kernel checks.
- Independent replay of the VarPro qualification directional differences. Full experiment acceptance is separate and must be established from the completed artifact set.

The execution receipts and final report determine which later running experiments completed. A launch, a source hash, a passed qualification or a mathematical derivation alone is not a successful task-level training result.
