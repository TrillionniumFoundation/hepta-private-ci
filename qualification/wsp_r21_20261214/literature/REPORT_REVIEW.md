# REPORT_ZH 第 3、6 节独立核对

本批次只读取报告、R19/R20 已公布结果和公开一手文献，没有重新训练或打开新的 selection/final。主报告由 root 修改；以下记录修正依据。

## 第 3 节

- [Sparks 作者原文](https://rikiyat.github.io/blog/weight-space-programming/) 支持 0.016% 和 MATH-500 7.9%→48.1%；达到 48.1% 的是 **50 次前向**预算，原件与编辑件采用相同采样设置。Gemma 270M 的小幅变化由作者说未确立改善。建议在表内直接标明 50 次前向。
- [WeightCode v2](https://arxiv.org/html/2611.25476v2) 支持 SCAN 99.8%；程序读取现有权重与任务知识构造编辑，程序迁移与固定差分迁移的区别保留正确。
- [Diagnosis 原文](https://arxiv.org/html/2612.14947v1) 支持 146/147；禁改偏置的约 3.6 点对应九个严重欠采样分类器的 balanced accuracy，不能扩大到任意深层模型。
- FWSP、Unseen Tokens、ALTER、Bench the Weights 的现有范围与所引一手来源相符。两种 F1 实验已分开；ALTER 前段梯度 LoRA 没被算成全过程免训练。

最新版本/代码日期及 Theta 的方法分类见 [README](README.md)。没有用搜索抓取时间制造新论文发布日期。

## 第 6 节

1. [R20 PRICE_TRANSFER](../../wsp_r20_20261214/chronology/PRICE_TRANSFER.md) 的五时钟 121 状态无 argmax 变化结论只针对八个改权臂；正温度缩放也保持 argmax，但固定 177 条标签先验在 Y 改变 36/39 个预测。root 已限定改权臂并单列先验。
2. [R19 Neuron](../../wsp_joint_20261214/neuron.md) 每方案有 256 个开关组合，对共同续值开关形成 128 对。按名义逐小时 NDU 下界合计，T 为 0 升/128 降/0 平，T+N 为 4 升/124 降/0 平；不是 128 个独立候选，也不是 R20 新增实验。root 已明确来源和配对语义。
3. 2.73×10⁻¹³ 来自 [R20 双流控制头](../../wsp_r20_20261214/neuron/README.md) 的同目标闭式/梯度对照，不是本轮 October 四维 ridge 的新测量。root 已限定归属。
4. PRICE_TRANSFER 没有给温度臂的完整下游控制回放。建议将“未转化为动作改善”写为“改善 NLL，但没有最高类别改进，也未提供动作或 NDU 改善证据”。一般而言，读取完整 logits 的下游策略可以在 argmax 不变时改变行为。

PRICE 表五行 NLL、pair loss、命中数均与原表逐项相同；2,401 种补全及 keep8 配对差 `[−0.043519,+0.005902]` 也一致。全部 65,536 个共同项子集最高通过 12/72，故“不通过完整集合”成立；这个集合是被多次研究的历史后段，不能作为本轮新开启的时间外测试。
