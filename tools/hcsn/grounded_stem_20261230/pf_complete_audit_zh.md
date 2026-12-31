# 主线四段增量与实质复查

从上轮 [pf_shift](pf_shift_audit_zh.md) 的 b342ce4c 到本轮最后一次固定的 [df3f5810](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/df3f58100c20be2fb38b35b4ebab4eda7898fa8b)，终点提交时间 2026-12-31 05:30:39 UTC。按 GitHub compare 依次切四段，每段均低于 300 路径，behind 均为 0。累计前进 87 个提交，分段共 385 个路径记录，按路径去重 380 个。时间是提交元数据，不代表本轮执行时长。

| 段 | 终点 SHA | 前进 | 新增 | 修改 | 路径 |
|---|---|---:|---:|---:|---:|
| 1 | [bafa02fe2e03a9f06bd3a73589919dfa7891094e](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b342ce4c1e2c0ec5611b2cbdd70e3f44d4b55f4c...bafa02fe2e03a9f06bd3a73589919dfa7891094e) | 15 | 40 | 5 | 45 |
| 2 | [70f93f43c4935dae9f8cd9477c18f974f9a02642](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/bafa02fe2e03a9f06bd3a73589919dfa7891094e...70f93f43c4935dae9f8cd9477c18f974f9a02642) | 60 | 291 | 5 | 296 |
| 3 | [10899ee0fc80165b89f150c646f132eaf5ab989b](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/70f93f43c4935dae9f8cd9477c18f974f9a02642...10899ee0fc80165b89f150c646f132eaf5ab989b) | 1 | 3 | 1 | 4 |
| 4 | [df3f58100c20be2fb38b35b4ebab4eda7898fa8b](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/10899ee0fc80165b89f150c646f132eaf5ab989b...df3f58100c20be2fb38b35b4ebab4eda7898fa8b) | 11 | 40 | 0 | 40 |

[逐段清单](pf_complete_delta.tsv) 保存 tools/hcsn 和 tools/parameter_field 下全部 65 条增量记录，去重分别有 51、9 个路径。其余为 research/ndu_portfolio_continuation_20261229 下的 320 个路径。全部路径均纳入计数，正文重点复核 PFT 与时钟模型，不声称运行过所有新增源码。这里是分段路径并集，不能还原两头之间引入又删除的未见中间文件。

复核每段完整清单时，将每条 GitHub 文件记录写成 status、制表符、filename、LF，按整行 Unicode 码元顺序升序，拼接并对 UTF-8 内容取 SHA-256。四段顺序如下。

```text
1  403a3b17bf483ada3e66eb1cb0a4ba7ae089a141b39652b328a0e58fcb7b72f3
2  2d25b55b75736930d874cac71c099b1c72e2939608b514f8c74fd02ad01d9ed6
3  e6903ee83202d1751332dca91ad14d1fb142afc90525e8a2123d91ef784a7147
4  42e1f5820d6998aed6964703ba4e87f7c42a54b6511743a04108011377f4ddc7
```

## PFT 变化及独立检查

- 第一段 [a8ff1d4e](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a8ff1d4e0d0ed78c5f5dbdfa38710ce7dd373ae7) 修正单行间隔修改的实存 F64 范数门。第二段继续检查实际差分再乘保护基，避免分别求两个大分数后相减引入抵消。目标方案仍需再次核对存储精度及消费者。
- 第二段引入 [completion_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10899ee0fc80165b89f150c646f132eaf5ab989b/tools/parameter_field/completion_readout.py)。先逐行投影目标分数，再对保护空间正交补求 SVD 插值。原坐标尺度下还有分辨阈值。该构造需可分辨的满行秩，不能解决本轮第八步起的同间隔等式。实际联合不等式可行性由 [新证书](pf_complete_zh.md) 单独验证。
- 第三段 [metric_margin_readout.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/10899ee0fc80165b89f150c646f132eaf5ab989b/tools/parameter_field/metric_margin_readout.py) 的单查询软保护取 A=RᵀR+λI。只有代数教师为同父输出，目标才可只保留特征汇总。实现增广 QR 与尺度平衡，极端输入可拒绝。原文给出 V1 尺度反例及 V2 控制。本轮用原始隐藏行和精确有理数联合求解多个目标，避开将原函数误当联合求解器。实测出现总漂移下降且旧终止输出退步的反例。
- 该阶段复核了 10899ee0 固定版本两份 NPZ、时钟模型、Stem 和原轨迹的 SHA-256，均与旧版一致。使用的 7 件输入见 [结果](pf_complete.json) 的 pinned。末段未修改这些输入。

## 同期 HCSN 证据边界

以下结论来自仓库现有报告与归档摘要，未重新运行原科学面板。链接均固定到第 4 段末。

- [task_edit_20261230_r2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/task_edit_20261230_r2/RESULTS_ZH.md) 在该窗口公布正式失败。两个固定核的快慢 boundary、ready 差及全部奇三次项提供 24 特征，与同维 EWMA 对照。HCSN 和 EWMA 各四个带保护权重的二次求解均在校准未准入，两者选回 prior。HCSN p0 静态 +21.875 个百分点、单翻转 −84.375 个百分点。p16 静态 +4.6875、单翻转 −3.125，仍不满足 +5、−2 的门。主模型没有新增可消费读出。记录中 unknown Bayes 六场景均满足相同有限判据，但使用额外过程先验及信念状态。原机制检查和报告的 351,874 次调用不等于新方法通过。旧测试已揭晓，后续策略须另设独立协议。
- [feature_window_inverse_20261230_r2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/feature_window_inverse_20261230_r2/README_ZH.md) 对七固定观察和缩放半径 10⁻¹⁰ 的盒子得局部逆界 140000，不能推出大范围含噪识别。[中心化后续](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/feature_centered_inverse_20261230_r2/PROTOCOL_ZH.md) 冻结了二阶区间收紧方案，本窗口未计为已通过结果。
- [hia_gaussian_20261230_r2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/hia_gaussian_20261230_r2/README_ZH.md) 报告 CDF、导数对原生程序各 2,084 个输入的逐位比较及各 846 次高精度比较。范围为有限值 |x|≤8。原生数值原语和隔离 R11 组合的资格并未覆盖完整求解器、训练或编辑运行时。
- [phase_orbit_20261230_r2](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/df3f58100c20be2fb38b35b4ebab4eda7898fa8b/tools/hcsn/phase_orbit_20261230_r2/FIRST_BASE_RESULTS_ZH.md) 首次完整四状态积分 6 次，周期约 21.20577305，残差约 7.34×10⁻¹¹，未在该次执行做参数差分。局部数值结果不证明全域吸引或稳定控制。
