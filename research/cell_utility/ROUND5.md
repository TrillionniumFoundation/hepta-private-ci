# 去中心化轨迹训练可以走到哪一步

[后续进展](ROUND6.md)

2026 年 12 月 25 日，纽约时间。[审计范围](recheck/REFRESH.md) · [上一轮](ROUND4.md) · [复核方法](recheck/README.md)

**本机能够在获准的智能体事件上边用边学。跨用户的有效贡献、自动形成的可迁移组织和基础模型能力仍没有足够证据。** 下列结论分层验收。只有本地离线实验使用过的输入才列入实测。独立分支不会改变主线的默认导入、联网、共识、支付或模型。

## 逐层验收

| 问题 | 最强实证 | 仍会失败的条件 |
|---|---|---|
| 现有程序有实际接入点吗 | [17 包审计](recheck/REFRESH.md)遍历 Hepta 快照 5,902 个分支，466 个头同时出现全部 11 项声明，23 个与主线这 17 包完全相同。主线 AppServer 单独编译通过 | 直接观察所有者只检出测试夹具，宏和外部嵌入可能漏检。[独立宿主预案](host/import_owner/PLAN.md)与主线启用是两个状态 |
| 学习可以与其他智能体并行吗 | [真实 SDK 离线运行](host/replies/TOOLS.md)采用本机回调，合成工具无外部副作用。[授权终稿](host/replies/DISCOUNT.md)按来源在线更新延续计数，4,176 条模拟回复、1,752,996 个含结束符目标。两域三组留出教师平均每符号损失各自下降 | 还未在真实用户数据上证明受益。计数可能暴露片段。撤掉第一来源时的耗时涨到 104 至 190 毫秒。只授权结构不等于授权正文、对外共享或行动 |
| 多端怎样连 | [树形相加](neuro_joint/relay/reduction/README.md)把第一层按特征分成八端，保留函数与反向梯度，训练每例每方向 140 字节。[区间补传](neuro_joint/relay/reduction/range/decision/refine/README.md)将 7,426 次完整重发降到 26 次，三模型合计 126,891 次阈值决策无分歧 | 七个远端已持有各自输入是强假设。假如每例都须先分发 320 个单精度数，仅输入就有 1,280 字节。决策相同也可能有概率误差。[硬预算](neuro_joint/relay/reduction/range/decision/refine/budget/floor/README.md)下全平局批次只保证答 6/512 |
| 是否自发出现组织 | [重置迁移](neuro_joint/relay/README.md)、[拓扑重排](neuro_joint/relay/selection/README.md)、[动态选择](neuro_joint/relay/dynamic/README.md)和[交互干预](neuro_joint/relay/interaction/README.md)都做了重训或等量对照 | 稀疏学习环仍落后同参数的稠密模型。树形分解由公式指定。八端属于同一观察的特征分片。用户数、独立信息量、端数和训练预算须独立变化并交叉验证 |
| 何时需要用户确认 | [逐意图约束](neuro_joint/student_leaf/README.md)在独立回复下三问优于两问，相关误答可使误提率升至 5%。[任意耦合](neuro_joint/student_coupling/README.md)允许随机树的选择保密时得到 2% 界，提前公开会破坏该界 | 这是模拟策略提案。用户本人仍须另行同意写操作。不能把总体正确率当成每个请求的安全保证 |
| HIA 在哪里有效 | [五字节读出](hia_online/PACKED_CDF.md)原生核对 546,176 个不同查询及 512 个完整上下文，数据打包后仍逐项精确。适合作为固定语义的独立复算器 | 统计量的合规来源、拟合、未来外部执行和跨机共识仍需另外验证。语言本身不会选择拓扑 |
| 直接编辑能替代反传吗 | [81 维读出](neuro_joint/relay/reduction/edit/compact/README.md)减少求解时间但误差上升。[真实 Pythia](neuron_write/README.md)六个任务只允许修改同一个神经元 257 个位置。直接法 CPU 中位数 2.32 秒，缓存反传 9.79 秒 | 各自只命中 1/6，直接法留出 KL 更高。局部线性方程可解不保证词表间隔、跨任务保留、长程生成或隐层表示改进 |
| 有没有可验证净收益 | [条件最优策略](robust_use/README.md)基于两条上游收益规律和可付费二值信号。5,808 组精确穷举核对闭式界 | 未证明真实信号满足条件独立、来源比例和代价界。无观测时第二来源上界到约 23.51% 即失去严格正收益 |

## 与 Chain 的交界

- [分支新增证据](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ab391c0cf1ba303b0e281fd3c9effd0a762b0c9c/qualification/trajectory-useful-learning/public_fit_heads.md)将可见头从 243 个扩展至 293 个，候选新增文件上限仍为 29。[严格去重](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ab391c0cf1ba303b0e281fd3c9effd0a762b0c9c/qualification/trajectory-useful-learning/public_fit_overlap.md)后 B 组只剩 27 个文件。即使完美分类，最强参照已有 21 个文件全对，故最多 6 胜 0 负，单边尾概率 1/64 大于门限 1/80。继续拟合这组文件无助于通过该门。
- [版本桥接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8e324ee8dbc1eac2e887a8cef2c30998207d9473/qualification/trajectory-useful-learning/public_bridge_candidate.md)识别上游持久撤回接口差异，在独立候选上复核 24 项。不能把候选写作未改动主线已经兼容。[按持有人分批](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/781c9e1892b430f3456a781c8ddc715ce6e70d19/qualification/trajectory-useful-learning/public_transport_batch.md)首轮三组合计从 180,131 降至 105,657 字节，单项撤回仍可能更贵。
- 证明有用功须固定候选、对照、有效期、独立验证工作和基准成本。用扣除训练、通信、验证、撤回与失误的净效用下界，另核对获准采用和完成事件。来源身份重复、能力失效与撤回需要沿依赖传播。只能复算、只在已见面板改善或仅减少字节，都不足以发放收益。真实核销和支付均为零。

仅对固定提交和可见分支快照作结论。上述运行记录不能相加当作更多独立任务。多来源融合仍须留出教师、全新任务、连续决策和撤回后质量测量。本轮没有把持续时长或开放性研究目标标为完成。
