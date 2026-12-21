# 直接 NLL 候选的独立 next64 实际验收准备

当前尚未执行 runner、未对新文本分词、未读取新 token 标签／特征／logits，也未调用模型。原始文本字节已由 root 从固定 Git blob 复制并核对 SHA；preflight 会再次读取原始字节做哈希检查。

## 固定问题与数据角色

旧 `fresh64` 已暴露，并允许用于直接 NLL 拟合和诊断，不再充当未见验收。新 `next64` 使用同一 Tiny Shakespeare Git blob 的字节区间 `[65536,131072)`，该 65,536 字节片段独立分词。固定 64 个 token 起点为 `160*i`，`i=0,...,63`，每个 context 长 128，标签为起点后第 128 个 token。

若 token 不足 10,209 个，出现内部重复，或任一新 128-token context 与旧 122 行加已暴露 64 行中的任一行完全相同，则保留失败并终止，不替换窗口、来源或 tokenizer。比较不因标签不同而放宽。

固定两臂依次为 `direct_nll` 和旧 `design951`；前者是预先指定 primary。源代码、数值候选、原父身份、缓存验收回执、阈值和次序必须先封存。旧比较臂须与上一轮归档逐字节一致。新面板不能用于拟合、选臂、选超参数或重试。

完整 33 步概率仍为原 0.95 门；保护、旧 96 行 NLL 与旧风险门全部保持原值。暴露面板的平均 ΔNLL 门保留为 0.01，作为拟合后实际复核；新面板另有相同数值的平均 ΔNLL 门。没有新增新面板二次风险门。两个面板的实际／有效风险仅作报告。

## 代码复用与执行

`run_actual.py` 和 `preparation.py` 是新的协议／流程代码。完整词表统计、F32 安装、实际观测、全部 77 个父 tensor 与 metadata 恢复，复用上一轮 SHA 固定的 `fresh64/evidence.py`、`runtime.py` 和 `admission.py`，原文件不修改。新流程多观测一个 next64 面板，并重新匹配已暴露父统计。

`SEALED_MANIFEST.template.json` 是不可执行模板。候选和对应缓存回执完成后，root 才可据实填写并形成 `SEALED_MANIFEST.json`。入口要求外部给定密封文件 SHA，拒绝未封存状态。模型目录只通过 CLI 提供，公开源码不含私有模型路径。

```bash
python -B run_actual.py --mode preflight \
  --manifest SEALED_MANIFEST.json \
  --expected-manifest-sha256 <sealed-manifest-sha256> \
  --model <private-local-checkpoint>
```

preflight 校验源文件、原始数据／候选字节、模型文件及软件版本，不分词、不调用模型。执行须显式使用 `--mode execute --output <new-directory>`；输出目录必须尚不存在。外层运行器仍需落实原固定 CPU／内存／墙钟限制。当前没有发起执行。

每臂执行一次 `F64(parent_F32)+ideal_F64` 后的一次 F32 舍入，完整回读 head，包括冻结行。观测 teacher、greedy、保护、calibration64、transfer32、暴露 fresh64 和新 next64。任一失败保留原结果；每臂及外层 finally 都恢复完整父状态。执行完成与 primary 科学通过分别报告。

## 全词表与公开证据

实际 NLL、父到候选的 forward KL、top1 由完整 50,304 词表 logits 计算。冻结词表内的真标签仍保留原 token ID 和真标签 logit，不用冻结桶冒充。top1 平局使用原词表最小 token ID。

当非可写 logits 全部逐字一致时，按原规则保存可写列与父冻结统计；否则保存完整实际 logits，并记录冻结列门失败。归档保留各面板特征、数组身份、实际与有效更新、安装前后行、逐行指标和风险。

公开白名单仅含 `PUBLIC_RESULTS.json`、`NEXT64_INPUTS.npz`、`PARENT_STATISTICS.npz`、失败时可能出现的 `PARTIAL_PARENT.npz`，以及两臂各自的 `ACTUAL_EVIDENCE.npz`。公开 manifest 绑定字节数与 SHA，私有路径投影不删除失败或修改指标。

模型调用、prompts、tokens、阶段墙钟／CPU 时间、最大 RSS、输出字节和完整性检查按原语义记录。字节统计是文件／数组规模，不是实测网络流量；验收不构成训练速度实验。

## 准备状态

源码可供静态审阅。缓存结果必须提供唯一 `actual_admission` 对象：`all_cached_joint_gates_passed=true`、原父统计 SHA、`next64_tokenization_or_evaluation_used=false`，以及精确 `update_array={shape:[128,28], dtype:"float64", sha256:...}`。这份数组身份必须同时匹配密封 manifest 和实际 NPZ 的 `direct_nll_update`，不能仅指定某个布尔 true 字段。最终产物接口对齐后才能冻结。

仅做必要的合成全词表／冻结标签与同候选绑定检查，不访问新面板 token 或模型。
