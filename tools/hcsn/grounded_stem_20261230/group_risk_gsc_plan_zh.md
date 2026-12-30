# 新语音来源的冻结检验

**先发布后获取记录。** 采用 Pete Warden 的 [Speech Commands](https://arxiv.org/abs/1804.03209)，Google 发布的 [HF 固定版本](https://huggingface.co/datasets/google/speech_commands/tree/a751309c0fd613e8a5d30d77900f30e8b42bc2da)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。只读 v0.02 的 [validation 全分片](https://huggingface.co/datasets/google/speech_commands/resolve/a751309c0fd613e8a5d30d77900f30e8b42bc2da/v0.02/validation-00000-of-00001.parquet)。按数据卡和 HTTP 元数据，9,982 行，291,783,181 字节，SHA256 为 `06683ef0761319a415ee516939c64b9b7a20be0b6bb17ce8d2b6e36abe373a46`。本轮在冻结前只查阅元数据和文档。本支线没有用过此来源，不能保证仓库全部历史或基础语言模型预训练未涉及它。来源标识无法跨语料验证为不同自然人，不尝试识别或比对个人。此组是新语料、旧图像的检验。

## 隔离与读出

- 仅将分片音频列的字节交给预测进程，屏蔽路径、录音分组、录次和真值。16 kHz 单声道 PCM16 经 Kaiser 参数 5 的多相滤波二分频至 8 kHz。原始读出对过短、过长、完全静音或非有限信号的拒绝保持有效。任何行都保留在相应分母。若分片编码与文档约定不符则报告，不按结果删改样本。
- 所有录音先用 [margin_cell](margin_cell.py) 同样的声学处理、整数间隔、投票和拒绝条件。事先设置的十个双输入规则固定，同一输入只产生确定性的数字提议或拒绝。主规则为 main，high 与 strict 是旧组出现过零冲突的重点复核，其余均如实报告。预测全部记录后生成私有封存号，评分时先核对，再读 label、speaker_id。标签 10 至 19 依次映射 0 至 9，其余标签统一为不能触发写字的无关输入。不得用测试结果调参。
- 分别与原 [USPS](margin_dev_results.json) 2,007 项、[UCI](margin_transfer_results.json) 3,823 项对应的冻结视觉混淆矩阵做全交叉。每个数字录音同类任务分母为图像中该真值的全部数量，冲突分母为其他全部图像数；非数字录音必须对全部图像拒绝。只要输入两端提议相同且为合法数字，便算交付。该选择与原 HIA 相等门控逐状态等价，复用原已验证书写输出对十个数字的恒等读回，不重新生成媒体或操作设备。两侧不同主体，无真实同步。
- 主要判定要求两张图像表分别具有正的同类正确交付数，且同类写错、冲突放行、无关声音放行全为零。另报只看数字输入时的条件及是否覆盖十类。条件正确率和低覆盖都不替代零事故要求。

## 实体块

仅在数字输入子集中使用上游 speaker_id 作为统计分组，先核查非空。每人次数可能不同，不按相同次数或包含全部十类假设。主结果保持全量录音及对应图像交叉的暴露计数。另按人等权报告有交付组数、误放组数、组内同类覆盖再取均值，以及先等概率选人、再在其数字录音中均匀选一条、最后在图像库等概率选图时的交付后错误比例。若第 g 组有 $m_g$ 条数字录音，则用于后者的分子和分母为各组交付错误数、交付数分别除以 $m_g$ 后求和。每人归一化交付数上界为固定图像面板中任一输出数字的最大支持数。[原分组推导](group_risk_zh.md)的单侧 95% 及两图像面板、十规则、四指标同时控制共 80 项的风险界均保留，仅在独立同分布组、固定规则和参考图像条件下有概率解释；无交付不估计条件风险。非数字仅作完整暴露统计，不据不完整的分组元数据推断其人群风险。

## 复核

只保留本地私有分片和临时逐条预测，发布匿名汇总。用预案所指的原始分片置于 SHARD，按上次路径设置 D 和 VM。取 predict 打印的 SEAL，评分后运行单测。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONPATH="$PWD:$D:$VM"
python3 -B "$D/group_risk_gsc.py" predict "$SHARD" "$PRIVATE"
python3 -B "$D/group_risk_gsc.py" score "$SHARD" "$PRIVATE" --seal "$SEAL"
python3 -B "$D/group_risk_gsc_test.py" -v
```
