# 两个参数列 owner 的整路径概率下界：数学、接口与成本

## 状态与问题

这是待 root 独立审阅的实现提案。当前只有源文件、合成算术和本地子进程测试；真实双主机 floor phase 尚未启动。既有 physical_target_gram 的 margin 实验不构成本协议的概率下界实测。输入固定为已经暴露的 V3 case03；这是工程延续，不是新质量样本。

本协议把 128 个读出层参数行分给 ai395 和 pocket4，各 64 行。二者共同决定同一个更新 \(U\in\mathbb R^{128\times28}\)，协调器求一个联合概率问题。目标序列包括 EOS，全部 50,304 个词参与概率归一化，保护集为 16 个指定 hidden rows。主干、词表中的其他 head rows 和特征都固定。

设 \(H\in\mathbb R^{n\times d}\)、\(P\in\mathbb R^{p\times d}\)，\(n=33,p=16,d=128\)。\(Z\) 是当前封存父模型的完整 F32 head 提升到 F64 后，与 fresh \(H\) 的 F64 乘积。可写词列集合为 \(S\)，\(|S|=q=28\)，且包含每个目标词。记

\[
\ell(U)=\sum_{t=1}^{n}\left[
 \log\sum_{k=1}^{V}\exp\bigl(Z_{tk}+(HU)_{t,S(k)}1_{\{k\in S\}}\bigr)
 -Z_{t,y_t}-(HU)_{t,S(y_t)}
 \right],\qquad\alpha=-\log(.95).
\]

上式的增量在 S 以外按定义为零，S(k) 表示可写词的列索引。目标是固定特征下的凸问题

\[
 \min_U \tfrac12\|U\|_F^2
 \quad\text{s.t.}\quad \ell(U)\le\alpha,\quad PU=0.
\]

这里 .95 是一条完整序列、含 EOS 的联合概率要求。它不表示每个 token 单独 .95，也不表示多个互斥目标能在同一 prompt 下共同获得 .95。唯一性来自明确选择的二次能量目标；本协议不识别历史训练权重。

## 三阶段恒等式

按参数列分块 \(H=[H_0\ H_1]\)、\(P=[P_0\ P_1]\)，相应 \(U=[U_0^\top\ U_1^\top]^\top\)。第一阶段各 owner 只发送

\[
 M_j=P_jP_j^\top,\quad J_j=H_jP_j^\top,\quad\|H_j\|_F^2.
\]

协调器只用收到的统计得到 \(M=\sum M_j\)、\(J=\sum J_j\)，再算 \(B=JM^{-1}\)。本协议要求 \(M\) 全秩；不使用数值 jitter，也不丢弃谱模式。广播同一个 \(B\)。

第二阶段 owner 算 \(A_j=H_j-BP_j\)，发送 \(K_j=A_jA_j^\top\) 和 \(P_jA_j^\top\)。协调器累加 \(K=\sum K_j\)，并检查保护正交性。不得用中心的 \(H/P\) 另算一个 Gram 来替代缺失、损坏或不合格的 owner 返回值，也不采用 \(HH^\top-JM^{-1}J^\top\) 的两个大项相减。后一式是精确算术恒等式，但本实现直接累加 residual Grams。

定义
\[
 \Gamma=I-P^\top M^{-1}P,\quad A=H\Gamma.
\]
则 \(\Gamma^\top=\Gamma=\Gamma^2\)，\(P\Gamma=0\)，且 \(K=H\Gamma H^\top\)。若本协议的 \(K\) 全秩门通过，写
\[
 K=V\Lambda V^\top,\quad S_0=V\Lambda^{1/2},\quad
 F=\Gamma H^\top V\Lambda^{-1/2}.
\]
精确算术中
\[
 F^\top F=I_n,\qquad PF=0,\qquad HF=S_0.
\]

因此对任意 \(T\in\mathbb R^{n\times q}\)，令 \(U=FT\)，则
\[
 PU=0,\quad HU=S_0T,\quad\tfrac12\|U\|_F^2=\tfrac12\|T\|_F^2.
\]

反向也成立到无用分量：任意满足 \(PU=0\) 的 \(U\) 唯一分解为
\[
 U=FT+U_\perp,\qquad T=F^\top U,\quad F^\top U_\perp=0.
\]
由 \(F^\top U_\perp=\Lambda^{-1/2}V^\top H\Gamma U_\perp=0\) 以及 \(\Gamma U_\perp=U_\perp\)，得 \(HU_\perp=0\)。故这个分量不改变目标 logits，却增加能量 \(\|U_\perp\|_F^2/2\)。最优点必有 \(U_\perp=0\)。

联合 floor 因而精确等价于
\[
 \min_T\tfrac12\|T\|_F^2,\quad
 \ell_{S_0,Z,S}(T)\le\alpha.
\]
它仍是非线性 softmax 凸约束，没有被改成 margin 或平方损失。

协调器把 hidden=S0、原始完整 Z、相同 targets/writable、空保护矩阵 (0,33)、identity metric 和原 17 个显式选项交给完全不改的 reviewed floor V2。静态代码检查及真实合成调用均确认 V2 支持空保护。

