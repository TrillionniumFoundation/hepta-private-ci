# HCSN 与 cell stem / PRED / LEARN 交叉审阅

审阅基线：`17568f4011b1947a3731dbc764689244b6ef0ac5`。本次只读父任务指定的五份文档，不重跑实验、不修改仓库；下列数值为该固定提交所记录的结果，并非本次重新执行。引用范围见文末。

## 1. 总判断

HCSN 已有可复用的三状态动力学参考网络、完整离散反向、局部参数编辑子问题，以及一个真正执行过的 HIA 整数边界子核。将它概括成“仍只有概念”会低估进度；将它概括成“统一干细胞已经选定、全模型已经无 BP 学习并原生运行”则超出了证据。

最合适的定位是：**作为 shared stem 契约下的另一种 PRED/时间表示 kernel，并向 LEARN 提供多种条件明确的更新算子**。本次 cell 主线的共享干细胞应保持状态、消息、生命周期、恢复、可塑性和证据的共同契约，不应强制所有谱系共享同一种三状态方程或同一套权重。HCSN 也不要求新增加第八个功能谱系。

## 2. 最终报告应补入的已完成成果

| 17568 已记载的成果 | 可以复用什么 | 必须保留的边界 |
| --- | --- | --- |
| 共享时钟移动网络：状态 `(x,v,b)`，内部消息 `(x-b,Risk)`；边界解析松弛，`x/v` 用 RK4；32 参数、8 输入、12 初态，共 52 坐标的反向检查 | PRED 的时间状态内核、明确的因果时钟、可训练参考 VJP、流式执行和分块反向接口 | 两档有限差分宽度最大缩放误差约 `2.78e-10 / 5.18e-10`；资格配置是两层各 2 单元，不是探针的两层各 3 单元；没有真实任务拟合。只有边界时间流解析，整个相位演化不是闭式 ODE 解 |
| 直接目标边界参数化：正常 step/pullback 的成本逆解次数为零 | 可减少局部目标边界实现开销，并提供正反向参考 | 初始化盒仍有 4 次成本逆解；场求值和 RK4 仍存在。直接目标与旧成本 sigmoid 是不同参数化；相同权重不等价，仅同目标的前向一致 |
| 接点收敛：条件性 C1,1 / 有限横穿分析及两个固定例子 | 为 PRED 精度／步长与 LEARN 反向一致性设立资格条件 | 一般条件下保守状态 `O(h²)`、灵敏度 `O(h)`；有限横穿下 `O(h³)`、`O(h²)`。不是处处 RK4 四阶，也不是擦碰／密集接点的全域证明 |
| 固定特征 ridge/RLS、CE/Newton；已知下一 margin/Risk 的隐式控制反解与线性写入 | LEARN 可选的局部更新算子；MEM 可保留版本化充分统计量；VERIFY 可核对目标可达性和保留约束 | RLS 只在特征不变时等价累计 batch；CE/Newton 仍是导数优化。隐式编辑使用另一个隐式 Euler 离散模型，不能继承 RK4 网络任务结果；仍未解决从任务标签发现有用内部目标或跨时间信用分配 |
| 实际单元的 sigmoidal 子类与有限锚点构造 | 说明该算子族具有一定表达能力，提供可审计的小型定点编辑构造 | 容量存在性和有限锚点插值不是泛化或训练效率证明；宽度随锚点数增长，小投影间隔会放大权重。不能宣称任意大模型通用无 BP 优势 |
| HIA Q30 原生边界子核：402 工具用例；7 组各 4096 步，共 28,672 次实际反馈调用与精确整数参考一致 | 已执行的归一化边界松弛算子，及其范围、溢出、量化误差契约 | 完整 `x/v` 浮点场和反向尚未原生化；指数系数在核外预计算；整数舍入不是 C1 训练节点。独立 lowering 核验为 unsupported，而非通过；有限运行也不是完整机器正确性证明 |

这些是本次读到的累计成果。文档明确说五种子 history/phase、物理重放、移动单元、几何及周期轨道在先前 `e551400` 已有，不能把它们全部算成 `e551 → 17568` 新完成或本次 cell 会话新产出。

## 3. 三条会影响 cell 架构的实质限制

