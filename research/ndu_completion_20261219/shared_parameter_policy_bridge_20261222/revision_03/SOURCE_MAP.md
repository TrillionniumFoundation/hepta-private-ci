# 本批来源映射

全部原件以 SOURCE_BINDINGS.json 中绝对路径、完整字节数与 SHA-256 固定；本批写入前后复核这些原件，不修改其内容。以下为内部来源标签，不表示新增执行。

| 标签 | 来源与用途 |
|---|---|
| B1 | policy/critic bridge 的 POLICY_IMPROVEMENT_ZH.md：固定政策残差、D/b/E、root 下界与物理成本 |
| B2 | 同批 GENERAL_DRIVER_ZH.md：隐式 Z 的存在唯一性、逐坐标比较、解算残差与协方差误差 |
| B3 | 同批 INTERFACE_DELTA_ZH.md：T* / Tπ 区分及实际状态/接口缺口 |
| B4 | fixed-policy core 的三模块、API_PROTOCOL_ZH.md 与 SOURCE_MANIFEST.json：完整有限政策、联合混合、语义对齐与 entropic 误差实现 |
| B5 | continuous output portfolio revision_03 两正文：连续控制/BSDE/QVI、共享参数训练、预算承诺与结算可测性 |
| B6 | 已冻结 subspace 检查器的 check_examples.py：仅复用 Exact 类接口及其已有有限算术上限 |
| B7 | general recursive finite DAG revision_02：一般单调/Lipschitz 有限传播与非拼接边界 |
| B8 | 已冻结 RUNTIME_BINDINGS.json：未来若由根单独授权运行，可复用其固定 runtime 清单；本批未运行它 |
| B9 | 新固定政策16项实际回归的 RESULT.json 与原 AUTHORIZATION.json：已完整只读，其原输出和授权不修改 |

根代理已报告原 policy/critic 的11例通过；本次另完整读取新固定政策16例的实际 RESULT（7157 B，SHA-256 1a7eb3d59fca627e8466deb417c3babc0e0ee3ba019b8bb9ab42537ee4438771）。其16项记录均 passed，登记8162固定策略步骤、6677区间ticks、433个backup atom visits；backend、共享参数实现、真实五门、全目标字段仍 false。core 实际发布为 002cb8e76d4f9b254e30a6e52be76a84482ad007，根报告完整结果发表为 c364477cceae51ea386ff55e4b414890d49b672e。历史16项不替代本批14项的执行，也不证明本批一般driver/连续提升前提。

新证明的定位：
- SHARED_POLICY_THEOREM_ZH.md 的 S4–S7 把同一共享快照对 teacher 的逐状态实现损失接入旧误差传播；第 6 节显式处理 encoder 初态改变。
- CONTINUOUS_EVENT_LIFT_ZH.md 的 C2–C7 给有限事件值表到真实条件过程的残差提升与两政策 root 下界；C9–C12 分开控制依赖 law/Z、停止检测和 reset。
- shared_policy_examples.py 只定义十四个预定有理检查；没有调度代码、文件写入、模型调用或旧案例执行入口。

本批未取得：真实全状态 teacher 投影误差、真实 driver 的全域比较常数、完整实际后继支持、cell 残差/停止/reset 提升界、真实全模态 backend 的受约束全局最优。
