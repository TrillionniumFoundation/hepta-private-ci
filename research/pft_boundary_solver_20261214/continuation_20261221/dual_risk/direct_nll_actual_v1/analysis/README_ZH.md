# next64 实际结果的独立只读复核器

当前仅准备源码；尚未读取本轮实际结果、执行验收或调用模型。复核器使用 NumPy 和标准库，按 SHA 复用旧 `fresh64/verify_actual_results.py` 中的纯数学函数，没有导入执行入口、runtime、evidence、tokenizer 或优化器。

## 覆盖范围

固定两臂为 direct_nll primary 与旧 design951。逐臂核对 teacher33、protection16、calibration64、transfer32、已暴露 fresh64 和新 next64 的完整词表 NLL、父到候选 KL、原 token ID top1、原路径门及 greedy EOS。冻结词表真实标签保留其 label logit；不会用冻结桶充当标签。

复核原坐标能量、一次 F64 加法后 F32 舍入的安装字节、实际读回、有效更新、父统计身份和原候选身份；逐面板重算有效更新的缓存预测与实际 logits 偏差。F64 预测摘要可能因 BLAS 归约次序不同而不同，其逐项数值另行核对，摘要一致性只作为诊断。

旧风险、暴露 fresh64 风险和新 next64 风险均重新计算。只有原 old96 风险门参与原验收，两个后续面板不新增风险门。设计拟合门不会替代这里的原验收门。check 数量由本轮证据生成，不沿用前一轮 1,112 项。

公开 manifest 的外部 SHA、全部字节数与文件 SHA、源 SHA、密封候选、缓存验收回执和同一更新的原始数组 SHA 均绑定。复核 186 条旧 context 与新 64 条的重复情况、固定 token 起点和新标签数组，但不重新分词。输入、源文件和公开文件在复核结束时再次检查 SHA。

父与各候选的调用数、prompts、输入 token 数由固定 33 个 teacher 前缀、16 行 panel batch 和实际 greedy 长度独立推导，再与阶段计数和总计数比较。完整父恢复摘要、阶段完成、资源记录、执行完成与科学通过分别检查。科学门没有比较容差；保存指标的数值一致性比较沿用 `ATOL=5e-12`、`RTOL=2e-12`。

## 待结果完成后的命令

从 `direct_nll_actual_v1/` 目录执行，两个 SHA 必须取自已经独立核验的密封文件和实际公开清单；下面大写文字是待替换值：

```bash
python -B analysis/verify_results.py \
  --manifest SEALED_MANIFEST.json \
  --expected-manifest-sha256 SEALED_MANIFEST_SHA256 \
  --source . \
  --artifacts actual_v1 \
  --expected-public-artifacts-sha256 PUBLIC_ARTIFACTS_SHA256 \
  --output analysis/REVIEW_V1.json
```

输出文件必须尚不存在，并位于不可变实际证据目录之外。退出码 0 表示独立复核检查通过；`primary_scientific_success` 可以仍为 false。所有原失败、不可重算项和限制都会保留，不把优化或模型失败改写成成功。

## 计算边界

父完整 50,304 列 logits 没有归档。紧凑表示等价性仍依赖冻结执行器对完整 F32 数组的重建检查及所存摘要。如果冻结列发生变化而保存完整候选 logits，复核器仍重算实际 NLL、top1、可写列风险，但父摘要不足以重建完整 KL 和最大漂移；报告会标为部分可重算，科学冻结列门失败继续保留。

未变化的候选 hidden 没有重复存储，整父恢复后的进程内存也无法由此重新测量。复核器明确区分原始观测摘要、可独立重算的数组和执行记录；墙钟／CPU／RSS 是执行记录，模型文件字节不重新下载测量。有限 next64 结果不代表总体质量，也不能证明全网络训练或去中心化收益。
