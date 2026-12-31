# main 70f93f43：七个 HCSN 新目录的独立原件审计

## 审计对象与结论

固定主线为 `70f93f43c4935dae9f8cd9477c18f974f9a02642`，比较基线为 `50e89500d0c1b33963646dd19b5f794614865ff4`。本报告只覆盖下表七个新增目录，不能代替根审计对 PFT、NDU、Rust owner 或全仓库的审阅。根任务通过逐树比较定位了 475 个变更 blob；本次独立读取其中七目录的 **82 个原文件、2,388,573 字节**，逐件核对完整字节、SHA256 和 Git blob，未用 GitHub compare 的 300 文件截断列表作完整性依据。

新增证据确实闭合了若干具体问题：Clock 的单个 Python/SQLite owner 有进程中断、冷恢复、幂等与竞态原件；Gaussian 的有界近似已经成为实际 HIA 原生函数；固定金融观察映射获得解析可辨识性和一个很小有限窗口上的定量逆界；连续系统伴随梯度有短程实现核验。**这些结果没有证明任意权重编辑可以全面替代 BP，没有证明跨任务或基础模型收益，也没有把当前生产 Rust 的两个 owner 变成持久原子事务。** 本轮任务读出只有机械前检，预注册任务面板尚未运行。

| 目录（均在 `tools/hcsn/`） | 原件数 | 已有实际证据 | 本轮不能扩大成的结论 |
|---|---:|---|---|
| `clock_organ_owner_20261230` | 22 | 152 个机械检查；116 次实际 core step 返回；完整归档及 SQLite 恢复 | 生产 Rust 双 owner 采用、跨库原子性、任务学习或突然断电耐久性 |
| `feature_identifiability_20261230_r2` | 9 | 条件解析证明；13 项核验；保留首次失败 | 一般神经权重唯一性、有限噪声稳定识别 |
| `feature_window_inverse_20261230_r2` | 11 | 九个固定半径全部记录，三个小盒通过；6 项汇总检查 | 大域可靠反演、binary64 全程序误差保证 |
| `hia_gaussian_20261230_r2` | 20 | 两份实际 ELF；每函数 59 个 service case；数值资格各 8,138 次调用 | 整网 HIA 化、编译器普遍精化证明、实测性能改进 |
| `phase_adjoint_20261230_r2` | 10 | 短程 100 次模型调用，四组 adjoint/variational 比较 | 无 BP 训练、长时间梯度稳定、速度或常数内存优势 |
| `phase_orbit_20261230_r2` | 1 | 预注册协议 | 完整耦合周期轨道及其导数已经求出 |
| `task_edit_20261230_r2` | 9 | 5 个机械检查、58 次原 core call | 训练/校准/留出任务收益，或生产采用 |

本次审计新增模型调用、训练、HIA 调用、原生库加载、科学资格运行均为 **0**。执行过的 `reconcile_archived_evidence.py` 只用 Python 标准库读取既有字节、JSON 和临时精确副本的 SQLite；它不是新增科学实验。完整输入身份在 `AUDITED_SOURCE_PINS.json`，对账结果在 `READONLY_EVIDENCE_RECONCILIATION.json`。

## 1. Clock：单 owner 的实际持久状态闭合

原 owner 协议固定在 `221562eb2de129fc513cae91e96b9c840f1ee4aa`，原机械结果为 `results/QUALIFICATION.json`，Git blob `de2f836026c0b9baa216f0c46c5092bbe789dbcc`。其原执行报告 152 项检查、22 项预期拒绝、19 个子进程；16 个正常退出，3 个在预定窗口被 SIGKILL。原 driver 32 次加子进程 84 次，合计 **116 次实际 Stem.step 返回**，包含提交前失败的 2 次计算。这些调用是固定 12 个 ±1 输入和机械对照，不是 116 个任务、训练样本或收益证明。

`owner.py` 使用 SQLite `BEGIN IMMEDIATE`、WAL、FULL 同步，在同一事务里读回并核验完整 checkpoint、revision、事件数量/末次摘要，再计算并 CAS 更新状态、写事件与 receipt。调用者输入先复制成自有连续实数数组，再进入等待锁的区间；因此原 alias 测试确实覆盖“输入摘要后调用者改数组”的窗口。相同序号/类型/输入返回原 receipt；冲突或未来序号拒绝，历史 receipt 不会把当前状态回退。

