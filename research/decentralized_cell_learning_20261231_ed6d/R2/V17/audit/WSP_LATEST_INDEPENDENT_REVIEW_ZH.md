# WSP evidence-boundary review

Observed: 2027-01-01 08:07:30 UTC. This is a read-only literature check, with zero training, model calls, experiment reruns, or verification of unpublished author code.

## Conclusion for the Hepta audit

The current papers support useful, task-specific weight programs. They do not establish that direct editing generally replaces backpropagation, that costs disappear, or that arbitrary pretrained models can be combined by copying updates. Two concrete qualifications must remain in any summary: the Systematic Study uses the official CIFAR-10 test set to select its BP checkpoints; WeightCode explicitly excludes its finite-difference exploratory sessions from its main protocol claims.

## 1. Systematic Study: selection and availability

In the fixed [arXiv v1](https://arxiv.org/html/2612.48142v1), Appendix D.1 states that CIFAR-10 BP checkpoint selection uses official-test accuracy across epochs. D.2 selects the written CNN/ViT on separate feedback/validation images before official-test scoring. Appendix C.3 also uses test accuracy for its CIFAR performance-match diagnostic. These are different selection rules. WikiText-103 instead selects the BP model on validation perplexity before test evaluation; the CIFAR criticism should not be generalized to that pipeline. The stated limitations include one writer and one run per condition. The [author repository](https://github.com/Jiawen-Dai/Systematic-Study-WSP) currently exposes a README saying code is forthcoming, so this review is paper-level, not an independent implementation audit.

**Interpretation.** For a fixed collection of checkpoints, selecting the maximum noisy test score makes that same score unsuitable as an unbiased estimate of the selected model's future performance. Under unbiased per-checkpoint estimates,
\[
\mathbb E[\max_t\widehat A_t]\geq\max_t A_t\geq\mathbb E[A_{\hat t}].
\]
This explains the direction of the selection concern, not its magnitude in this experiment. It neither proves that WSP would win under corrected selection nor licenses subtracting an invented correction. A defensible statement is that the paper reports BP ahead in its evaluated settings, while its exact CIFAR gap is not a symmetric, untouched-test comparison. Its train-loss matches and token ratios must also retain their actual definitions; tokens, image patches, GPU time, and full program-construction cost are different units.

## 2. WeightCode: main protocol versus exploratory evidence

The [fixed paper v2](https://arxiv.org/pdf/2611.25476v2), §§A.1/A.11, separates three exploratory sessions: the ViT-Lite noise-formula session and ResNet-20 stream rounds 1 and 3. They use finite differences of label-free output quantities. The automatic check focused on label-scored losses and missed those operations; manual review identified them. The authors exclude these sessions from their main protocol claims. Later stream states depend on those edits. The stream also used a wall-clock-limited first-round sweep, so its downstream results depend on the recorded execution, rather than an unqualified claim of identical replay under arbitrary load.

**Interpretation.** “No labels in a local numerical derivative” does not make that derivative disappear. A finite-difference estimate remains objective-dependent numerical sensitivity computation. Equally, finding these excluded exploratory cases does not invalidate the distinct in-protocol results. The honest boundary is per experiment and program. Our ridge, constrained-QP and EM studies are separate methods; WeightCode's exclusion of label-target solvers does not make such methods illegitimate, but prevents relabeling them as reproductions of its narrower protocol.

## 3. Current repository identity

The old [Gen-Verse/WeightCode URL](https://github.com/Gen-Verse/WeightCode) currently redirects to [Weight-Intelligence](https://github.com/Gen-Verse/Weight-Intelligence). Its README locates the original project on the WeightCode branch and separately describes ModelCode/BioCode. New main-branch claims must not be silently attributed to the frozen WeightCode paper or counted as independently replicated evidence. No such new experiments were executed or audited here.

## 4. Practical comparison contract

For a useful Hepta comparison, freeze the objective, pretrained starting point, editable parameter family, train/selection/test ownership, quantization and retention rule before fitting. Preserve all attempts. Charge program synthesis, forward/activation collection, statistics or solver work, validation, serialization and recovery. Shared pretraining may be accounted for consistently or amortized; it cannot be charged asymmetrically.

A positive task result should be attached to its exact stored weights and actual consumer. The ability to write a parameter is distinct from authorization to adopt it, stable operation of a composed circuit, and measured user utility. Neither paper settles those Hepta owner, data-provenance or distributed-system questions.

## Sources actually read

- Systematic Study, arXiv:2612.48142v1: abstract; relevant §§3.2–3.5; Appendix C.2/C.3, D.1/D.2 and E.4/E.5 passages. Author repository landing page.
- WeightCode, arXiv:2611.25476v2: abstract/method boundary and §§A.1/A.11, including the relevant stream qualification. Current official repository landing page.
- Search mirrors were used only for discovery, not as evidence. The initial v1 HTML URL for WeightCode was unavailable; the official PDF identifies itself as v2. The explicit v2 link above is the version to preserve.
- No full repository clone, original training-code execution, or experiment reproduction. No claim of comprehensive audit of all supplementary programs.

## Suggested Chinese wording

“近期工作已证明特定任务可以通过可执行程序直接改权重获得收益，但尚未证明全面替代BP。Systematic Study的CIFAR BP基线利用官方测试集选checkpoint，因此其精确差值不是对称的未参与选择测试比较；WeightCode的A.11有限差分探索被作者明确排除在主协议证据之外，不能混入主结论。两项边界均不自动推翻各自其他实验，也不提供Hepta真实采用、跨Cell稳定性或PoUW净收益的证明。”