**状态与恢复。** HCSN 的完整状态是三元组，而消息只含位置相对边界与 Risk。在声明域内 `(x,b) → (x-b,Risk)` 可逆，不表示单个消息能恢复 `v`。接入现有只认识 Sparse/Elman 的 owner 前，需要明确的 kernel 类型、完整状态 codec、参数／时间步版本、保存和冷恢复契约；不能只把两个消息数当作全部可恢复状态。Q30 边界表示也不能直接重解释现有 Q24 状态。

**时钟与稳定性。** 上层读取下层的步首旧状态，形成一层一宏步的传播延迟。两层处理 8 个观测，顶层读完最后一个观测需要实际第 9 步零输入收尾；history 应取第 2–9 步，并计入收尾成本。网络的有界性依赖有界输入、固定有限权重与深度、边界盒、标量通道条件及 RK4 线性部分的 Schur 条件。这个线性部分不是完整非线性 Jacobian：有界性、固定点局部稳定性和我们另行推导的异步小增益收缩是三种不同结论。HCSN 文档不证明全 cell 图满足 `Aw ≤ q w`；保留振荡模式时尤其不能无条件附加全状态严格收缩证书。

**学习与收益。** 给定固定特征和已知监督／内部目标后的解析求解，解决的是受限子问题。表示变动后 RLS 统计量会过时；求内部目标、产生候选、重算特征、保留评估与失败尝试均应计入 LEARN 成本。HCSN 可以同时保留 BP 与这些编辑接口。现有结果不支持删除 BP，也不足以将它定为全模态预训练 stem。

## 4. 新 moving feature probe 的准确状态

`PROTOCOL.json` 的状态是 `sealed_before_new_fitting`，并明确记录 “No new moving science has run.” 此提交封存的是协议、runner 与合成因果资格，**不是新 moving 四臂的五种子结果**。

预定四臂为末态 MR/CR 6 维与历史 MR/CR 48 维；所有臂共享同一条冻结 MR 内部消息轨迹，CR 只改变读出。每个 body 有 78 个固定参数、18 个状态坐标；head 为 70 或 490 参数；body 更新和 body BP 次数均为零。CE/Newton head 是导数求解。

数据仍是已反复曝光的 128 行 fit / 256 行 development，五个种子只是初始化重复，没有独立 test。复用旧 reservoir/raw 端点，没有同期重跑：同 feature/head 大小不等于同 body 参数、状态、推进量、延迟或总成本。这个设计可诊断通道与时间表示，不能作为确认性泛化、任务级 matched-budget 或时间到质量优势证据。

旧 history 结果中，HCSN 48 维为 `81.33% ± 1.01` 个百分点，同维 reservoir 为 `86.17% ± 1.22`；raw40 为 `85.55%`。旧 phase 的固定 joint body 重拟合 head 将平均准确率由 `31.72%` 升至 `38.59%`，但原始 body 的冻结 CE head 已是 `38.44%`，且新端点开发集平均 CE 更差。应保留这些负结果，不能用“head 修复完成”替代“表示学习收益成立”。

## 5. 可直接补入最终报告的短段落

> 最新 HCSN 主线已补上三状态共享时钟移动网络、全 52 坐标离散反向与因果／分块一致性资格，并记录了 Q30 边界子算子的 28,672 次真实 HIA 原生反馈执行。这使它具备作为 PRED 时间内核和 LEARN 局部编辑算子的实际复用价值。完整三状态保存恢复、全浮点场及反向的 HIA 后端、从任务监督发现内部目标、独立留出数据上的预算对照仍未闭合。新的 moving 四读出探针截至固定提交只完成协议封存与合成资格；已有五种子任务结果未显示 HCSN 超过强 reservoir 基线。因此它应进入多 kernel 共同干细胞契约，尚不能替代统一 stem 选择、整个 cell 图稳定性或 RSI 收益的实证。

## 固定来源

- [移动网络 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_network_20261222/README.md)
- [移动网络 THEORY](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_network_20261222/THEORY.md)
- [moving feature probe README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_feature_probe_20261222/README.md)
- [moving feature probe PROTOCOL](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/tools/hcsn/fixed_upper_moving_feature_probe_20261222/PROTOCOL.json)
- [HCSN 累计审计 README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17568f4011b1947a3731dbc764689244b6ef0ac5/research/hcsn_audit_20261222/README.md)