**必须使用 V2 返回的 input-coordinate update 作为 \(T\)**。V2 内部还会做一次 rowspace SVD；报告中的内部 reduced coordinates 未必等于 \(T\)，不能直接回拉。第三阶段广播
\[
 C=V\Lambda^{-1/2}T,
\]
各 owner 返回 \(U_j=A_j^\top C\)。最终提案只由收到的这两个 \(U_j\) 拼接。

本协议的满行秩假设和可写目标词保证存在严格可行点：对每一行单独增加其目标 logit，\(S_0\) 可逆保证这些增量可实现，目标 loss 可趋于零。因而 Slater 条件成立。可行集闭且凸，能量强凸、强制有界水平集，所以最小能量解存在且唯一。这些结论限于实数、固定特征、上述满秩条件。数值 rank 门失败不证明一般概率问题不可行。

## 原坐标独立检查

F64 中不能把精确恒等式当成已经验证的事实。保留旧物理协议的所有接收绑定、fullrank/range/cross、owner 统计一致性和原坐标门：

| 检查 | 固定阈值 |
|---|---:|
| HP 对 PP 的 range residual、保护 cross norm | \(10^{-10}\) 乘原登记尺度 |
| 原坐标 \(\max|PU|\) | \(10^{-8}\) |
| owner 与原矩阵 HU、PU、能量统计一致性 | 相对 \(10^{-10}\) |
| 回拉能量恒等式 | 相对 \(10^{-7}\) |
| 回拉目标 delta 恒等式 | 相对 \(10^{-8}\) |
| fresh V3 reference 的 U 和能量一致性 | 相对 \(10^{-6}\) |
| 原完整词表 loss | \(\le-\log(.95)\)，无正容差 |
| 由原 loss 算的完整路径概率 | \(\ge.95\)，无 buffer |
| 原坐标 stationarity | \(10^{-7}\max(1,\sqrt{2E})\) |
| 原坐标 gap | 相对 \(10^{-6}\)，只准冻结的舍入负余量 |

relative 尺度沿用源代码的 \(\max(1,\cdot)\)，不能据观察结果改变。原 margin \(\ge1-10^{-7}\) 门由完整路径 floor 门替换；其余工程门保留。V2 自己的 reduction、probability、protection、stationarity 和 gap 门也原样执行。

原坐标 dual 检查另行从完整 \(Z+HU\) 计算 \(D=\nabla_{HU}\ell\)。令 \(\mu\ge0\) 为 V2 选中的 multiplier，使用收到的 PP/HP/PU 统计给出
\[
 \zeta=-M^{-1}\bigl(\operatorname{received}(PU)+\mu J^\top D\bigr),
 \quad R=U+\mu H^\top D+P^\top\zeta.
\]
\(H/P/U\) 在这里用于验证已收到的提案，不用于产生替代提案。

拉格朗日函数对 \(U\) 是 1 强凸的，所以任意 \(U,\mu\ge0,\zeta\) 满足
\[
 \inf_X\{\tfrac12\|X\|^2+\mu(\ell(X)-\alpha)+\langle\zeta,PX\rangle\}
 \ge E+\mu(\ell(U)-\alpha)+\langle\zeta,PU\rangle-\tfrac12\|R\|^2.
\]
右边是 exact-protection 最优值的数学 lower bound。**\(\langle\zeta,PU\rangle\) 项不能删去**，即使 \(PU\) 很小。代码保留该项，并对允许 \(\|PU\|_\infty\le10^{-8}\) 的扩张集合额外报告减去 \(10^{-8}\|\zeta\|_1\) 的值。实际输出全部标记为 ordinary F64 diagnostics，不是区间证书。

最终 original gap 使用本次原坐标重算的 selected-multiplier lower 与零下界的较大值。它不导入 V2 在不同历史 inner iterates 上的 best lower，因此可能比 V2 的原有数值接受更严格；这是明确的新增验收门。若它拒绝，保留结果并停止，不调整 multiplier、buffer 或精度重新求解。

F32 stored rows 用原父 F32 rows 先提升 F64，加 F64 update，再舍入回 F32；逐个记录相对 V3 reference 的 word differences。这里不执行 actual model。即使 F64 floor 通过，也不能继承 V3 reference 的 greedy、actual F32 概率或保护成功结论。

## 源、输入和不可重放绑定

Reviewed floor 源 commit：5812cdd3527589f62c04d196540c478e3a3c4f33。

V2 core SHA256：72c4bb488b8c97ad37066ebcac65f7a9de2331fcd8f9712cca54f7663fc02ab5；Newton helper：4c87485836b7639d0b24a218e398afd980c055f6228021e2955931e4ae6fde5e。所有 17 个选项、rho=.95 和 retain_candidate=False 与 V3 相同。

V3 case03 source commit：e398b3b60d008d7ec281a48577fdc805ed896707；source freeze：9ce711d8cd7f2f2a43486d9767d23c9cb8709c5112846bd753e276cfcc3b2ccb。六个 fresh 输入原件及 H/P/Z、完整 head/state 哈希见 FRESH_SOURCE_IDENTITY.json。绝不采用旧 cached-Z 或旧 margin/旧 exact-q update 作为本次输入或参考 U。

