# Phase4 单神经事件桥接：独立静态审阅 V1

## 结论与证据范围

全文审阅固定树 `86b8da0323d444780653741a9f006a36c18da3f5` 的全部 14 文件，共 109,758 字节。三份新增执行源、八份 vendor 依赖、理论、协议和 freeze 均已读完；freeze 中 13 项 bytes/SHA256 与实际获取文本逐项一致。完整身份另见 READ_IDENTITIES_V1.json。

**在声明的“一个确定性、横截、光滑分支上的 Phase4 有限数值梯度检查”范围内，未发现阻断数学公式或现有接口的错误。** 可由根代理继续完成实际依赖/执行环境绑定与一次有界准入。这不是执行授权或数值通过：本树只有 prepared 源，没有实际轨迹、误差统计或完整进程费用。本次独立审阅没有 import、AST/编译、ODE、模型、数组、资格、云或 HIA 执行。

原 Phase 参数/金融公式没有在新桥内重写；新增的是事件拓扑和一个新的测试目标。不能描述成既有 PhaseNetwork 原本已经实现该 guard/reset，也不能当作金融 default、Brownian 首达或去中心化训练结果。

## 1. 原向量场与参数坐标接线

phase_network/model.py::_flow 的状态顺序确为 (z0,a0,z1,a1)，返回 F、Fq、4×16 旧参数偏导、Fu 和两个 log-distance。第一层不依赖第二层；第二层通过第一层信号耦合。新桥继续调用 self.net._flow，固定 external=0；只更换声明的初态与事件/积分包装。

FeatureChart 在 maturity=1、coupon=6.39 下将每层七坐标插入八坐标。旧列 6 和 14 是固定 coupon，故选列 (0,1,2,3,4,5,7,8,9,10,11,12,13,15) 正确。追加两列 h/r 的直接连续场偏导为零，后续通过事件矩阵和状态敏感度引入总导数，未错误地将 h/r 总梯度置零。代码检查 geometry.SEVEN_COLUMNS，并用精确 Fraction 与数值取列逐元素比对一次。

CachedFinancialCell 的 full 分支保留 boundary、参考 primitive 与跨层 asset 的参数导数，没有误用 frozen_boundary 控件。参考资产在 network 构造时固定于 BASE，不随被微扰参数重新绑到自己的 boundary。

八份 vendor 的实际 SHA 均吻合本树协议/源码内的固定 pin。本轮没有另外再次获取 76066dd6 原提交的同名文件；阅读表证明当前 vendor 字节与所声明 pin 相同，不代表新增一次历史提交认证。

## 2. 事件存在、唯一性和 hodograph

理论的界在显式金融继续域假设 E≥0、0≤G≤1 下成立。此时 Q∈[-1,1]，第一层 forcing 的绝对值不超过 11.8<12。限定的 h/r 邻域内：

- 事件前 a0 增率不超过 259/160，整个 T=1/8 内增量小于 1/4；
- 首次到 h 之前，57/16≤z0′≤28；
- 因而 1/448≤tau≤1/19，严格位于执行门 (1/512,1/16)；
- reset 后下边界速度向内，上边界反证给 z0≤9/512<1/32<h，排除第二次事件。

方向和分数常数正确。相关假设必须保留：原场在整个所用参数邻域的相关分支光滑，事件拓扑不变。RHS 采样到的 primitive/margin 门不能替代整个解析轨迹假设。

pre 的四状态实际是 (t,a0,z1,a1)，自变量是 z0。RHS (1,F1,F2,F3)/F0 与原物理时间 ODE 等价。终点以自变量 h 构造 qminus，因此所给二进制数上的 guard=0 是恒等式，不是在近似时间根上隐藏投影。

DOP853 的容差不是解析事件时间的严格包围；执行门约束采样与返回值。必须保留 numerical_root_error_certified=false，不能从 guard=0 推出真实事件时间精确。

## 3. 敏感度与正梯度 costate

pre 积分的是固定物理时间敏感度 S(t(z))，不是 hodograph 状态的固定 z 参数导数。因此 dS/dz=(Fq S+Ftheta)/F0 正确，S(0)=0 与固定初态相符。

令 gamma=Fminus0、n=e0、A=diag(0,1,1,1)、gtheta=-e_h、Rtheta=e0 e_r^T、v=Fplus−A Fminus。源码和 exact 核给出
tau_theta=−(n^T Sminus+gtheta^T)/gamma，
Salt=A+v n^T/gamma，
Btheta=Rtheta+v gtheta^T/gamma，
Splus=Salt Sminus+Btheta。
h 列负号正确，r 直接 reset 列保留。post 以固定物理时间的 Splus 初始化，继续 Fq S+Ftheta，没有重复添加事件时钟修正。

