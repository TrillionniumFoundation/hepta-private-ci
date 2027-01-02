# HeptaTrader / Hepta Neuron WSP 当前研究

当前结果为 **R30**。从 [CURRENT_RESULTS_20270101_ZH.md](CURRENT_RESULTS_20270101_ZH.md) 进入完整研究结论；机器可读状态见 [CURRENT_EVIDENCE_STATUS.json](CURRENT_EVIDENCE_STATUS.json)，全目录内容身份见 [ARTIFACT_MANIFEST.json](ARTIFACT_MANIFEST.json)。

本轮实际完成：

- 两个保存 HCSN 连续最优点的独立精确 KKT 验收：379 行原域、1186 条记录；L1 域内全局最优与 L2 唯一最优。
- fixed18 混合律与 fixed22 尖锐共同盒例：实际一次执行，保存全部预定拒绝与边界结果。
- 原公开 ALTER 复现的保存算术独立检查：19 数组、3917 F64 字、211 记录；原直接编辑与两组训练基线终点均匹配冻结容差。
- 原八字段消费者的字节预置、staging 和当前运行时元数据检查；5632 次原 C.score 科学调用尚未派发。
- 原 EWMA Colab 准备异常的完整 26 行阶段保全，以及同一身份正常 cancel / inspect；远端停止仍未确认。

新增数学包括尖锐逐 law 共同盒门、单位协变、两律配对 NDU 差至多三个非退化驻点，以及连续点到 F32 字段的固定有限路径与原字回退证明。新的 F32 owner 和 native guard 有限资格仍需实际执行。

最新主线审计固定到 a6131f1d00a6821f4faf4bdaf6f4c6ea9832a3a4。新的 16 状态 pair 是显式 Rust 实现，尚未接入 mixed-cell variant；当前六路径未建立 First-Passage/Reset，也未建立真实 Pocket 收益。仓内已报告的真实四臂 NDU 训练、费用感知动作正收益和全风险域失败均保留，详见结果报告。

完整金融 payoff/law、动态 NDU 消费者、fresh cohort、匹配48D BP、通用原生规划器与实际长期净收益仍开放。生产采用、交易调用和“全部 blocker 已关闭”声明为 0 / false。持续工作按真实推导、执行与读回入账，未登记实际连续20小时已经完成。

代码、结果和控制记录已按不可变 Git 对象与完整原件归档。目录内存在冻结历史源、失败记录与实际运行依据；这些内容的相同字节出现不能直接当作可删除的原始证据。R29 历史保留在父提交 7a5f7128c6f027b55ae0295c2c1da1fcd116f963。
