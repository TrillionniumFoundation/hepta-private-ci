# Source audit for endpoint inversion and reusable weight editing

Verified against primary sources on 2026-12-29 (America/New_York). Dates below are publication/submission dates, not search-engine relative-date labels. Original research interpretation is separated from authors' reported findings.

## Latest weight-space programming evidence

1. **Sparks of Weight-Space Programming: LLMs can natively read & write neural network weights.** Rikiya Takehi, Jayden Teoh, Alex Zhang, Omar Khattab. Author research blog, 2026-11-02; no conference publication established. https://rikiyat.github.io/blog/weight-space-programming/
   - Reported evidence includes small-network program construction and a targeted Qwen3.5-0.8B looping repair using practice data, weight access, Python, and a bounded forward-evaluation budget.
   - The same page reports that editing Gemma 3 270M did not establish a math gain. Weight access, structural knowledge, and forward evaluations must not be erased from the experimental description.
   - Supports targeted weight repair; does not establish arbitrary-network endpoint identification or universal training replacement.

2. **WeightCode: Installing New Capabilities into Neural Networks via Weight-Space Programming.** Bo Li, Taoyong Cui, Bob Zhang, Mengran Li, Chengyang Zhang, Yang Zhang, Pheng Ann Heng, Wanli Ouyang, Pengfei Li, Luxia Zhang, Zhenfei Yin, Yingcheng Wu, Ling Yang. arXiv:2611.25476; submitted 2026-11-19, v2 2026-11-26; preprint. https://arxiv.org/abs/2611.25476
   - Executable programs adapt to existing model weights and task knowledge. Authors report capability installation, sequential additions, and cross-network program reuse; copying the numerical edit transfers poorly in the reported independently trained ViTs.
   - Most relevant design implication: exchange a validated update program plus compatibility contract and local evidence, rather than assume that a numerical tensor delta is portable across models.
   - Official implementation: https://github.com/Gen-Verse/Weight-Intelligence (the linked WeightCode URL redirects here). MIT license. SCAN reproduction has NumPy-only dependencies; no editor API call is required to replay the published program.

3. **Weight-Space Programming Writes In-Context Learning and Matches Fine-Tuning in Language Models.** Konstantinos Skianis, Aristidis Likas. arXiv:2611.26841; submitted 2026-11-19, v2 2026-11-23; preprint. https://arxiv.org/abs/2611.26841
   - Across six tasks and three weaker-model families, edits often install an ICL task vector into near-silent MLP units. Reported accuracy can match ICL/fine-tuning on the same examples, but wording changes and incomplete runs qualify the comparison.
   - Supports a mechanistic, localized installation route; motivates prompt-variation evaluation and recording all candidate/rerun costs.

4. **WeightBench: Evaluating Language Models as Weight-Space Programmers.** Aayush Marasini, Barsat Khadka, Nick Rahimi. arXiv:2611.18553; submitted 2026-11-13; preprint. https://arxiv.org/abs/2611.18553
   - 42 tasks cover reading, fixing, writing, impossibility recognition, and data-free compression, with target networks from 2K to 7B parameters. The paper reports much stronger performance on small readable policies than on language-model repair and impossible-edit recognition.
   - Supports explicit impossible-task controls and separation of a successful small structured benchmark from general LLM editing claims.
   - Official implementation: https://github.com/Aayush-Marasini/WeightBench

## Established editing and aggregation baselines

5. **CrispEdit: Low-Curvature Projections for Scalable Non-Destructive LLM Editing.** Zarif Ikram, Arad Firouzkouhi, Stephen Tu, Mahdi Soltanolkotabi, Paria Rashidinejad. ICML 2026, PMLR 306:49502-49525, conference 2026-07-06–11. https://proceedings.mlr.press/v306/ikram26a.html
   - Capability retention is an explicit constraint, expressed through Bregman divergence and Gauss–Newton curvature; K-FAC and matrix-free projection make the local second-order method scalable.
   - Relevant comparison: retention can be a model-behavior constraint rather than only an input-feature nullspace. A local curvature model still requires actual finite-update evaluation.
   - Official implementation: https://github.com/zarifikram/CrispEdit

6. **AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models.** Junfeng Fang, Houcheng Jiang, Kun Wang, Yunshan Ma, Jie Shi, Xiang Wang, Xiangnan He, Tat-Seng Chua. ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
   - Projects weight perturbations into a nullspace associated with preserved knowledge. The algebraic mechanism is local to a represented set of protected keys; it should not be described as unrestricted global preservation for every possible prompt.
   - Official implementation: https://github.com/jianghoucheng/AlphaEdit