持久 checkpoint 不只含输出或计数。它保存两个 core 的 boundary、ready、memory、cursor、physical_time、receipt，以及 margins、EWMA、gate、HMM 网格与 log weights、累计损失、pending forecast、关闭状态。恢复会执行校验算术、重建读出和 shadow forecast；“0 次 Stem.step”不能写成“恢复零算术成本”。

三个实际中断窗口的语义不同：

- forecast COMMIT 后中断：恢复原 pending 和原 forecast receipt。
- observe 已计算两个 core、COMMIT 前中断：事务回滚，重试实际再计算两个 core；原失败成本保留。
- observe COMMIT 后 receipt 丢失：重新读取同事件返回原 receipt，新增 core step 为 0。

本次独立解包 `RAW_EVIDENCE.tar.gz`（Git blob `f8086e1351e81bc92fa6f677624c7327274c09ef`，SHA256 `4ab01ee8ff6df51205bfd40d1cf501c8e7efd091b9e4e9e1fe36fb7cdc179594`），核对 **53/53 个成员、1,631,546 字节**与原 INDEX 的路径、大小和摘要；直接可读的 QUALIFICATION/EXECUTION 也与归档字节一致。对 continuous、segmented、crash 三份数据库的精确副本，以 `mode=ro&immutable=1` 查询，独立核到：

- 三者均 revision 25、完整 25 条有序事件。
- 每条 receipt、metadata 和完整 state 的原字符串摘要一致。
- 三条路径的全部 receipt 文本和完整 state 相等。
- 最终 state SHA256 均为 `9a64855a6c687a4a24de84e695b648d30ebf9a8fd34085244265053aecb775c3`。

原辅助归档第一次因只读 SQLite 操作留下 SHM/WAL 边文件而失败，记录 `ARCHIVE_OPERATION_FAILURE.json` 保留；后续归档不是重新执行机械资格。原共享内存目录已不在，故这里核的是 Git 中归档与已发表索引，未声称重新直接读取当时的 RAM 目录。

### Python Clock 与生产 Rust 双 owner 的明确边界

这里的事务对象是 **一个 SQLite 库内的 Clock state 与 events**。它没有调用生产 Rust 的 `CellParameterBundleOwnerV1`、`CellPartitionOwnerV1`、外部 Artifact CURRENT、Memory Replay 或 adopted head 的跨请求路径；没有外部来源、训练、发布或采用授权的替代票据。真实持久 Clock 的成果可以作为 checkpoint/幂等设计经验，但不能被计入本会话 Rust 两 owner 持久恢复的完成数。

当前代码也未证明跨库原子提交、恶意回滚防护、断电后的硬件持久性，或完全重写数据库后仍可认证原历史。协议字符串和非零摘要只建立声明/内容绑定，不自动提供权限。

## 2. 七坐标可辨识性：完整理想函数与有限样本之间仍有距离

原 `RESULTS.json`：执行 `hcsn-feature-identifiability-r2-20261230-v2`，源 `97ec111e9b59b9cd1afbb1afd779517da12aed2c`，Git blob `a259364104368f6f85a207fe0e96d1aaba4196ef`。13 项核验通过，耗时 4.512226415 秒。首次因 NumPy bool 的 JSON 序列化失败保留在 `FAILED_RUN_V1.json`；后继只修序列化后使用新执行身份，不能把首次运行算通过。

`THEOREM_ZH.md` 与 `model.py` 的对象是固定期限、coupon、物理资产单位下的 **完整精确 Call/F/G 解析观察族**。在正边界、严格停止余量、非共振普通商式域及尾系数 \(K\ne0\) 条件下，证明依次恢复边界 \(b\)、波动/漂移、债务贴现率、股权指数尾，再用两个固定物理资产处的 equity jets 恢复剩余参数。两点行列式的正号来自首达密度的严格似然比顺序/正双积分，而不是一次数值满秩。

这条证明与实现的作用域吻合：R11 的近边界 Taylor/C2 分支和可去商式数值近似不被误当作原始解析式。严格 \(K\ne0\) 是充分条件，\(K=0\) 不被反说成一定不可辨识。局部无核结论保证存在七个评价行组成非奇异 Jacobian；它没有指定一个整个大盒统一稳定的实际面板。

声明的邻域核验给出 \(64<b<71\)、\(-47<K<-34\)、两点行列式 \(>4\times10^{-7}\)。对应 \(5\times10^6\epsilon\) 只控制 **其余量精确、两个 ODE 残差有误差时的 q/H**，不是完整七参数的一般含噪逆界。早先十倍大盒的区间 \(K\in[-109.05,14.24]\) 保留为不确定，不能推成存在零点。

