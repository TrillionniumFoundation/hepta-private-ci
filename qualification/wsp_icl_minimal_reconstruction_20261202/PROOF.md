# Published minimal WSP edit: reconstruction and comparison

The selection criterion was fixed by the root before artifact inspection: minimize model size, then actual changed parameter count, then run identifier. All seven releases use the same 494,032,768-parameter model. The unique minimum is `en_fr_opus_s0`, with 1,788 nonzero stored differences. The selected repository is commit `82a218c340b4ba32b5f224d552100090cd70a69e`. This is a published positive example selected by edit size, not an estimate of all editor runs' success rate.

## What its structure establishes

The actual 23,445-byte delta contains one sparse update to the tied embedding matrix. Its two index rows are 2505 and 5097, with 894 nonzero changes apiece. The model has embedding width 896, so four of the 1,792 possible row entries do not change. The stored bytes were read and checked using bounded ZIP operations and pickle opcode inspection; no pickle program was executed and no model was constructed. The runtime independently reads the pinned artifact with `weights_only=True` and checks the schema and all indices.

The editor's final explanation identifies these rows as the format tokens Input and Output and the donor rows as English and French. Those token identities and the direct-copy discrepancy must be checked against the pinned tokenizer and real model. Stored floating-point subtraction followed by addition is not generally an exact inverse or an exact copy. Therefore the experiment reproduces the released delta-add operation, retains the actual resulting words, measures any difference from direct donor-row copying, and rolls back by assigning the saved original words. It does not restore by subtracting a rounded delta.

Let E be the tied input/output embedding matrix and let E' differ only at these two rows. In exact arithmetic, a prompt containing neither changed token has the same initial embeddings and hence the same transformer hidden states up to the final output projection. The two corresponding output logits can still change because the head is tied to E. Softmax normalization can then change probabilities of every token, and a generated changed token can alter later hidden states. Consequently two-row sparsity alone does not prove general-language preservation. The fixed WikiText corpus and alternative wordings are empirical checks, not a universal guarantee.

For the task prompt, the semantic names encoded by the two donor embeddings can cause the model's existing translation behavior to be selected. This is a concrete example of correcting a task representation in parameter space. It does not establish discovery of an entirely new translation circuit, nor does it imply that an analogous state edit can recover information absent from a Hepta state representation.

## Gradient comparator and fairness

The rank-one comparator is our reconstruction of Appendix A.7, since the official repository contains no baseline training source. It uses five declared layers, three declared learning rates, 120 steps per configuration, and checkpoint selection every ten steps. The source fixes initialization, Adam defaults, padding, teacher-forced target construction, exact tie handling and full-batch behavior because these details are not fully supplied by the paper. Fifteen configurations and 1,800 optimizer steps are accounted for even though only one checkpoint is ultimately evaluated on test.

Only the original sixteen labeled pairs enter the gradient loss. The thirty development items choose the checkpoint. The public 129-item test suite is evaluated only after that choice is sealed. The released editor's explanation reports additional self-generated task checks. Thus the two methods do not have demonstrably equal information budgets. Applying a precomputed delta is also not the editor's construction cost: its reported 40 forward passes, 45 turns and historical API time are reported separately from replay. No editor API is invoked in this reconstruction.

The comparator has 5,760 trainable factors, while the sparse released patch changes 1,788 stored words. Its actual stored matrix difference may be dense and may not have exact rank one after F32 rounding. Equal edit norm, equal changed-word count and equal search compute are not claimed.

## Evaluation and inference

The primary scorer is the published `normalize`/`is_correct`, which allows an accepted answer followed by a space-delimited suffix. A second strict-equality score discloses any effect of this convention. The currently released selected example has no such discrepancy: published outputs yield 0/129 for base, 108/129 for the delta and 111/129 for the first ICL example order under both scorers. These are artifact-only recomputations and are not a new model replication.

All four prompt wordings are frozen, and all output strings and token identifiers are retained. Three paired comparisons on the original wording use exact two-sided McNemar with Holm correction at 0.05. These statistics describe reconstruction on an already disclosed finite suite; no fresh-population or unseen-holdout claim follows from them. The alternative wordings, per-token losses, actual parameter changes, inverse word checks and all costs are reported whether favorable or unfavorable.

The task's terminal status is complete only when all fifteen training configurations, all fixed endpoint evaluations, both inverse checks and the evidence package complete. Failed or unfinished work remains explicit. There is no retry with a different dtype, seed, layer grid, model version or backend after examining outcomes.

## Primary sources

- Paper v2: https://arxiv.org/html/2611.26841v2, especially A.7, C, G and I.
- Fixed official repository: https://github.com/y3nk0/weight-space-programming-study/tree/82a218c340b4ba32b5f224d552100090cd70a69e.
- Model weights: https://huggingface.co/Qwen/Qwen2.5-0.5B/blob/060db6499f32faf8b98477b0a26969ef7d8b9987/model.safetensors.
- WikiText source revision: https://huggingface.co/datasets/Salesforce/wikitext/commit/b08601e04326c79dfdd32d625aee71d232d685c3.

## Stored-state and implementation closure

The final driver hashes every unique named parameter and every registered buffer, verifies the tied input/output embedding identity, and repeats that complete inventory after each arm is restored. Both patch archives are read back from disk with exact member, shape, dtype and stored-word checks. Merging the selected rank-one factors into a stored F32 matrix must preserve its selected development and training counts using the already scheduled evaluations. A failure does not trigger a new selection. Test outputs under the original prompt and the sixteen training examples have distinct files and phase identities. The original execution-contract bytes and executed source bytes are retained, and all input assets are rehashed after science.

All CPU, wall, requested/completed call and CUDA-memory accounting includes failed work that reaches the driver. Active GPU compute time is not inferred from wall time. The official NvidiaTeslaT4 shape reserves two T4 devices; the scientific driver uses only cuda:0 while the entire provider reservation remains a cost. The fixed 15,000,000,000-byte memory threshold is below a T4 device with 15,360 MiB usable capacity. The original Torch installation is retained and must be at least version 2.2; exact runtime metadata is captured before construction.
