# PFT endpoint inversion and decentralized qualification

Research branch qualification, 2026-12-05. These are executable experiments with raw numerical results, including negative findings. They do not establish full LLM weight recovery or production decentralized training.

| Entry | Purpose |
| --- | --- |
| endpoint_inverse.py / BASELINES.md | Endpoint ambiguity, same-width feature baselines, distributed sufficient statistics, retention assumptions |
| analytic_boundary_inverse.py / ANALYTIC_INVERSE.md | Direct drift/variance inversion, finite-difference PDE oracle, sampled passage observations, noise, reset/dual and interval feasibility |
| peer_stats_ring.py / PEER_RING.md | Four-process ring aggregation, cross-term necessity, provenance guards and a coherent poisoned contribution |
| CLOUD_REPRODUCTION.md | Completed hepta-runtime Kaggle execution, source identity, numerical comparison and limitations |
| FORMAT_GATE.md | Exact status of the repository formatting gate |

The three local result files are compact serializations; the cloud_result files are likewise explicitly documented compact representations. Reproduction commands and assumptions are in the corresponding notes. Source SHA-256 values are recorded in each run and in the cloud receipt.

No runtime activation, merge, or model capability transfer is claimed. The strongest constructive result is conditional identification of the specified first-passage dynamics, not recovery of a general transformer's weights from a prompt and answer.