原有限数值证据也限定清楚：两个 110 位算术逆公式检查显式供应理想极限统计量；15 个参数点、三个固定资产的 R11 比较最大 equity 差约 \(8.69\times10^{-13}\)。只通过观察器进行的有限尾估计误差随 \(x=40,80,160\) 降至约 .004393、.001143、.000291，但最后物理资产约 \(2.07\times10^{71}\)。真实 binary64 远尾可以已经变成 Call=1、F=G=0。该负控恰好说明“理想完整函数可识别”不能直接变成可用的含噪训练接口。


## 3. 有限窗口逆界：首次统一界，但有效盒极小

`feature_window_inverse_20261230_r2/RESULTS.json` 的实际执行为 `hcsn-finite-window-inverse-20261230-v2`，源 `bafa02fe2e03a9f06bd3a73589919dfa7891094e`，固定观察设计 `d4b37c415cbb82e837226116847134194cd4575d`；结果 Git blob `ee5fd69d3531b3ea1fc3caed91abb62abc4ff9bc`。耗时 29.800356354 秒，6 项汇总检查通过。第一次资格因区间 midpoint 转标量失败，第一次设计又曾因文件名遮蔽标准库失败，原记录均保留；没有把这些失败删掉。

本次固定七个真实物理观察为 F(80)、F(90)、Call(100)、Call(150)、G(80)、Call(80)、F(100)。尺度 \(S=\mathrm{diag}(.01,.01,.1,.1,.1,.01,10)\)，预条件器 A 的 49 项是冻结十进制有理数。区间 AD 沿完整边界 \(b(\eta)\) 求导，保留 \(x=\log(V/b(\eta))\) 中的边界导数，不把物理资产改成随参数移动的点。Phi 的值由单调端点和带显式余项的级数包含，导数单独用精确 Gaussian density；未把截断级数导数冒充真实 Phi 导数。

在凸盒中，
\[
\sup\|I-AJ(z)\|_\infty\le q<1
\quad\Longrightarrow\quad
\|z_1-z_2\|_\infty
 \le \frac{\|A\|_\infty}{1-q}\|f(z_1)-f(z_2)\|_\infty.
\]
证明使用整条线段的 Jacobian 积分，未用错误的“同一个中间点”多元中值等式。声明简界 \(q<1/2,\|A\|_\infty<70000\)，所以缩放坐标逆常数小于 140000。结论只对盒像中的两个精确输出成立；若两个参数各拟合同一数据至 epsilon，右侧须用 \(2\epsilon\)，没有自动保证任意噪声数据落在盒像。

九个预定半径全部在原结果中：\(10^{-4}\) 因分母区间跨零拒绝；\(10^{-5}\) 到 \(10^{-9}\) 的 q 上界约为 33461、2550、252.48、25.243、2.524；最大的通过半径仅 **\(10^{-10}\)**，q 约 .2524253，另 \(10^{-11},10^{-12}\) 通过。大盒失败是当前区间方法不能证明，不代表真映射必不可逆。

这个盒对应原七坐标半宽
\[
(10^{-12},10^{-12},10^{-11},10^{-11},10^{-11},10^{-12},10^{-9}).
\]
以公开简界反推，要在缩放坐标达到 \(10^{-10}\) 量级，输出误差需约 \(7.14\times10^{-16}\) 或更小；两个拟合各自误差还要分摊因子 2。原 R11 有限对照最大观察差约 \(3.94\times10^{-15}\)，且本来也不是全程序误差界，因此还不能声明实际 binary64 系统能按这个极小盒稳定反演。49 个中心导数与 90 位数值微分相符，是实现检查，不替代区间统一界；区间证明仍以 mpmath.iv 的包含语义为前提。

## 4. HIA Gaussian：真实计算原语，不是整网或优化胜利

两个 service 模块的源码和实际 ELF 均在仓库，`SERVICE_BUILD.json` Git blob `9efc07542822ef2b3d8d8063309ba01a33110ffe`。本次独立核验源码/ELF 摘要与 build 声明一致；只读取 ELF 字节，没有加载执行。