7. **Accelerating Heterogeneous Federated Learning with Closed-form Classifiers (Fed3R).** Eros Fanì, Raffaello Camoriano, Barbara Caputo, Marco Ciccone. ICML 2024, PMLR 235:13029-13048, 2024-07-21–27. https://proceedings.mlr.press/v235/fani-24a.html
   - With a fixed feature extractor, local sufficient statistics aggregate to the centralized ridge solution. Partition and sampling-order invariance hold for that specified frozen-feature objective.
   - This is established prior art for exact additive Gram/cross-moment merging. It does not prove end-to-end nonlinear decentralized training, privacy of individual statistics, or correct merging between incompatible feature bases.
   - Official project: https://fed-3r.github.io/

8. **TIES-Merging: Resolving Interference When Merging Models.** Prateek Yadav, Derek Tam, Leshem Choshen, Colin A. Raffel, Mohit Bansal. NeurIPS 2023. https://proceedings.neurips.cc/paper_files/paper/2023/hash/1644c9af28ab7916874f6fd6228a9bcf-Abstract-Conference.html
   - Demonstrates interference from redundant updates and conflicting signs, proposing trimming, sign election, and aligned merging.
   - Supports testing merge conflict and retention explicitly. It is a heuristic baseline, not an equivalence theorem for arbitrary cell edits.

9. **Git Re-Basin: Merging Models modulo Permutation Symmetries.** Samuel K. Ainsworth, Jonathan Hayase, Siddhartha Srinivasa. ICLR 2023. Author-lab publication record: https://personalrobotics.cs.washington.edu/publications/ainsworth2023gitrebasin/ ; paper: https://arxiv.org/abs/2209.04836 ; code: https://github.com/samuela/git-re-basin
   - Matches hidden units under network permutation symmetries before weight-space merging.
   - Supports the need for a shared coordinate chart or explicit correspondence. Equal input/output functions do not imply equal numerical parameter tensors.

## FBSDE and endpoint inverse-problem foundations

10. **Solving forward-backward stochastic differential equations explicitly — a four step scheme.** Jin Ma, Philip Protter, Jiongmin Yong. Probability Theory and Related Fields 98:339–359, 1994. Author-hosted published paper: https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf
   - Studies adapted state processes for a specified FBSDE under its coefficient assumptions, using a related quasilinear parabolic PDE.
   - Its uniqueness result concerns the solution process of the specified equation; it is not an identification theorem for unknown coefficients or neural weights from a single observed endpoint pair.

11. **Solving high-dimensional partial differential equations using deep learning.** Jiequn Han, Arnulf Jentzen, Weinan E. PNAS 115(34):8505–8510, online 2018-08-06, issue 2018-08-21; DOI 10.1073/pnas.1718942115. https://pmc.ncbi.nlm.nih.gov/articles/PMC6112690/
   - Represents high-dimensional semilinear parabolic PDEs through BSDEs and trains neural approximations of the unknown solution gradient using terminal mismatch.
   - A BSDE formulation can furnish a numerical objective. This work uses learning to solve that objective; it does not make inverse coefficient estimation disappear or eliminate training by a change of notation.

12. **Nonparametric estimation of forward-backward stochastic differential equations with random terminal time.** Shaolin Ji, Chenyao Yu, Linlin Zhu. Probability, Uncertainty and Quantitative Risk 10(2):213–240, 2025; accepted 2025-01-21, online 2025-04-14; DOI 10.3934/puqr.2025010. https://www.aimsciences.org/article/doi/10.3934/puqr.2025010
   - Estimates functional coefficients from a statistical observation regime, with long observation spans and short sampling intervals and explicit bias/variance asymptotics.
   - Useful recent contrast: coefficient inference requires an observation model and information growth, not merely declaring terminal conditions.

13. **On approximation of BSDE and multi-step MLE-processes.** Yu. A. Kutoyants. Probability, Uncertainty and Quantitative Risk 1, article 4, 2016-08-16; DOI 10.1186/s41546-016-0005-0. https://link.springer.com/article/10.1186/s41546-016-0005-0
   - Separates unknown finite-dimensional coefficient estimation from computing the corresponding BSDE solution. Estimators use forward-process observations and specified small-noise/high-frequency/long-span limits.
   - Provides a direct source for the distinction between a state boundary problem and parameter identification.

14. **A survey of the Schrödinger problem and some of its connections with optimal transport.** Christian Léonard. Discrete and Continuous Dynamical Systems 34(4):1533–1574, 2014 (online October 2013); DOI 10.3934/dcds.2014.34.1533. https://www.aimsciences.org/article/doi/10.3934/dcds.2014.34.1533
   - A Schrödinger bridge selects a path measure under prescribed marginals relative to a reference process and an entropy objective.
   - The selected process depends on that reference/objective. Endpoint matching alone does not identify whichever unknown mechanism originally produced the observations.

