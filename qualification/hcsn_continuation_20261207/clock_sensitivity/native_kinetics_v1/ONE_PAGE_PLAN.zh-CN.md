# 下一条可否证机制：真实状态速率学习，而非继续调整读出步长

**状态：SOURCE/PROTOCOL PROPOSAL；0 新 forward、拟合、teacher、future 或采用。**
本计划接续 `edcc499b0408c690723ea22764d45ad739c1b6dd`，不修改旧协议或结果。
当前 common 40 格只改变冻结状态上的低秩读出；首对 H 的线性误差仍为普通模型的
**1.580021 倍**。历史两维 R 学习确实改过状态，但新实例 H 收益仅
0.027486%–0.082967%，未通过原实用门。不能把这些事实写成状态学习尚未做过。

## 可执行的独立竖切

| 项目 | 本阶段固定选择及拒绝边界 |
| --- | --- |
| 唯一新状态参数 | `κ=exp(θ), κ∈[0.8,1.25]`。H 的 active up/down rates 同乘 κ；ordinary linear 与 **ordinary tanh 从开始就参加**，其 28 个 τ 改为 τ/κ。物理输入 clock、50 ms refractory 延迟、R、输入/偏置/几何和 slow 写规则不改。 |
| 三后端共同起点 | 原两个输入 seed × 两个模型 seed × 三后端，共 12 配置、24 个 mesh context。原 **12-context** cold 全包已严格核 SHA，其 4 个 tanh、408 数组描述和 78 份源 pins 已只读恢复；无需重演 tanh prefix（见 COLD_RECOVERY_RESULTS）。完整原数组载入与 prefix/参数逐项核验仍在唯一执行前门，不可静默重建。新 ordinary_tanh profile 显式映射旧 backend=tanh，不修改原身份。 |
| 更新位置与 carry | 在 40 帧、1 秒切点后使用 κ。旧 fast、完整 refractory queue、slow 累计量/marker/age、已有 R eligibility 全字节 carry；新 κ eligibility 为“切点状态条件固定”的零初值。切点前历史不重演成新参数历史；拒绝 reset 或换 episode。 |
| 四个条件 | 旧 kernel θ=0；新 kernel θ=0 sham；新 kernel κ=0.8；新 kernel κ=1.25。H 新核按整个 θ 域固定 positivity 子步，因此 sham 可能与旧核不同；两种 θ=0 保留同初态、prefix、单位和拟合规则。 |
| 读出隔离 | 三后端统一 full aligned 226×4 头，目标是诊断 κ 的状态作用，不是新容量优势。只在两种 θ=0 上用同一 TRAIN-only RMS、λ=1e−4、mesh=10 拟合；随后 κ 两候选不再拟合、重估尺度或选 rank。已封且完整 recipe/数组逐 bit 相同的旧 full-head 必须复用。保守新拟合上限 24；最初 16 次估计依赖尚待证明的 8 个旧头身份，不能提前记作缓存命中。全部历史拟合仍计费。 |
| 先检查而不选模型 | 每配置 256 个物理行、两 mesh 后 512 行，4 个成员的自相关时间点不是 512 独立样本；每输出有 226 系数。输出原设计 rank/完整谱/条件数、正则增广谱、head 范数与残差。满秩增广只因 λ>0，不是信息量或泛化证据。 |
| 机械 gate | 所有完整 state/parameter/static stamp/cold manifest；旧 kernel 的原恢复回读；新核有限性、H 每轨质量与正性、tanh 有界域；κ tangent 固定单个 ε 的核对；中途 save→新进程 restore→advance→read，不可用摘要替代数组。原两类 R tangent 也必须按新动力学继续，不留过期导数。 |
| TRAIN 选择 | 固定只评 κ 两端点，不加密 α 或 κ 网格。采用候选需实际 J 严格降、两 mesh×两 family 风险及 mesh 项不增，均对相应旧/新零更新基准；实际 memory 同 mesh 读出逐 bit 保持。两个都合格按 J 最小、再固定较小 κ；都失败则 HOLD。导数仅诊断，不代替有限步门。 |
| 成本与确认 | 保存每次成功/拒绝/失败的完整原返回、参数和状态；head 拟合、所有 forward/tangent、cold replay、tanh prefix、归档和旧 872 fits/504 KKT/UNKNOWN 均计费。当前无新 future。先封源与精确调用上限，再独立审并冻结唯一请求；运行不由这份计划自动授权。 |

## 四项分别验收

1. **状态合法/有界**：质量守恒、正性或 tanh 有界域；不推成反馈系统收缩。
2. **时间离散一致性**：当前只比较相同物理事件的两个原 mesh；不声称任意 Δt 或已证明收敛阶。后续第三 mesh 必须有合法初态/完整 refractory 历史，不能插值伪造细状态。
3. **学习保持**：same-mesh slow owner 不被改写；旧预测任务、长延迟记忆与干扰保持仍须另封检验，TRAIN 门不替代它们。
4. **未见任务/系统收益**：κ/完整头/终态先 seal，再另封新 continuation 与真正新任务；保持原输入前缀。与三后端绝对质量和完整可观察成本比较，不用 H 的通过率作优势。

本阶段可以得到“真实 kernel 参数与状态改变且所列 TRAIN 门通过”，不能关闭 B、C 的完整保持/泛化门，更不能关闭 D/E。
数学、源码接缝与待封预算见 `STATE_AND_PROOF.zh-CN.md`；每条源码的原 Git blob/SHA 见 `SOURCE_AUDIT.json`。