目标给 ell_q=(0,a0_minus/64,0,0)，ell_t=1/16，ell_h=1/8，ell_r=1/32，running 差为 1/4。取 b=Lminus−Lplus+ell_t+ell_q·Fminus，forward 梯度 qT^T S_T+ell_q^T Sminus+ell_theta^T+b tau_theta 正确。

lambda=+gradient V，终值 qT。exact 核的
lambda_minus=Salt^T lambda_plus+ell_q−(b/gamma)n
以及
Gevent=ell_theta+Rtheta^T lambda_plus+gtheta(lambda_plus^T v−b)/gamma
与符号约定一致。后段时间 T→tau、前段 z=h→0，使用负连续梯度密度后反向积分，两个累计参数项符号均为正。加 Gevent、零初态与零直接终端参数项，接线完整。

vendor 在所给有理 jet 上验证 Hamiltonian 时间恒等式。这是 event 代数自检，不是 ODE 精度验证。数值轨迹、F/Fq/Fp 与有理结果回转 F64 的舍入仍属数值检查范围。

## 4. 有限验证覆盖与账本

正常完成的计划是 7 条 hybrid 轨迹、16 次积分、5 次 exact API。baseline 两段 forward 各 68 维、两段 reverse 各 20 维；六条差分轨迹各两段 4 维。exact API 为 geometry 1、column map 1、pullback 2、total-gradient 1。主脚本检查实际 attempted/returned/validated 的完成条件，没有从静态计划填成功计数。

16 个 forward/reverse 分量只检验同一数值场的两种链式计算一致性。三条中央差分是一个覆盖 14 物理坐标的混合方向、h 方向和 r 方向，并非逐一独立检验 16 坐标。两种梯度共同依赖同一原始 Fq/Fp，一致不能单独排除共同的原核导数错误。协议没有夸大此覆盖。

“reset-only 漏时钟”由正确 Btheta 的 h 列直接取得，不额外运行错误模型。实际仍须固定非零阈值通过，不能把解析预期写成已观察结果。

flow 上限 6000 是回调准入门；每个返回积分另限 256 accepted steps。attempted 在越限检查前递增，失败 ledger 可出现 limit+1，记录被拒绝的尝试，不代表被拒绝的原流又执行一次。callback/work 计数不是所有 Python、浮点运算或金融核内部调用次数。

## 5. 生命周期、来源与成本边界

单脚本固定 CPU 90/95 秒、AS 512 MiB、单核 affinity、FSIZE 0、内部 alarm 120 秒。禁止子进程和连接的审计 hook 与受信冻结源码的无联网/无安装路径相符；这不是针对恶意 Python 或任意 native 库的完整隔离证明。实际依赖版本须在外层派发前绑定，本脚本只记录版本，不安装或更换。

源前后核覆盖完整 freeze roster。read 返回字节在 with 内紧接 read 计数，close 成功后的闭合计数另列。文件只读，无科学文件写入；-I -B 与无 __pycache__ 是部署合同。显式 source 字节账本不包括 importlib、动态库与 stdlib 的全部 I/O。

integration/run/exact 行在调用前挂载，失败保留 partial；finally 再核源，源变化或后核失败均不能接受 science。普通异常可保存类型和有限消息；native 强杀等来不及输出完整回执的情况必须由外层原终态说明。

stdout 门为 1 MiB，序列化或 flush 失败返回非零。若超限，只输出明确失败摘要与 complete_result_not_emitted，不能当完整轨迹。内部成本截至序列化前，whole_process_cost 为 null；完整起止/CPU/RSS、输出保全和服务成本待外层记录，不能由内部时钟补造。

还需保持计数语义：adapter_construction_returned 在固定配置门之后；rational_values_converted 是批量转换登记数量，不能解读为任意失败点逐元素已完成量。chart/setup 代理没有枚举其内部所有 FullHX/equity/first_hit 调用。当前固定源允许这些明示层次，但不能混称全底层账本。

## 6. 接受条件和未完成事项

静态接受该源码作为一次预先固定的确定性数值 probe。真正执行前仍需根代理绑定实际 Python/NumPy/SciPy 和外层单次终态/完整费用入口；没有这些材料时不能宣称运行可用或结果通过。首次拒绝/超限应保留原失败，不改阈值、方向或初态。

没有发现必须修改的数学或代码阻断，不建议为本审阅另增资格框架。实际数值/资源验收、ODE/金融函数/舍入的严格误差界、其他参数/时间/随机事件/任务收益均尚未完成，不能被未来一次通过自动授予。

本报告仅涉及准备源、数学推导与静态接口；0 科学执行、0 旧测试重跑、0 模型/数组、0 H/云/CI，未改作者源或任何 commit/ref。作为仓库研究文档保存在未引用 Git tree，未声称另有 Library 存储。
