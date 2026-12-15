# Primary references and their evidential scope

Checked 2026-12-14. Publication labels below come from official proceedings,
publisher/author pages, or the explicitly identified author repository. A paper's
reported benchmark result is not a result reproduced in this repository.

| ID | Primary source and status | Relevance and boundary |
|---|---|---|
| R1 | Ross, Gordon, Bagnell. [A Reduction of Imitation Learning and Structured Prediction to No-Regret Online Learning](https://proceedings.mlr.press/v15/ross11a.html). AISTATS 2011, PMLR 15. | DAgger studies learner-induced state distributions. Its guarantees require additional assumptions; observing teacher traces alone does not meet them. |
| R2 | Lin, Kong, Stich, Jaggi. [Ensemble Distillation for Robust Model Fusion in Federated Learning](https://proceedings.neurips.cc/paper_files/paper/2020/hash/18df51b97ccd68128e994804f3eccc87-Abstract.html). NeurIPS 2020. | FedDF aggregates heterogeneous models through their outputs on common inputs. It supports functional fusion as an approach, not arbitrary averaging of incompatible weights. |
| R3 | Bell, Carfi', Gramaglia, Lomonaco. [Continual Model Routing in Evolving Model Hubs](https://proceedings.mlr.press/v306/bell26a.html). ICML 2026, PMLR 306. | CARvE/CMRBench explicitly address routing as models and domains grow. The reported benchmark includes over 2,000 candidate models; a hub's growth does not eliminate router learning. |
| R4 | Fang et al. [AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models](https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html). ICLR 2025. | Projects edits relative to preserved representations. This motivates the fixed-representation preservation condition in THEORY.md; it does not establish universal preservation for every future input. |
| R5 | Gu, Huang, Gu, Zhang. [UltraEdit: Training-, Subject-, and Memory-Free Lifelong Editing in Language Models](https://arxiv.org/abs/2505.14679). Author v3 dated 2026-03-10, marked TMLR 2026; [official code](https://github.com/XiaojieGu/UltraEdit) reports acceptance. | The current abstract explicitly says a hidden state **and its gradient** are used for the one-step parameter shift. “Training-free” is not equivalent to absence of backward computation. OpenReview verification was unavailable to this review; the author paper and repository provide the stated status. |
| R6 | Ma et al. [More Edits, More Stable: Understanding the Lifelong Normalization in Sequential Model Editing](https://proceedings.mlr.press/v306/ma26f.html). ICML 2026, PMLR 306. | StableEdit combines normalization of value gradients and ridge-regularized regression. Its stability analysis does not make nonlinear representation learning a closed-form problem. |
| R7 | Li, Zhang, Liu, Li. [Modality-Decoupled Online Recursive Editing](https://proceedings.mlr.press/v306/li26ji.html). ICML 2026, PMLR 306. | M-ORE combines module-wise statistics, a fixed low-rank space, and Sherman–Morrison recursion. Its constant-per-edit statement is relative to the number of historical edits, not all model dimensions or total training cost. |
| R8 | Yang et al. [Fine-tuning Done Right in Model Editing](https://proceedings.iclr.cc/paper_files/paper/2026/hash/74b8ccb5ad21871fd436867df19c35ac-Abstract-Conference.html). ICLR 2026. | LocFT-BF shows the importance of shuffled epoch/minibatch training and parameter locations. An overfit sequential per-sample FT implementation is an inadequate sole BP baseline. |
| R9 | Ikram, Firouzkouhi, Tu, Soltanolkotabi, Rashidinejad. [CrispEdit: Low-Curvature Projections for Scalable Non-Destructive LLM Editing](https://proceedings.mlr.press/v306/ikram26a.html). ICML 2026, PMLR 306. | Formulates capability preservation as a constraint and uses Gauss–Newton/K-FAC structure for efficient projection. This is a constrained second-order editing approach, not evidence of general training without gradients. |
| R10 | Zeng et al. [AgentTuning: Enabling Generalized Agent Abilities for LLMs](https://aclanthology.org/2024.findings-acl.181/). Findings of ACL 2024. | Provides an interaction-trajectory tuning baseline and public AgentInstruct data. Transfer from demonstrations should be measured on distinct task settings. |
| R11 | [AgentBank: Towards Generalized LLM Agents via Fine-Tuning on 50000+ Interaction Trajectories](https://aclanthology.org/2024.findings-emnlp.116/). Findings of EMNLP 2024. | Public trajectory research spanning multiple agent skills; a candidate downstream baseline subject to checking dataset licenses and splits. |
| R12 | Diskin et al. [Distributed Deep Learning In Open Collaborations](https://proceedings.neurips.cc/paper_files/paper/2021/hash/41a60377ba920919939d83326ebee5a1-Abstract.html). NeurIPS 2021. | DeDLOC demonstrates collaborative training with heterogeneous participants, while explicitly treating bandwidth, latency, and reliability as design constraints. It does not make heterogeneous models semantically interchangeable. |
| R13 | Borzunov et al. [Petals: Collaborative Inference and Fine-tuning of Large Models](https://aclanthology.org/2023.acl-demo.54/). ACL 2023 System Demonstrations. | Demonstrates collaborative execution of compatible large-model components and custom extensions. It is evidence for a distributed execution design, not spontaneous circuit formation from unrelated agents. |
| R14 | He et al. [Agent Lightning v1.0: Towards Harnessed Agentic RL](https://www.microsoft.com/en-us/research/publication/agent-lightning-v1-0-towards-harnessed-agentic-rl/). Microsoft Research, August 2026, explicitly labelled arXiv technical report. | Connects agent harnesses to training through a request/response proxy and studies retokenization, aggregation, and scheduling. It supports separation of execution and training; it is not a decentralized consensus or gradient-free training result. |
| R15 | Bell, Thudi, Franzese, Papernot, Goldwasser. [Efficient Public Verification of Private ML via Regularization](https://proceedings.mlr.press/v306/bell26b.html). ICML 2026, PMLR 306. | Studies cheaper verification of differential-privacy guarantees for stochastic convex optimization. Its theorem is not a generic proof of useful LLM training or proof that every participant did unique work. |

## Method details checked beyond abstracts

The official [LocFT-BF paper](https://proceedings.iclr.cc/paper_files/paper/2026/file/74b8ccb5ad21871fd436867df19c35ac-Paper-Conference.pdf)
explains its breadth-first/minibatch comparison in sections 2.2–2.5. This is why
the experiment plan charges a strong, replay-aware FT baseline rather than
assuming that one-pass editing is necessarily superior to BP.

The [author-hosted M-ORE manuscript](https://fangmingliu.github.io/files/icml26-mllm.pdf)
states an update of the form `Delta B = -eta G P`, where G is an edit-loss
gradient. Appendix E explicitly excludes the forward/backward gradient cost
from its editor-specific complexity accounting. This accessible file is a
prepublication reviewer-format version; the official PMLR page establishes the
published title and venue, while the final PMLR PDF could not be retrieved in
this review. The precise final algorithm should be checked before reproducing
M-ORE. The available evidence does not support treating its closed-form write
as an end-to-end backpropagation-free method.

## What the literature does and does not settle

There is evidence for trajectory transfer, functional multi-model distillation,
distributed compatible-model execution, continual model routing, and efficient
targeted edits. These results motivate a hybrid system: fast local analytic
updates when targets and frozen features admit them; constrained gradient-based
updates when representation learning is needed; and periodic distillation plus
independent task-level retention evaluation.

The four propositions in THEORY.md are explicit derivations for the stated
setting. They are not claims that these papers prove the proposed Hepta system
works, that observed trajectories reveal hidden reasoning, that all useful
skills fit a fixed head, or that more users necessarily produce better global
capabilities. Those claims require the separate learning and system experiments
specified in the experiment matrix.