| 模块 | 原源码 SHA256 | 实际 ELF SHA256 |
|---|---|---|
| cdf | `fe13ba617eb7365098eaf72c86e576ba4e722aa36be6306d5af4a5e46097dcdf` | `c722a5c5b658c8f9794b7e186c35cfd62a8545e4ec6961d2c114cb79952065df` |
| derivative | `2eda40c951e9bf1b1095660b5813eb3283a8bf547243aa8ff290b900b3036f61` | `8a4a410acf7c97ca94832f787e6af523a2a78e21e240e154054085f0b0beb3ee` |

作用域为实 binary64 输入 \(|x|\le8\)，八个固定分段、32 阶多项式，显式 Cauchy 尾、系数舍入与 Horner 误差合成 uniform cdf/derivative 界约 \(3.802\times10^{-15}\)、\(3.516\times10^{-15}\)。整数位表示域门使 NaN、Inf、越界触发真实 native trap，原宿主还拒绝 complex，不能靠转 float 丢虚部。这个导数近似的是光滑 Gaussian 的导数，不是分段舍入程序在所有输入的经典导数，不能自动声称严格 C1 或整网的浮点精化定理。

两个 `*.measurements.json` 各有 59 项（54 返回、5 陷阱）。本次用 Python 整数逐项读取原 u64，核 baseline VM、candidate VM、baseline native、candidate native 的返回值/状态相等，避免 JavaScript 数字精度损失。必须同时披露：

- **baseline 和 candidate 是同一份 ELF**。
- 目标 metric 为 **artifact_bytes**。
- outcome 为 **unchanged**，improvement_ratio 为 **0.0**。
- 原记录明确 universal equivalence/native refinement 未证明。

因此这批 service evidence 证明了冻结工作负载上的真实原生执行/陷阱对应，**没有给出代码大小或速度改进**。计时含 FFI，单次记录也不能变成统计性能结论。

另一个实际数值资格 `NATIVE_NUMERICS.json`（Git blob `983a2e0d10fe75340980297fa3993271b58fbb5c`）的 execution ID 为 `9b9c3458-942c-4cb5-b3d0-7205c5bb40e0`，耗时 2.782915659 秒，每函数 8,138 次调用，7 项汇总检查通过：

- 每函数 2,084 点与宿主 Horner 原位结果一致。
- 每函数 846 点的独立高精度对照最大误差约 \(8.75\times10^{-17}\)、\(3.74\times10^{-17}\)，在声明界内。
- 18 个宿主非法标量例在不丢虚部/不产生转换警告的路径拒绝。
- 三组参数、九个位置的 R11 有限比较和两步长差分通过。

R11 接线只在隔离核副本中替换 Phi/logPhi 值与 tangent。exp、log、sqrt、金融边界、ODE、Cell state 和读出仍有宿主计算；没有整网 HIA rollout、基础模型训练、成本收益或 provider adoption 证据。

## 5. 连续伴随：短程正确性证据，不是 BP 替代

`SHORT_RESULTS.json` Git blob `eda39feaf6b0dc72d7c7362667e0d7113eaa9106`，execution ID `0288ece3-f609-4ae3-b82a-28459badb116`，源实现 `c3baa3ee1f774b9dee7487b78bd13a60bca09bbb`。原总耗时 76.568720367 秒，本次重新汇总原记录得到 **100 次模型调用 = 4 adjoint + 4 variational + 92 forward**，不是 100 个训练任务。

实现对固定分段输入、固定观察时刻的四状态连续系统，保存正向 DOP853 稠密轨迹，再积分连续伴随。离散平方损失观察点的 jump 为 \(P^Tr/(2N)\)，终端右极限为零，反向累计参数/输入积分的符号与时间方向一致。完整十四参数路径、输入、初始状态导数均保留。短程对照包含非默认期限/coupon、非零输入/初态、内部/终端单观察、切断上下层耦合后的零梯度负控。

这是连续 ODE 目标的数值反向模式导数，属于广义 backprop/adjoint 家族；它不是不使用梯度的在线权重编辑，也不是对自适应求解器全部离散控制流的精确程序反传。初始状态依赖参数、切换时刻可训练或事件触发时，需要附加项，当前条件不自动覆盖。

原短程 parameter/input/initial 与 variational 的相对误差约 \(1.71\times10^{-13}\)、\(4.48\times10^{-14}\)、\(6.89\times10^{-15}\)，两步长差分为有限实现核验。不得从有界状态能量推出梯度条件数稳定或唯一吸引子；文档自身的伴随界可随时域指数增长。

