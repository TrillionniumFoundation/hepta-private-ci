# 第九次仓库核对与共享权重的限制

[前次](EIGHTH_ZH.md) · [主树](ninth_census.json) · [引用差异](ninth_changes.json) · [跨分支内容](ninth_across.json) · [解析错误位置](parse_history.json) · [第 19 次发布复算](peer_nine.json)

2026 年 12 月 26 日美东 00:55:54 到 00:56:00 的远端分支清单含 5,905 个分支头，5,901 个不同提交，5,865 棵顶层树。10 个引用变化，含一个新增。遍历 95,771 个树对象、85,948,204 次文件出现，其中既定路径规则命中 4,244,932 次。[main 1ff1797](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1ff179725961c5d5ddff85e402868ece00ecab0e) 的树为 59096d38b1a980eaaf6c9e7c0773d4f46a926bb8。主树 19,711 个文件或链接，330,733,279 字节，路径或内容筛选 1,271 项。新增 100 项、修改 2 项都在 WSP 目录。独立 HCSN 审计分支仍未动。

跨分支去重的相关源码和文档 15,266 份，128,458,331 字节。其中 8,108 份 Python 有两份对象解析失败。[遍历程序](parse_history.py)对全部树定位同一内容的出现位置。[descent.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/15a6fe0d454d0dde1fdd995eb08908983ba9d7b9/qualification/hcsn_continuous_flow_20261209/math/optical_study/descent.py) 是 2,192 字节的带缩进片段，以局部变量开始、函数返回结束，在 27 个头上以同一内容存在。[confirm_v2.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ee1dcb1ff42f41f1237d42fd828a14f1db17e551/experiments/hcsn_unknown_generator_r20_20261101/engineering_v2_bootstrap_syntax_failure/confirm_v2.py) 在 2 个头中位于明确标记失败的存档路径，另有相同字节的文本快照。两份对象及三个路径均未出现在本次主树。保留历史证据，当前路径不依赖这两个脚本。本次统计仅覆盖捕获的可见分支头，未逐行人工审阅每一份非相关代码或重跑其全部构建。

## 第 19 次发布的证据

[程序](peer_nine.py)复查[发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1ff179725961c5d5ddff85e402868ece00ecab0e/research/wsp_continuation_20261225_3b67/MILESTONE_19_PUBLICATION.json)中 101 个文件的 Git 对象、长度及 SHA-256，共 1,711,439 字节。未发布逐例 TRAIN 数组和检查点。以下用发布的精确有理数和逐次回执复算，未重开测试数据。

**七次决策联合。** 对原策略和组合策略，核验严格尾部质量 $\le.05$、弱尾部质量 $\ge.05$，
$R=\eta+20\operatorname{E}(L-\eta)_+$ 和 $J=\mathrm{mean}-R/4-\mathrm{calls}/100$。九组已存目标恒等式都成立。128 个等权训练世界中，均值增加 .03840439、风险减少 .02528763、期望调用减少 1.84421443。用原 $\eta$ 代入组合策略给出增益下界 .06176579，实际增益 .06316844，由 −.13276769 到 −.06959925。七个单次增益之和 .19555147，高估 .13238303。后续状态占用和合并损失分布都可能改变，单次结果不能直接相加。

**继续动作头的表达限制。** 在 1,386 个正占用行中，有 377 个目标动作变化。91 个继续目标对应 364 条仿射必要约束，154 条严格。286 个终止目标中，与保留原终止动作排序冲突的七阶段数量为 3、2、1、0、3、7、7。只改 147 维继续动作头可以改变是否停止，无法让一个仍低于固定终止赢家的终止动作胜出。若按已发布规则在这些行保留原终止集合、分数、掩码和同分处理，就不能逐行匹配全部变更。这个反例不排除修改终止读出、另选可达策略或达到相同总体效用。其余约束能否同时满足、未修改支持上的保持及新覆盖区域表现仍未证明。

**HIA 范数资格。** 26 个原输入在两个角色共 52 次原生调用，另有 52 次 Core。逐一配对检查原生报告和缓冲区快照。合法 16，非有限拒绝 3，范围拒绝 4，半径拒绝 3。两角色的工件摘要、各行返回字和缓冲区摘要均一致。原生记录计时分别 1,136,040 和 1,174,399 纳秒。相同内核的复验不构成训练加速证据。无模型前向、反向或真实参数变更。该算子可用于约束候选写入的球半径检查，不能提供缺失的目标、可行性或效用证据。

复算时保留远端引用快照或按前次清单及变化重建引用，运行 `python3 snapshot_nine.py refs/remotes/review-hcsn-8 refs/remotes/review-hcsn-9 OUTPUT`、`python3 parse_history.py` 和 `python3 peer_nine.py`。
