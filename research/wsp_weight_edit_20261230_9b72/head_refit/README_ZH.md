# G：末层修复负结果的公开投影（v3）

先读 [G_RESULTS_ZH.md](G_RESULTS_ZH.md)。direct在全部16个非TRAIN组合中输给静音与常量；24次写回和恢复、2080批回放已完成，未采用候选。此包仅修订发布范围，不重做科学。

## 私有原件与公共投影

原image_Y/speech_Y向量、原ARM及完整G执行记录留在私有证据，由root另存受授权Library证据ZIP。公开包不包含原Y、image向量、checkpoint、payload、capture、PCM、音频/parquet或管理nonce。逐样本MSE按本次允许范围保留。

[RESULT.public_projection.json](evaluation/RESULT.public_projection.json)保留全部140组汇总、MSE、对比、计数、generation、50+51原身份和原结果SHA，删除8960个speech Y。12个image边际768个Y没有公开替代向量。公共包没有原Y，不能独立重算原F；需取得受授权原件。不得借公开MSE或统计重构未公开终值。

绝对私有路径在JSON中替换为非可执行locator，basename、角色、原文件SHA（原声明中存在时）和原文档SHA映射保留于 [PRIVATE_LOCATORS.public.json](PRIVATE_LOCATORS.public.json)。目录locator没有凭空编造内容SHA。带public_projection文件名及_public_projection字段的文件均非原执行字节；其原协议/源/result SHA仍指原件，发布投影另有SHA，不能冒充冻结科学契约。

科学.py源按原字节保留，允许含部署路径参数字符串；运行它们需要受授权原件。特别是review_head_eval.py的完整独审已在私有原件上完成，其已完成审计结果保留；不要把公共投影当作可通过原SHA门槛的执行输入。旧idempotency key不可重放。

全部140组CSV、20行direct比较、四份完整数值诊断、旧v1/新v2资格和最终推导/独审保留。qualification_v1的类型边界在任何真实求解前修复；真实求解仅用v2。原E标量224批计划未执行；G是独立一次TRAIN求解与一次2080批实际回放。

## 来源与暴露边界

external_preparation包括代码、固定41tap FIR系数、资格、源/成员元数据及准备结果；不含音频数据或transcript。来源：LibriSpeech dummy revision 5be91486e11a2d616f4ec5db8d3fd248585ac07a，https://huggingface.co/datasets/hf-internal-testing/librispeech_asr_dummy 。LibriSpeech由Vassil Panayotov、Guoguo Chen、Daniel Povey、Sanjeev Khudanpur发布，CC BY 4.0，https://www.openslr.org/12 。固定64条同speaker1272，当前checkpoint谱系未见，项目历史核对不完整；不能称无条件pristine总体测试。

## 证据目录

- [全部140行](evaluation/G_QUALITY_140_ROWS.csv)、[direct20行](evaluation/G_DIRECT_COMPARISON_20_ROWS.csv)。
- [已完成的原件独立审计](evaluation/INDEPENDENT_RESULT_REVIEW.public.json)。
- [费用](COST_LEDGER.public.json)、[修订历史](FAILURE_AND_REVISION_HISTORY.public.json)。
- [本次发布范围修正](PUBLICATION_SCOPE_CORRECTION.public.json)、[发布清单](PUBLICATION_MANIFEST.json)。

旧public_release_v2仅本地历史保留，不能作为本次Git发布输入。v3清单对每项公开文件记录原角色、原SHA及公开SHA；被排除私有文件只列原件pin。没有修改冻结科学源/协议/原结果，没有新增前向、梯度或参数选择。