也没有原速度优势：主 adjoint 332 次 flow evaluation、约 2.494 秒；variational 148 次、约 .521 秒。本次汇总四个原 adjoint 为 6.46587656 秒，四个原 variational 为 2.256673288 秒。这些单次顺序样本不能做普遍速度比较，至少不支持宣称该面板 adjoint 更快。稠密轨迹存储随接受步数增长，不能写常数内存；返回 sensitivity 数组字节与 dense backing bytes 也不是相同峰值内存口径。

one-period/three-period 的独立入口确实存在，分别预定 66/67 调用，70 调用/480 秒为调用前门，不能硬抢占已经运行的 ODE。七目录中只有 SHORT_RESULTS，未见这两个长程完成原件；其 import/help 成功不算资格通过。

## 6. 周期轨道：协议本身还没有成为新结果

`phase_orbit_20261230_r2` 在固定主线仅有 `PROTOCOL_ZH.md`，Git blob `7654c079766b1bc14c9ec3fb5ae9660895210a59`。它正确指出旧 lower cycle 的微小返回残差不能代表完整耦合四状态闭环：原完整返回最大残差约 .0453954。

计划将四个初态和周期 T 一并作 shooting，加入相位条件，利用 \([M-I,F;\ e_{z_1}^T,0]\) 的完整 Jacobian 与隐函数导数，再检查有限差分和 Floquet 数据。源中没有新的 shooting 实现、原运行或结果文件。本次不能把这项“还缺的五未知数问题已定义”写成“耦合 Circuit 已找到稳定周期组织”。即使之后有限数值 shooting 通过，也还需要区分近似数值轨道与严格存在/稳定证明。


## 7. 任务编辑：清楚的预注册读出试验，尚无任务收益结果

`PRE_RUN_CHECK.json` Git blob `64cd3da2609b7fbb49e53ada206a88b5ea1103a3`，原 stdout 明确为 `tests=5, actual_core_calls=58, registered_panel_seeds_executed=0`，退出 0。它覆盖一条手写八观察 trace 及 mirror、QR/ridge 代数、F32 字段、校准选择和局部输入拒绝；本轮不能把这五个机械检查写成训练/校准/留出面板通过。

24 维特征是两个已发表手工 core 的四个 boundary/ready 差，以及其 20 个三次单项式。目标为中心化二分类终态标签，2×24 的两行严格互为相反数。旧 recurrent core、旧 gate/HMM 没有被学习；这不是大模型已学语义的综合。四个固定保护权重为 0、1、16、256，训练 RMS 坐标和固定锚点、\(\lambda=.01n_\mathrm{edit}\)，复用 PFT 的 QR summary、transport 和 ridge recover，没有 BP 或迭代优化器，但仍是在求一个明确的监督二次优化问题。

代码确实把 calibration 与 heldout 分开：先产生 train/calibration、拟合四候选、用固定规则选择，将 FIELDS 与 SELECTION 以新建文件保存并读回，然后才产生 heldout。若没有候选过校准预算则保留 prior，不能记成一次成功学习。当前存储系数误差门只保证声明 \(|H|\le1+10^{-11}\) 下的实数 dot-product 差上界，不是完整 IEEE 程序 enclosure；direct/compressed objective 差被记录为诊断，主候选接受条件本身没有用它作额外阈值。

预定 train/calibration 各 384 episodes（192 个独立 mirror seed pair），heldout 1,536 episodes（768 pair）。基础三情景均长 64，forced 在第 48 步切换；外推情景为更长静态、较高 hazard、双切换。配对共享噪声，独立统计单位是 seed pair，不能把两个 mirror 当两个独立样本。固定 calibration 门是静态增加 5 个百分点、动态下降不超过 2 个百分点；heldout 也要求新情景门。bootstrap 2000 次只是描述性区间；每情景 Hoeffding 与全局多次比较、未来漂移不是同一保证。所列 351,744 主 core call 与 130 冷进程 call 是计划成本，并未执行。

stored protected feature 满列秩可通过有理 dyadic 值的模素数消元给出有限矩阵的精确秩下界，从而说明在这些行上要求 \(H\Delta=0\) 时只能 \(\Delta=0\)。这条线性代数结论不产生未知任务的保留保证。它也是“全面无损编辑”必须保留的约束，不应被隐藏。

### 两个确定的公共输入合同缺口（静态发现，未运行新拟合）

以下位置均指固定 `70f93f43` 原字节，**本审计没有执行这些最小输入**。它们不证明原机械 58 calls 已出错；注册生成器目前只提供有限实数。修复应独立发表，不重写原 PRE_RUN_CHECK 或任何结果。

