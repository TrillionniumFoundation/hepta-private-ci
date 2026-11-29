# WSP primary-source supplement: writable architecture and Hepta implications

Reviewed on 2026-11-29 UTC. Status: primary-paper and release-documentation review only. No new writer run, ARC evaluation, model fitting, or neural forward was executed for this supplement.

## Primary paper

Hyunjong Ok and Jaeho Lee, “Weight-Space Programming Doesn’t Need Transformers,” arXiv:2611.22055v1, posted 2026-11-17. This is an additional relevant November result; it is not newer than the already-reviewed November 25 FWSP paper.

The November 17 v1 preprint studies hand-written weights and architectures for multiple-choice tasks. Its protocol forbids gradient training and statistical fitting on data. Writers receive ten labeled examples; later generations receive a parent and its validation score. Validation chooses the next parent, while test scoring stays outside the writer sandbox. Free designs tend toward explicit fact memories with fixed readers. The authors report up to 54.4% ARC accuracy and propose an associative-memory architecture with up to 17-fold GPU inference speedup over a similarly sized Transformer. The size and speed comparisons concern their specified written models, not arbitrary trained models or Hepta checkpoints. Most unconstrained designs remain slow: the median among 46 variants is 9.4 times slower than the size-matched Transformer. Their line-removal study measures limited answer interference, not a formal preservation guarantee. Results on raw images and pretrained-model edits restrict claims about learned representations and arbitrary neural repair. These are author results, not new reproductions in this session.

Sources: [versioned paper](https://arxiv.org/html/2611.22055v1), especially Appendix A and inference/limitations sections; [arXiv record](https://arxiv.org/abs/2611.22055).

## What the official release makes reproducible

The official repository provides 56 text-based model releases, including architecture/build files and reduced result records. Selected lineage releases are the best-validation valid replicate per generation. Large edited pretrained checkpoints are excluded. Measurement, analysis and plotting programs are generally absent; BM25 is the stated exception. Therefore a fresh build and evaluation of a released model, a complete replication of the writer search, and replication of all timing plots are distinct tasks. Hardware/backend details also matter for comparing saved numeric results.

Source: [official repository README reviewed 2026-11-29 UTC](https://github.com/effl-lab/Weight-Space-Programming). This supplement does not claim that merely reading the release reproduces its results.

## Implications for Hepta — our engineering inferences

A semantically named analytic basis can make an edit describable. It cannot make an unobserved state observable or certify an arbitrary end-to-end objective. In Hepta, the agent-facing unit should therefore include the exact source graph, tensor coordinate, analytic interpretation, admissible input set, and equations preserved by an edit. A GPT-produced explanation is a hypothesis until a typed compiler, exact identity checks and an independent evaluator support it.

There are three different paths:
1. Write a new explicit feature or rule into a compatible graph. This may require a new profile or architecture; it must not be presented as an allowed modification to the old graph.
2. Solve a constrained edit in an already observable feature span. Our existing finite conditional-rank oracle states when the requested target lies in that span. Its result is an exact conditional statement, not a learned representation.
3. Adjust an existing trained parameter. The actual A3-only Laya edit and GGN stage-4 shrink belong here. Their independent numeric and task gates remain necessary even when a tensor has an understandable name.

The strict no-fitting protocol in this paper is narrower than our entire experimental suite. In particular, the historical GGN proposal uses gradients, and the subsequent finite shrink chooses from development-label feedback. It can demonstrate an inexpensive post-training repair of a frozen proposal without being relabeled as this paper's zero-fitting method.

For a Rust subsystem, naming the analytic primitive is useful only if its actual serialized computation agrees: a merged effective matrix and a sequence of F32 low-rank operations can differ. We therefore preserve the existing exact edit/inverse lifecycle and separately qualify the literal suffix against its pinned original cache and an independent split reference. This is a testable application of writable structure; it does not import the paper's ARC scores or speedups into Hepta.

## Next bounded work and exclusions

The active implementation is the independently reviewed native Laya scorer3 suffix qualifier with true recovered base3 tensors. The fixed candidate, original cache and original parity gate are frozen before any new suffix evaluation. There is no new ARC writer campaign, paid API sweep or repeated encoder training in this supplement.

Still unproven: unrestricted GPT circuit discovery, complete belief/continuation-value representation, calibrated global NDU utility, improved live trading PnL, and equal-quality compute superiority. None follows from an interpretable architecture alone.
