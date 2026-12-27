# 主干复核和新增的远端版本

重新扫描 [03d4c780 主干](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/03d4c78009b7bf05cb228671362ca09264eb29a2) 的 12,531 个文件项与 175,504,699 字节，重跑 [v7 对象审计](../../v7/audit/snapshot.py) 和 38 个相关版本的对比，两个 JSON 与此前内容一致。主干、研究分支和实验机的边界见[原审计](../../v7/AUDIT.zh-CN.md)。

在此次增量快照中，远端分支引用由 7,234 个变为 7,244 个。与第一次原始列表按「提交、引用名」两项比较，多出 15 对，其中 1 对为本研究分支。对其余 14 对按固定提交读取完整树，逐路径核对文件模式及对象标识，见[输入](recent.tsv)和[结果](delta.json)。这里的差异基准是同一个主干快照，包含分叉以来的其他变化。分支是动态的，数量不代表独立功能数。未对七千余个分支的每行历史源码进行人工检查。

## 对当前方案有影响的变化

- [3dd674a5 的生成证据适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3dd674a572758acc9d41d95f1bfa4612708db95b/codex-rs/hepta-ndu/src/generation_rollout.rs)把目标、来源与模型摘要绑定后，按完成的联合轨迹把控制器耗时和实际生成耗时合计一次，建模工作量另记。它适合作为多头交付的离线评价入口，仍需宿主实际执行、计时并保证观测来源。此树相对主干有 10,094 项差异，未整树移植。
- [8f83c7ce 的只读日志](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f83c7ce30e775f4f859e5617bb89f6f4fe51719/codex-rs/hepta-neuron/src/cell_journal_readback.rs)为已确认头提供只读回放。可以用作比对已交付历史的接口。当前 [Rust 实验](../runtime/README.md)采用自己的单写者日志，尚未对接这一 Cell 接口。
- [8608d833 的 HCSN](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8608d8335f3d79d5c013633221ed0c44ffebd845/experiments/hcsn_rollover_flow/README.md)以边界距离和恢复状态构造可传播的连续编码，可作为候选前向初值和动态特征。其[音视频分类比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8608d8335f3d79d5c013633221ed0c44ffebd845/experiments/hcsn_rollover_flow/adaptive/README.md)中类别散度写入优于随机方向，仍落后于标准化统计岭回归。该分类任务不能替代这里的四头生成试验。这里接回的是[历史 V5 随机首达核](../kernel/README.zh-CN.md)，两者的事件与重置合同不同。
- [ea398a60 的组合泛化实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ea398a60dad15c9cefac59d9d0e40d2b72d2f38b/qualification/decentralized-cell-learning-r13-20261212/compose/README.zh-CN.md)显示，记住相邻操作可使未见程序的成绩显得较高。相应地，多模态评价需要按人、影片或语义切开，并比较同一人内的错配和错位。这里只借用了验证思路，未把模拟工具轨迹混入生成数据。

`python -B delta.py` 只读取 `recent.tsv` 中提交的本地对象和固定主干，在标准输出重建表格。路径变化的聚合摘要按路径有序，纳入完整两侧文件模式和 blob 身份。没有变更这些远端分支。

## 第二次增量复核

本轮后续枚举为 7,198 个远端分支引用。相对原始 7,234 对，除上一次已查的 14 对和本研究分支外，又有[四对](later.tsv)，见[逐树结果](later.json)，用 `python -B delta.py --later` 复算。[新主干 98a3f57d](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a) 和 03d4c780 的根树都为 `dfe7380266d0f13952089dae1e4d29013a06a095`，故原逐文件核验也覆盖这次合并后的主干。

与首次查到的 3dd674a5 比较，2bd8b11a 在两个核心 crate 内增加了[离线评分命令](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2bd8b11a1525e3cbcb97aef1cae7988204835a95/codex-rs/hepta-ndu/src/bin/ndu-generation-rollout.rs)、清单项和命令测试。其结果明确区分策略评分和观测核实。9b20d18a 的神经元实现与主干仍有较大差异，NDU 源目录无改动。33e89be1 的[续值对照](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/33e89be1a921a350d336634c3ab38904355d2500/qualification/wsp_gauge_replay_20261212/policy_compare/README.zh-CN.md)用相同读出比较解析解和梯度训练。其决策一致而留出效用都下降。这提醒我们分别验证数值优化和下游表现。该交易研究不计入四路生成成绩。
