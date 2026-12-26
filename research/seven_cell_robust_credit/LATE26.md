# 12 月 26 日纽约时间 05:18 全仓复核

[前次复核](MORNING.md) · [整棵主干](late26_main.json) · [所有分支](tree_late26.json) · [筛选](late26_sources.json) · [正文](late26_read.json) · [补读](late26_supplement.json) · [同头声明](late26_links.json)

[主干 da9e4800](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/da9e4800954dba524804a4e5ad93ca60c29af66e) 的 20,263 个非目录路径、336,563,867 字节已核对，共 19,308 个不同文件对象、329,990,295 字节。比 [5f995823](MORNING.md) 新增 119 条路径、修改 2 条，均在 WSP 研究目录。变更中解析了 56 个 JSON 与 39 个 Python 文件。Rust 6,970、HIA 29 条路径的数量未变。

全部 5,905 个分支里有 9 个头移动，无新增或删除，涉及 5,901 个提交、5,865 个根、96,348 个目录和 336,211 个不同叶标识。按既定筛选规则读取 137,756 个不同文本对象、2,004,723,380 字节，按别名补读 114 个 Rust 对象、2,040,940 字节。主干与跨头内容有交集。计数按 Git 树、文件字节和声明分别记录，不等同于对每一行或每一项历史结果作人工复核。

## 影响 V8 采用的两项变化

1. [真实参数执行与恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da9e4800954dba524804a4e5ad93ca60c29af66e/research/wsp_continuation_20261225_3b67/native_bias3_owned_roundtrip_context_recovery_v3/public_actual_q1/RESULTS.zh.md)与[完整 Actor 留出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/da9e4800954dba524804a4e5ad93ca60c29af66e/research/wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)对应**同一个 32 字节候选**。[本次比对程序](wsp_payoff.py)核对候选对象、前向返回、恢复记录、回收状态及公开数值。两次原生调用状态均为零，记录称原 32 字节已完全恢复。留出包含 1,024 对新世界、8,192 个条件分布、25,384 次完整前向。六组平均收益都下降。按公开小数重算 6 项经验目标与 6 项同时下界的等式，最大绝对残差不超过 $3.4\times 10^{-17}$。[核对结果](wsp_payoff.json)区分算术核验通过与候选采用失败。未取得原始世界、私有参数和执行目录，本次无法重新生成全部概率质量函数。
2. 两个集成头的原始 Root 入口分别为 [02359cb7](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/02359cb766c6632f0d280cd806887c19c0f288bd/codex-rs/hepta-agentd/src/root_production_learning_inputs.rs) 和 [790930f4](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/790930f4fa50a376cc0216f31c91b60dfab2b546/codex-rs/hepta-agentd/src/root_production_learning_inputs.rs)。该文件各为 296 行，逐行比较只有 `mod tests;` 在后者加上 `pub(crate)`。入口能消费原始连接并传递检查点能力，仍要由宿主提供相应阶段所有者和可信证据。文件在这次主干与本研究头都不存在。该比较只覆盖这一个入口文件。790930f4 相对它的前一快照有 48 个 Rust 路径变化，包含推理模块运行时、保留与恢复测试，不能据一个文件等同两棵树。

在已筛选名称中，主干与 02359cb7 均检出角色、分裂、学习迭代、带学习执行四项声明。七项同时出现仍仅见于[本研究头的快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fccb28fcd7155b0ab7cfd418cbad406fbf563c80)，再要求指定预测声明则为零。符号匹配不排除异名实现，也不能证明默认运行已接通。前一份[其他研究分支的 09:37 UTC 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8bc0a2eafb07d3763d2d5e9dcb3610d6da175d77/research/cell_utility/recheck/DEC26_0937.md)使用的是较早快照。

## 为什么风险需要整体重算

保持 $J=\text{mean}-\text{CVaR}_{95}/4-0.01\,\text{calls}$。设 $D$ 表示候选减父代的经验差，$R(D)$ 表示混合样本上的差减去两个子组差的等权均值。平均收益和调用数满足 $R(D)\approx0$。风险的 $R(D)$ 在 learned 与 independent 两种核分别为 0.02023109 和 0.02160256，故直接平均两个子组的目标增益分别高估了 0.00505777 和 0.00540064。尾部取决于混合分布的同一分位阈值。

只作敏感性分析，将调用价格换为 $p$，保持行为与风险权重不变。IID 中两种核的经验增益在 $p$ 分别约为 0.01001407 和 0.01006497 时过零。价格略变即可改变目标符号，仍无从消除平均收益下降。原评估保持既定价格与全部联合条件。上述结果支持把 ACT 的真实恢复检查和 VERIFY 的独立质量决定分开。

目录层使用 [tree_survey.py](tree_survey.py)，主干复核使用 [late26_main.py](late26_main.py)，文本及声明扫描使用 [late26_tips.py](late26_tips.py)。完整输入以快照摘要绑定。另在含相应 Git 对象的工作树中运行 `python3 -B -S wsp_payoff.py ../.. | cmp - wsp_payoff.json`，复核两份公开回执。
