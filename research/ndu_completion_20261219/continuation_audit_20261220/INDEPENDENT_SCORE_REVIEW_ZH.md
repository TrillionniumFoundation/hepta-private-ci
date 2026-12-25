# 冻结评分的独立复核：恢复后新运行

本地重连丢失了先前未发布脚本和结果。当前 [independent_score_review.py](independent_score_review.py) 是重新编写的独立实现，并已从 workspace 保留的三个原始归档重新读取原件，产生新的 [INDEPENDENT_SCORE_REVIEW.json](INDEPENDENT_SCORE_REVIEW.json)。不声称与已丢失字节相同，不导入项目 scorer / actor，不重新训练、选策略或调用模型，不输出 reference / prediction 文本。

这不是全项目首次评分。adaptive 分支的 `online_scoring_followup_20261219` 已在 ET 2026-12-19 23:00 完成同一旧 online 批次评分；本轮是恢复后独立再现。

## 独立计算覆盖

完整矩阵编辑距离与精确有理数复核全部逐样本指标；mpmath 110 位直接负对数平均指数复核 CE，不调用项目的 80 位 Decimal 锚点公式。在线成本从 128 个原始调用重建，并核对 96 个 policy run 的动作、输出身份、token 序列与成本。离线成本来自冻结 trace，未重做离线物理调用账本准入。

| 对象 | 策略 | 逐样本完整质量向量 | 分组汇总 | CE |
| --- | ---: | ---: | ---: | ---: |
| 实际 online | 3 | 96 | 15 | 45 |
| 冻结 offline prefix replay | 23 | 736 | 115 | 345 |

全部一致。CE 相对 18 位显示值的最大绝对差为 `4.96856213673876684632972535293e-19`，在舍入误差内；不是严格外包区间证明。

## 实质结论

NDU 与 always-initial 的 32 个样本在初始原始文本、token 序列、最终文本、完整质量向量和输出 token 成本上逐项相同；均为 32 次调用、261 output tokens、零 refinement。always-refine 为 64 次调用、513 tokens，最终文本仅 29 / 32 与 initial 相同，但全部 32 个质量向量仍一致。三个策略均为 0 / 32 整句正确、缺字准确率 0、已知字符准确率 1。

| 策略 | CE：费用率 0 | CE：1 / 256 | CE：1 / 64 |
| --- | ---: | ---: | ---: |
| always-initial / NDU | 0.577527113555138672 | 0.545571780058600473 | 0.448556107006981875 |
| always-refine | 0.577527113555138672 | 0.514545576196921452 | 0.320871342415228462 |

离线 **11 个 known-projected 家族都逐样本 32 / 32 完整质量向量等于 input-copy**，并非根据相同均值推断；但文本仅 21 / 32 或 22 / 32 与 copy 相同。每个家族在每例都多用正数调用和输出 token。对该固定有限样本、这些指标及正输出-token 费用，零调用 copy 的逐例净回报严格更高，经验 entropic CE 也更高；费用为零时相等。

这些结论仅描述旧冻结输出集合。后续 constrained v2 / guided v3 已产生不同的真实输出与正缺字恢复率，应共同阅读 [跨分支审计](CROSS_BRANCH_AUDIT_ZH.md)。当前 32 个标签早已被读取，不能再次作为新方法的独立封存测试。墙钟差无受控速度优势结论。

## 复现

```sh
python3 research/ndu_completion_20261219/continuation_audit_20261220/independent_score_review.py \
  --archives /workspace/scratch/42f4deba94c4/ndu_inputs \
  --scores research/ndu_completion_20261219/sealed_evaluation_20261220/results \
  --out /tmp/independent-score-review-new.json
```

输出路径必须不存在。脚本依赖 Python 3 与 mpmath；结果绑定全部实际读取原件、评分文件和当前脚本的 bytes / SHA-256。保留的三个原始 archive 是输入，不被提取覆盖或改写。