15. **Diffusion Schrödinger Bridge with Applications to Score-Based Generative Modeling.** Valentin De Bortoli, James Thornton, Jeremy Heng, Arnaud Doucet. NeurIPS 2021. https://papers.neurips.cc/paper_files/paper/2021/hash/940392f5f32a7ade1cc201767cf83e31-Abstract.html
   - Uses iterative proportional fitting to approximate an entropy-regularized transport problem over path space.
   - Supports a constructive distribution-to-distribution path-design route, with an iterative numerical solver. It is different from uniquely recovering all network weights from one input and one final output.

## Additional current primary sources verified during final review

16. **WeightCLIP: Aligning Datasets and Models for Weight Space Learning.** Aron Asefaw, Konstantinos Tzevelekakis, Damian Falk, Léo Meynent, Damian Borth. ICML 2026, PMLR 306:4087–4104. https://proceedings.mlr.press/v306/asefaw26a.html ; official code https://github.com/HSG-AIML/weightCLIP
   - Aligns a learned weight autoencoder with a dataset encoder through contrastive training. Dataset prompts can then generate weights in the learned model distribution, with an additional latent-refinement procedure.
   - This supplies a possible learned prior or compatible coordinate representation. It does not identify arbitrary historical weights from one prompt and its answer. Its representation must first be trained using models and datasets; that cost is part of the method.

17. **The Deep Multi-FBSDE Method: A Robust Deep Learning Method for Coupled FBSDEs.** Kristoffer Andersson, Adam Andersson, Cornelis W. Oosterlee. Journal of Scientific Computing 106, article 77, published 2026-02-09. https://doi.org/10.1007/s10915-026-03202-1 ; author-university record https://research-portal.uu.nl/en/publications/the-deep-multi-fbsde-method-a-robust-deep-learning-method-for-cou/
   - Uses a family of equivalent FBSDEs in two approximation phases to improve convergence where the ordinary deep method fails. The common PDE and initial value are part of the specified problem.
   - Relevant as a numerical-solver design, not a proof that unknown neural coefficients follow uniquely from endpoint observations or that a backward equation is automatically easy to solve.

18. **On MAP Estimates and Source Conditions for Drift Identification in SDEs.** Daniel Tenbrinck, Nikolas Uesseler, Philipp Wacker, Benedikt Wirth. Proceedings in Applied Mathematics and Mechanics 26(2), e70135; published 2026-04-24. https://doi.org/10.1002/pamm.70135
   - Estimates drift from multiple particles observed at multiple times, with a Bayesian regularizer and conditions on the nonlinear observation operator. The paper distinguishes its proved weaker cone condition from stronger conditions needed for the reviewed convergence-rate result.
   - Supports explicit observation, prior and stability requirements for coefficient inference. It is not an endpoint-only identification result.

19. **Weight-Space Programming as Compilation.** Ahmed Bahloul. alphaXiv author manuscript, page observed as submitted 2026-12-29, v4, DOI 10.83249/rn5j-qw67. https://www.alphaxiv.org/abs/2612.weight-space-programming-compilation
   - The separately pinned [source audit](wsp_compilation_source_audit.md) checks compilation, splicing and input-domain contracts, with one actually executed threshold counterexample. Known-program-to-weight compilation does not identify arbitrary unknown weights from endpoint samples.

20. **Tracr: Compiled Transformers as a Laboratory for Interpretability.** David Lindner, János Kramár, Sebastian Farquhar, Matthew Rahtz, Thomas McGrath, Vladimir Mikulik. NeurIPS 2023, 37876–37899. https://proceedings.neurips.cc/paper_files/paper/2023/hash/771155abaae744e08576f1f3b4b7ac0d-Abstract-Conference.html ; official code: https://github.com/google-deepmind/tracr
    - Compiles human-readable RASP programs into decoder-only Transformer weights with known computation. This is established evidence that explicit program structure can construct neural weights without first fitting those weights to data.
    - Relevant to HIA as a language for executable update programs and typed computation contracts. Tracr does not establish that any assembly language automatically recovers unknown pretrained weights, or that HIA has already implemented the needed compiler/backend.

## Research implication for the current task

The strongest new empirical extension beyond a frozen output-head inverse is a **joint representation/readout weight program**, with a coordinate-aware merge contract and full forward retention gates. The SCAN reproduction isolates that mechanism; it does not establish HCSN foundation-model scaling. PFT/FBSDE can organize structured inverse design and select among feasible edits, provided the base dynamics, admissible edit field, observations, objective, and regularization are explicit. Distributed sufficient statistics are exact only while those objects remain shared and fixed; after a representation change, recomputation or an exact coordinate transformation is needed.