准备阶段只打开 FRESH_DESIGN_FEATURES.npz 的 H/P/targets/writable 四个 member。完整父 head 从原 checkpoint 的 F16 存储提升到封存 F32 格式，再提升 F64 构造 Z；必须逐字节匹配 V3 的 H/P/Z 三个摘要。NUMERICAL_REFERENCES.npz 只按原始文件复制，直到两个 phase3 U 都已经封存才打开其 floor_update，用于独立比较。

PROBLEM_IDENTITY.json 先绑定 fresh 来源、source freeze、H/P/Z、tokens 和父模型身份。owner 包绑定这个文件的摘要，新的 wire schema 防止旧 margin receipt 被接受。随后不可变 RUN_MANIFEST.json 绑定 problem identity、两份 input/phase1 request 和 coordinator inputs。root 发布 manifest 才能发出真实任务。每个阶段继续绑定前一 receipt、request/input/source hash；原 started marker、不可重放、资源限制和终止记录机制均保留。

owner 源相对旧实现只做两个机械替换：wire schema 与 parent_candidate_sha256 字段改为明确的 problem_identity_sha256。phase_statistics、F64/math.fsum 算术、资源限制、请求链和异常回执的代码保持原样。协调器还验证 phase1/2/3 属于同一个 fresh problem。

源和测试的冻结、root 审核、两主机 admission、真实准备与已发布的 run manifest 都是执行前条件。当前没有真实 floor phase，也没有真实 NPZ member 读取。现有 V3 结果只固定了工程输入，不替代后续物理结果。

协调器保留原 H/P 做独立验证，当前协议没有数据隐私保证。它使用参数列分区；扩展到不同样本 owner 需要处理跨行 Gram 的耦合，不能直接把本结果解释成只上传小型 HᵀH/HᵀY 就充分。

## 通信与计算成本

保持原三阶段 payload，不向 owner 发送完整词表 Z：

| 双 owner 合计的 logical F64 payload | bytes |
|---|---:|
| phase1 PP、HP、H norm | 12,560 |
| 广播 B | 8,448 |
| phase2 K、P cross | 25,872 |
| 广播 C | 14,784 |
| phase3 HU、PU、energy | 21,968 |
| 上述 core 合计，未含 U | 83,632 |
| 收集两个 U block | 28,672 |
| core 加 U | 112,304 |
| 初始 H/P 分发 | 50,176 |
| 初始分发加三阶段及 U | 162,480 |
| 仅协调器保存的完整 Z | 13,280,256 |

这些是数组元素字节数，不是测得网络流量。base64/JSON、源码、文件摘要、transport framing、进程启动、环境准备和 checkpoint/feature acquisition 另记。不会用 162 KB 声称端到端通信量，已发生的 V3 特征获取成本也不会变成零。

每个 owner 的主要运算规模是 phase1 的 \(O(d_j(p^2+np))\)，phase2 的 \(O(d_j(n^2+2np))\)，phase3 的 \(O(d_jq(2n+p))\)。协调器需 \(p\) 和 \(n\) 两个小谱分解，以及完整原 V2 的所有 inner/L-BFGS/Newton/PCG 求值。目标 Gram 占 \(O(n^2)\)，完整词表归一化准备占 \(O(nV)\)。原 V2 本就会做保护/target rowspace 约简，因此这里的 924 变量不能包装成对原 solver 的新降维优势。

所有六个 owner fresh-process 的 elapsed/CPU/RSS、全部传输、谱分解、完整 solver、原坐标验收、导入和初末哈希耗时都应单独保留，并报告外层总墙钟。本协议没有预注册中央相同条件计时对照，不能据一次工程运行声称双主机加速或训练加速。

## 已完成的合成检查与后续

初次执行通过 6 组数值/本地子进程检查，含一次完整的两 owner、三阶段合成 floor 回拉。该 synthetic 的原坐标 floor reference 差异约 \(2.46\times10^{-13}\)，原保护最大残差约 \(6.69\times10^{-15}\)，整路径概率约 .9500002802。它们是接口与算术验证，不是实际 case03 指标。

原控制器 review 经 fresh problem/ref 绑定适配后，47 项不变性、缺失/改变输入、transport、prior B/C、未知启动和禁止重放检查也在初次执行通过。所有这些检查的真实科学数组读取、实际模型调用和远端派发均为零。新增四组准备/拒绝路径 unittest 也首轮通过：准备不打开 reference U、错误 Z/head/tokens 在输出前拒绝、失败 V3 receipt 在数组读取前拒绝、floor 拒绝完整留痕且不产生 phase3 请求。另有 24 项静态适配与公开元数据一致性检查通过。

下一执行顺序为：root 审阅并发布源冻结；在选定 exact NumPy/SciPy 环境做只读 preflight 和一次真实准备；发布完整输入/owner 请求及 manifest；两主机通过新 admission 后按三阶段串行依赖运行；收齐原件后独立复核。任何实际模型安装另行冻结协议。该流程只闭合固定读出层联合 floor 的物理数据流，不闭合一般全模型或去中心化训练命题。