**A. F32 转换之后没有复验有限性。** 原 `model.py` 第 150–157 行 `frozen_field`，blob `f63d119e01a013e5ccc1db40a2bc39ee0de0bb77`，先验证原数组 finite，再调用 `immutable(raw,"<f4")`，之后只检查两行相反。静态最小输入是一个全零 float64 的 (2,24) 数组，令 \([0,0]=-10^{100},[1,0]=10^{100}\)。原值有限且中心化；转 F32 后为 \(-\infty,+\infty\)，仍满足两行相反，因而现有返回路径没有兑现“finite readout”合同。应在 materialization 后、返回/摘要/存储前拒绝非有限 field。

**B. 部分公共 helper 在拒绝 complex 之前已强制转实数。** 原 `editing.py` blob `bb3991c994b8518ba04f5b30341dd4db05e3c8bd`：

- 第 19–22 行 `fit_candidates` 先把 design、labels 转 float64。最小合法形状为两行 24 维、kinds=(static,markov)、distinct IDs=(1,2)、零 centered prior；将一个 design 项改成 \(1+i\)，或把第一个标签改成 \(1+i\)，没有 complex 前验，会在原强制转换处丢虚部后继续处理实数问题。
- 第 112–118 行 `exact_stored_rank_witness` 先把矩阵转 float64。一个 2×2 complex identity、首项 \(1+i\)，会在秩见证前失去原输入的虚部。
- 原 `model.py` 第 160–162 行 `score` 对 field/design 都直接转 float64。centered 的有限实 field 与含 \(i\) 的 (24,) 或 (n,24) design，同样没有提前拒绝。

已有 `test_complex_and_changed_readout_binding_rejected` 只覆盖 `features`、`frozen_field`、`ObservationBank.observe` 等入口，不覆盖以上 helper，因此不能据名字认定全公共路径已拒绝 complex。最小后继应加前验和零拟合控制：非法输入必须在 leaf/merge/transport/ridge 或 SVD 之前拒绝，不能靠计算后最终序列化失败弥补。

## 8. 对原系统目标新增了什么、仍缺什么

对 BP 替代问题，本批最接近直接编辑的是**固定手工特征上的二次 readout**，但它还没有原任务面板结果。可辨识性和逆稳定性谈的是受限金融参数观察，不是任意神经权重可从少数 agent 轨迹唯一/稳定恢复。伴随实现反而明确使用梯度链式法则，不能拿来证明不需要 BP。HIA Gaussian 解决了一个有界 primitive 的真实执行，尚不提供算法层面全面训练优势。

对 Circuit，本批新增了局部状态持久恢复、有限二维耦合系统的可检验导数，以及更明确的完整周期轨道缺口。它们不能证明异步 Cell 混合版本自动稳定、训练越多越形成有效组织，或用户数量增长必然提高系统净效用。共用坐标/锚点、来源权限、跨块耦合、量化目标、延迟与漂移、独立评估、真实成本和生产采用仍要逐项满足。

对跨任务收益，最有价值的是 task_edit 把训练/校准/留出和保留预算写成了可拒绝的协议，并有真实冷读出设计。但截至固定主线，**没有这批任务编辑的新 heldout 收益结果**。已发生的 deterministic core mechanics、有限金融数值一致性和单 primitive 的 native calls 不能累加成 foundation model 的泛化证据。

## 9. 身份、范围和未做事项

所有结论固定于本报告 head，不追随移动 main。审计目录只新增本报告、82 项原件身份、只读对账源码和原回执，不修改原实验源码、权重或结果。25 条原结果→本次可用增量 source 的 SHA 引用已逐一相符；另 12 条引用指向不在增量快照的旧依赖，原回执逐条明确列为 `unchanged_dependency_not_in_materialized_delta`。这 12 条不能说成本轮重新读取完整依赖，亦不是已发现源漂移。

本轮没有加载 .so、导入任何仓库模型或资格脚本、运行新 fit/forward/ODE/HIA、启动 CI、改 Runtime 配置、变更 owner 或权限。只读归档验证没有认证旧结果的所有科学假设；报告分别给出源码逻辑、原执行记录、独立字节/数据库核对三种证据。

固定源入口：[主线 70f93f43](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/70f93f43c4935dae9f8cd9477c18f974f9a02642/tools/hcsn)。每件完整路径、原大小、SHA256、Git blob 见同目录 `AUDITED_SOURCE_PINS.json`；直接可复核的核心原结果身份已在各节列明。

