# 参数场边界反演、Hepta Neuron 与去中心化训练研究报告

2026-12-14。本报告把固定 GitHub 来源、本轮新增推导与代码、实际运行证据，以及尚待验证的目标连在一起。完整来源盘点见 [仓库快照](audit/repository_snapshot.json)，本轮源码和结果均保留在本目录。

## 1. 研究结论

**可以把“给定输入与目标输出”组织成一个有条件可解的参数控制问题，并在具有明确结构的参数块上直接求解。仅凭一对输入输出，一般不能唯一确定大模型全部权重，也不能由 FBSDE 的存在唯一性直接推出一个高效全参数逆解器。**

Hepta 最有基础的实施路径，是让解析神经元提供状态、特征与局部敏感度，把可解的参数块变成共同语义下可归并的二次问题，由各 Cell 参与统计或控制贡献的计算，直接生成现有原生 head 可消费的候选。HIA 可以承担明确数值语义的计算和传输边界；完整网络训练效率仍需要同质量、同信息和完整成本的实测。

本轮已完成的实质增量包括：

1. **原生统计到参数候选的连接。** 新增 Rust `compile_head_ridge_v1`，把已有精确 Q24/Q48 统计直接变成 `CellHeadV1`，绑定实际先验和目标，使用精确整数残差给出参数误差上界；随后新增受限 SDD 数值声明入口，实际只读跨机统计便得到与行见证路径完全相同的候选。
2. **候选的显式输入域检查。** 新增 owner 绑定的输入盒和全行输出域分析，保留真实 Q24 单次向零截断；原生 9 项测试已执行通过。
3. **异构 Cell 的正确坐标运输。** 推导并实现可逆仿射坐标下的统计、先验、度量和曲率合并；本地与 Colab 的有理数独立核验一致。
4. **实际 HCSN 累计 reward 的方向导数尾界。** 补上旧保守状态尾界不能覆盖的非保守增广块，给出单步、重复子步和非交换分段的推导；首轮 Colab 已取回并核对。
5. **耦合状态的边界可达性。** 保留记忆、受限控制通道及有序跨 Cell 传播，完整推导硬/软边界选择；六个固定有理系统以原始递推、KKT 和协态逐式核对，继续加入近似系数到实际边界解的误差链。
6. **实际机器输出的严格误差包围。** 新增独立小规模区间参考，用精确有理指数/Poisson 界、向外四则与原始浮点核的实际输出距离，覆盖截断和舍入的总误差。其七个固定问题在本地和实际 Colab 执行通过，云包完整回收，25 项独立精确读回检查通过。
7. **真实两宿主分片与双副本求解。** ROG/Colab 分别生成自己的 384 行，只交换统计，最终两端独立得到相同候选。另实现基于已有 owner 分配的无损 ID 编码，把实际包从约 27.8 KB 降到约 2.1 KB，并保持原验证语义。
8. **非二次参数控制的具体正结果。** 已知参考编辑动力学、正终端 likelihood 和熵代价时，用反向势构造最优路径律；对显式可分解的有限 Cell 模型，局部矩阵作用与消息精确恢复联合控制。六个冻结模型的首轮精确资格及独立数值读回通过，同时保留另一输入响应下降和共享控制族不可写的反例。

这些结果分别关闭具体有限问题。它们不把此前真实大模型的新输入失败、完整成本负结果或生产采用缺口改写成成功。

## 2. 仓库进度与来源覆盖

已枚举组织可见的 **37 个仓库默认头**。随后对 PFT、Neuron、Runtime、HIA、训练与链组件的相关代码、论文有效入口、开发分支和原始实验下钻。目录盘点、入口审读、关键源码复核与实际执行是不同覆盖层级；本轮没有把 37 个仓库的每条历史分支及每个文件称为逐行完成审计。

| 路径 | 实际依据 | 与本目标有关的进度 |
|---|---|---|
| hepta-private-ci | `main@c88fb902`；PFT `6b6cb63e`；去中心化 `0bff999c` | 已有固定点统计契约、不可变 head、QR 权重编辑和 owner 更新接口；研究支线有真实 Pythia、两宿主 ridge 与 HIA 记录。最新 R17 分支已含 R18/R19。 |
| hepta-papers | 有效 PFT `05e2d038` 的 `papers/LLM_theory/source/JMLR.tex` | 最新有效正文为 1,738,796 B 的展开 TeX，`main.tex` 只是入口。默认 main 和旧分段稿不能代表这份正文。 |
| hepta-runtime | 源码复核固定 `00a71533`；稍后盘点头 `45df9cc1` | 已有 bounded weighted ridge、QR fallback、真实 Colab/Kaggle 入口。本轮实际用 HeptaRuntime 完成 ROG Rust 和 Colab CPU 核验。 |
| Hepta | `167e21a8` | 已有 bounded native/selfhost 进展，仍保留 Python admission/worker、Rust MCP/SSH 和平台加载职责。 |
| Trillionnium-Chain | main `59bd6ae4`；开发支线 `eaa41d97` | 有有限 Cell 工作复核、交接与有用性账本；共识/公开网络/生产 readiness 仍未就绪。 |
| HeptaTorch / HeptaKernel | `e9444902` / `84d9f283` | 实际 HIA 源码和局部运行存在；整个 PyTorch/Linux 替换目标仍 HOLD。 |
| NDU | `aa545e61` 当前入口；hepta-private-ci 的 NDU FBSDE 规格 | 提供递归效用和行动/参数联合控制的研究接口；同信息强基线、全资源成本与未来收益仍分别验收。 |
| theta-theory | 审读入口 `e3eb919b`；稍后盘点头 `9377487a` | 是物理时间、作用时间、生成元与控制的理论研究，不能因仓库名称含 theta 就视作大模型权重反演实现。 |
| ICLR-2027 | `239f1e1e` 当前组合入口 | 记录 20 条论文谱系及 NHO/FQI 等候选与开放项；通用神经机制和实际全成本优势没有由这些记录自动建立。 |
| NBO / NSE | `64007af0` / `ac1c3811` 当前研究入口 | 含资源/信息限制和算子误差研究；各自开放大目标及负结果仍保留。这里没有重跑其全部历史实验。 |
| HeptaTrader | `ffec655e` 的 current100k 权重研究协议 | 已规定冻结 encoder、直接头与 SGD/常量等对照、未来窗口及完整成本。历史标签与当前部署收益不能混同；本轮未访问交易账户或修改交易程序。 |
| HeptaBao / hepta-paper | 固定当前入口与目录树 | 提供持久状态、服务与研究工作流基础，不能作为参数求解算法的科学证据。 |
| AI395-native-WMMA | `d182bf10` 的 R63 固定结果入口 | 局部 FIRSTFFN SCALE_NATIVE 与原 Vulkan 位级一致，但四臂完整 P512 质量门均失败；不能把局部加速/位级一致外推为完整模型已通过。 |

详细源码永久链接及旧结果的具体口径见 [去中心化审计](audit/DECENTRALIZATION_AUDIT.zh-CN.md)、[Runtime/HIA 审计](audit/RUNTIME_HIA_AUDIT.zh-CN.md)、[理论来源范围](reward_uniformization/SOURCE_SCOPE.zh-CN.md)。当前系统正有其他工作并行更新；本报告使用上述明确固定版本，不把较早读取冒称为所有后续提交的完整审查。

2026-12-14 10:21（America/New_York）复核时，`hepta-private-ci/main` 已到 `fcc0dc0884ac35ffb1685f84a2d038536606ffb8`。相对本轮起点 `c88fb902` 的变动限于 control-plane 的两个 Windows planner 文件，没有触及本轮 Neuron 修改。研究分支保留原始基线和独立提交历史。

## 3. 初始 input 与最终 solution 在 PFT 中对应什么

原 PFT 最新正文的训练状态是

\[
X_k=(\mathcal U_k,M_k,\mathcal C_k),
\]

分别表示可训练参数、优化器记忆和训练上下文。连续系统中的 $X_0=x_0$ 是这个增广状态的初值。它与 prompt 所在的数据空间不同。

该文连续 backward 变量是训练 utility：

\[
dY_t=-F(t,X_t,Y_t)dt+Z_t\,dW_t,
\qquad Y_T=g(X_T).
\]

在 additive cost 版本，$g=-\Phi$。给定模型架构、损失和一对数据 $(x_{\rm in},y_{\rm target})$，完全可以定义

\[
\Phi(\theta,M,\mathcal C)
=\ell(f_\theta(x_{\rm in}),y_{\rm target})+\Omega(\theta).
\]

所以输入输出确实可以帮助确定终端**函数**。但目标答案不是参数终点 $\theta_T$，也不是已经给定的 scalar utility 数值 $Y_T$；$g(X_T)$ 仍取决于未知终端训练状态。若 “initial value” 实际包含初始 checkpoint、优化器记忆与上下文，则信息条件更强，可以真正指定训练初态。

还须区分 PMP 协态与这里的 utility。协态的某些终端条件是损失梯度，而原 PFT 此处写的是 $Y_T=g(X_T)$。不能因它们都出现在前后向方程中，就替换变量类型。原稿逐项行号与源码绑定见 [变量映射](reward_uniformization/PFT_VARIABLE_MAP.zh-CN.md)。

给定系数与终端函数后，FBSDE 的适定性回答状态/反向过程是否唯一；识别未知权重或未知系数需要额外观测和假设。经典 four-step scheme 的问题定义可以作为参照：[Ma、Protter、Yong，PTRF 1994](https://dornsife.usc.edu/jin-ma/wp-content/uploads/sites/250/2023/06/MPY-PTRF93publised.pdf)。

### 三类目标应分别判断

| 目标 | 关键条件 | 当前判断 |
|---|---|---|
| 恢复产生答案的历史全部权重 | 足够观测、参数规范、可识别性 | 一般单对输入输出不够；即使函数全知仍可能有参数对称性。 |
| 选择一组满足端点的参数 | 可行模型类、先验/能量/结构选择 | 可以在固定表示、线性控制或其他有结构子问题中直接求解。 |
| 获得更好且更便宜的模型 | 留出任务质量、完整成本、真实采用 | 需要实测，不能由端点拟合或方程残差替代。 |

最简单的线性例子已足够说明历史权重不唯一：$Wx=y$ 的解可以加入任意满足 $Nx=0$ 的矩阵 $N$。正则化可选出唯一最小变化解，但选择来自新增准则。若只观测严格 argmax 的离散 token，在连续 logits 模型中，保持相同答案的参数通常还有开邻域。

## 4. 从可解参数块到实际原生代码

本轮原生目标明确为

\[
\min_W\frac1{2n}\sum_{i=1}^n\|W\widetilde x_i-y_i\|_2^2
+\frac\lambda2\|W-W_0\|_F^2,
\quad \widetilde x=(x,1),\quad\lambda>0.
\]

损失按样本数取均值，包含 bias 正则，不再按动作数取均值。特征、目标、先验与 encoder 版本均来自同一明确契约。节点合并未正则化统计，先验只加入一次。

若 Q=2^24，整数特征/目标为 a/t，原生统计 $G=\sum aa^T$、$b=\sum at$，设正则词 $\ell$，则参数词 p 的方程是

\[
H=G+n\ell QI,
\qquad h=Qb+n\ell Qp_0,
\qquad Hp_*=h.
\]

binary64 Cholesky 只提供候选。量化后，用 i128 精确计算 $g=H\widehat p-h$；因为 $H\succeq dI$、$d=n\ell Q>0$，每行动作有

\[
\|\widehat p-p_*\|_2
\le\frac{\sqrt m\max|g_i|}{d}
\le\frac{m\max|g_i|}{d}.
\]

最后一项用整数向上取整，成为包括浮点提议误差在内的已表示参数误差上界。误差预算不足、参数超域或精确改动预算失败均拒绝；没有悄悄增大正则强度。value/uncertainty 行保持先验参数，候选通过现有 `CellHeadV1` 构造。

**原生执行结果：** `e5497a98` 的全 crate 317 项全部通过；补入相关特征/bias 测试后的 `e0ae2258` 专项 8 项全部通过，其余 310 项未重跑。新输入盒模块 `39bc0180` 专项 9 项全部通过，其余 318 项未重跑。每次都保留源码、命令、工具链、真实退出码和完整日志，详见 [Rust 验证](validation/rust/README.zh-CN.md) 与 [输入域说明](NATIVE_INPUT_BOX.zh-CN.md)。

输入域检查解决另一个独立问题：精确最优参数也可能在实际推理域溢出。例子 $x=1,y=8,\lambda=2$ 得 $w=b=2$，在 $x=8$ 时输出 18。现在可以对 owner 明确声明的整数盒精确计算每一行的最大/最小完整累加器，再按原生一次向零截断判断 action/value/uncertainty 域。盒覆盖真实服务输入仍需 owner 的事实依据。

这两个原生模块已推送到本研究分支，生成不可变候选和诊断，不越过既有 owner 改写当前运行模型。

### 实际跨机统计如何进入原生 head

随后新增 `head_ridge_compile` research example，使用真实双宿主结果的同一语义契约、prior、$\lambda=1/16$ 和 768 行规范统计，进入原生求解器和真实 `CellHeadV1.evaluate`。执行前冻结源码与八份来源，固定改动预算 $4\cdot2^{48}$ 和每行动作 256 个 Q24 word 的误差预算。

`936a122c` 在 ROG 实际编译成功，全 crate **327 项通过、0 项跳过**。三份冻结输入执行通过：基线成功、Gram 一个整数加一被行见证一致性检查拒绝、零改动预算被原生 `TrustRegion` 拒绝。独立 Python 检查对实际 Rust 返回值精确重算 25 项判据，包括 Q48/Q72 标度、残差、参数误差、digest、改动预算和 consumer 输出。三个动作的整数误差上界分别为 32、32、36 个 Q24 word；最大值对应实际参数单位约 $2.146\times10^{-6}$ 的每行动作 $\ell_2$ 上界。原生实际改动平方和为 312,585,986,475,541 个 Q48 单位，低于冻结预算。

七个 consumer probe 中，六个返回的全部数值和摘要与独立定点计算一致；宽域 probe 按既有 `OutputRangeViolation` 拒绝。candidate head digest 为 `8b8ae201569d05f9e63211de0efa117b635a7fccf9810159e1293d15424e0668`，value/uncertainty 行和 generation 保持原 prior。原始退出码和输出见 [实际原生结果](validation/native_peer/attempt2/extracted/conformance-results/results.json)。

返回产物随后经过两份独立读回：一份逐项重算实际候选的残差、参数误差及 consumer 行为；另一份包含 34 项独立检查，重算 768 行的整数统计、全部摘要 framing、normal equations 和七个 consumer 输出。三个动作的实际 Fraction 参数误差平方均小于 1 个 Q24 word²，比报告中的保守上界更小。[来源与数值读回](audit/native_peer_readback/NATIVE_ACTUAL_REVIEW.json)、[独立完整重算](audit/native_theory_readback/REVIEW.zh-CN.md)

这一轮验证宿主单独重建了完整的**合成行见证**，从而保留 `HeadStatisticsV1::from_rows` 的 $G=\sum aa^T\succeq0$ 不变式。此前三阶段物理 peer 仍只交换统计；本次原生验证没有增加它们收到的信息。由此连接了“真实跨机统计对应的同一目标”与“原生候选及消费者”。随后另行实现并执行下述仅统计量的原生入口，保留两个不同信息条件的记录。

第一次原生测试启动因隔离 sparse checkout 缺少同提交的 `scripts/just-shell.py` 而失败，未运行测试；补齐该脚本后完成上述 327 项和三份输入。首次失败日志完整保留。随后 scoped fix/fmt 成功，唯一变动是 example 排版，并按仓库要求没有在 fix/fmt 后重测；已测二进制与原冻结源码另行保存。

### 无行输入的受限原生统计路径

新 `HeadSddMomentsV1` 与 `from_rows` 类型分开，表示经检查的有界凸二次型声明。对 canonical Gram 精确验证对称性，以及

\[
G_{ii}\ge\sum_{j\ne i}|G_{ij}|.
\]

其平方和分解直接给出 $G\succeq0$；同坐标下的不相交 shard 相加仍保持条件。该门只需有界 i128 加法/比较，不引入任意精度依赖，也不修改矩阵、投影或调整 $\lambda$。接收器同时检查样本 ID、维度、bias 的 $nQ^2$、first-moment 的 Q 整除和逐坐标幅度。原 ridge 的 $H\succeq n\ell QI$ 及精确残差界因此继续成立。

| 实际统计 | canonical 最小对角余量 / Q48 | 原本地坐标是否通过 |
|---|---:|---|
| ROG 的 384 行 | 95.75 | 是 |
| Colab 的 384 行 | 85.4375 | 否；最小余量为 -54.75 |
| 合并 768 行 | 222.0625 | 在共同坐标检查 |

这个对比实际说明了接收顺序：先按已声明的可逆映射精确还原共同坐标，再检查数值域。一般可逆换基保持 PSD，却未必保持对角占优。[完整证明、范围及反例](stats_only_import/theory/THEORY.zh-CN.md)

`25cd3427` 的 `head_sdd_compile` 接收两份真实统计经精确转换后的 Gram/RHS、ID 和同一 prior，**不接收原始行、生成 seed 或 consumer probe**。固定请求为 57,164 B。新全 crate **334 项通过、0 项跳过**；基线、非对称 Gram、非 SDD 三份冻结输入返回预定的 0/1/1。运行器 27 项核验全部通过，独立审阅随后完成 36 项精确读回。其完整 candidate 与先前实际 row-witness candidate 相同，摘要仍为 `8b8ae201…`；残差、32/32/36 的参数误差界和改动平方也完全一致。

新数值声明使用独立摘要域，合并摘要为 `3fc073d98e3e2553dd3dfbfb882679b097991407987eafb63ecc0cd1ae7308cc`，不会伪装成已从行构造的统计身份。此前七个 consumer 的结果通过完整候选对象相同而连接，本次没有重复执行 consumer。[运行记录](validation/native_sdd/VALIDATION.json)、[独立完整读回](stats_only_import/independent_native_readback/REVIEW.zh-CN.md)

SDD 是 PSD 的充分条件，有效但非 SDD 的真实 Gram 会被该受限入口拒绝。更进一步，PSD、幅度与 bias 条件并不保证声明能由同一批有限有界整数行实现。例如 n=1、零 feature 均值却正 feature 平方和的 SDD 声明仍会被接受为凸二次型，却不能来自那一行数据。因此数值正确、行可实现性、数据来源、ID 所有权与隐私分别保留自己的条件；摘要不能补上这些事实。代码中的相应接受反例与原 peer 的重新哈希造假均完整保留。

## 5. 异构 Cell 如何真正合并

维度一致不足以保证可合并。对有真实可逆仿射关系 $x_k=L_kz$ 的附加 bias 特征，本地统计变成规范坐标时必须使用

\[
\bar G_k=L_k^{-1}G_kL_k^{-T},\qquad
\bar T_k=L_k^{-1}T_k.
\]

全局先验 $W_0$ 与共同度量 P 下，直接解为

\[
W_*=(\sum_k\bar G_k+P)^{-1}(\sum_k\bar T_k+PW_0).
\]

局部先求解也可等价，但必须携带曲率，且度量变为 $P_k=L_kPL_k^T$、先验变为 $U_{0,k}=L_k^{-T}W_0$，各先验份额之和为 1。直接平均局部权重、在非正交变换后继续使用同一个各向同性正则、或每个分片重复加入完整 prior，都会求另一个问题。

本轮 Colab 实际核验了 **24 个不同目标、96 个分片配置、792 次统计合并顺序、1,584 次局部解/曲率合并顺序、1,440 次预测对照**；独立原始行 oracle 与聚合参数的最大差精确为零。另有 13 个拒绝控制、4 个错误方法/信息丢失反例、4 个近似对齐界。云与本地科学结果逐项相同，分母没有被当成独立模型数。

任意非线性异构 encoder 不具备这个保证。比如把 x=±1 都变成 x²=1，会丢失符号；后续共享哈希、共识或编程语言不能恢复该信息。实际对齐需要已知构造，或独立量化误差及适用域。完整推导和源码见 [affine_transport](affine_transport/AFFINE_THEORY.zh-CN.md)。

### 实际 ROG/Colab 分片交换

本轮另行冻结并完成了三个真实执行阶段：ROG 生成自己的 384 行及本地矩；Colab 只接收这份统计，生成自己的 384 行并合并求解；最后 ROG 只读取两份实际统计包独立求解。Colab 使用带平移的非正交仿射坐标，各自输入包不包含另一角色的 seed 或原始行。最后 ROG 阶段也没有任何 seed 或行生成调用。

两个实际宿主使用相反的接收顺序，却得到完全相同的 3,794 B 规范候选：n=768，9 个含 bias 特征，3 个目标，$\lambda=1/16$，同一个非零 prior，精确 normal residual 为 0。候选 SHA256 为 `a60a6fb871c65f27b35a694d6a1b901801f3e5e5ae472594d4ee6964ae6a3ff5`。审阅端另用原始行独立重算全部 Gram/RHS 和 27 个参数，结果逐有理数相同；没有把原始行发送给两个求解 worker。[协议](peer_round/PROTOCOL.zh-CN.md)、[实际包 oracle](peer_round/actual_oracle/results.actual.json)、[最终 ROG 独立回收](peer_round/PEER_FINAL_ROG_AUDIT.json)

这是一轮同一操作者协调的物理两宿主有限实验，有控制面中继和共同冻结契约。数据是合成的，任务固定在一个二次目标；参与组织独立性、真实训练隐私和生产采用仍是另外的条件。七种重复/陈旧/缺失/内容错误按预定规则被拒绝；重新计算哈希的合法形状 Gram 造假依然被接受并改变参数，这个反例完整保留。

计时和字节另按实际边界核算：从第一个 durable controller 创建到最终 ROG 产物核验，观测跨度为 **1,816.251 s**；它包含冻结、审阅与 SSH/读回中断，且跨控制器/工作区时钟未经校准。相同 ROG 时钟从首 worker 开始到末 worker 结束为 **1,624.872 s**。Colab 的科学核心为 0.2719 s，ROG 最终科学核心为 0.03386 s；这些数值不能替代前述完整观测跨度。两份统计 JSON 合计 55,634 B，三阶段 package/manifest/summary 产物合计 146,419 B；没有测量所有 SSH、HTTP、TLS、base64 和重试的 WAN 字节。[原始口径](validation/peer_round/CONTROL_SPANS.json)

固定预训练特征上的闭式联邦 ridge 已有正式先例：[Fed3R，ICML 2024](https://proceedings.mlr.press/v235/fani-24a.html)。本项目的新增工作应放在实际 Hepta 数值/版本/采用边界及受限异构条件上，不能把闭式读出本身作为全新通用训练算法。

本次还核对了 2026 年正式发表的相关方法，作为后续对照设计依据。以下对照用途是本报告的设计判断，论文自身的实验不被转记为 Hepta 的结果。

| 正式来源 | 方法中的相关结构 | Hepta 对照需要回答的问题 |
|---|---|---|
| [SpineFL，ICML 2026](https://proceedings.mlr.press/v306/cao26a.html) | 每层共享必需 backbone，动态部分按激活选择子模型 | Cell 共享多少表示，才能保持语义一致并利用硬件异构？ |
| [FedDR-LoRA，ICML 2026](https://proceedings.mlr.press/v306/fang26v.html) | 区分 LoRA 的局部特征投影和全局聚合部分，并处理噪声 | 直接块求解与局部表示适应相比，是否在同噪声和同参数预算下改善未来任务？ |
| [去中心化在线凸优化与压缩通信，ICML 2026](https://proceedings.mlr.press/v306/yang26cu.html) | 邻居 gossip、误差补偿，理论显式依赖压缩质量和网络谱隙 | 聚合节省的数值字节能否抵消拓扑、同步与一致性的完整代价？ |

这些方法也说明，共同坐标、可共享部分及网络代价需要进入具体算法，而不能用“细胞”“反向边界”或“去中心化”名称替代。

## 6. Hepta Neuron 的解析结构能补什么

固定 HCSN 源码的 `_flow` 同时计算状态、event count 与 active occupancy。其矩阵为

\[
A=\begin{pmatrix}Q&R\\0&0\end{pmatrix},
\]

右上 reward 块使整个增广矩阵不再是保守 Markov 生成元。旧的状态尾界不能直接套用。

本轮从上三角幂结构推导，对方向 $E=\dot Q$、$D=\dot R$ 和 $v=\dot p$，状态、累计 reward、reward 对 Q 的方向导数分别需要不同的 Poisson 尾指标。在保守情形，单步核心项分别为

\[
\Pr(K\ge N+1),\qquad
h\|R\|\Pr(K\ge N),\qquad
\tfrac12h^2\|E\|\|R\|\Pr(K\ge N-1).
\]

一般有限增长情形使用 $c=\max(1,\|I+Q/\lambda\|_\infty)$ 和倾斜 Poisson 权重。对重复 raw augmented 子步，还显式支付旧累计量被保留质量乘子缩小的项；另外推导仅依赖初值范数的全局先验界，以及共享计划下非交换分段矩阵的有序扩展。

首轮 Colab 已完成并核对 **86 个 binary64、18 个高精度、4 个尖锐等式和 5 个非法计划拒绝**。其中 54 个生成元案例按固定 HCSN 算法转录；名义 reset=1.2，没有冒称重放全部原神经元偏移或整网模型。细阶组的累计 reward 最大误差约 $2.394\times10^{-10}$，reward 方向最大误差约 $1.405\times10^{-11}$，其余原始误差和阈值完整保留。

矩阵指数方向导数与 differentiated uniformization 是既有方法；本轮补的是实际非保守 reward 结构和多子步误差项。[Al-Mohy 与 Higham，SIAM J. Matrix Anal. Appl. 2009](https://doi.org/10.1137/080716426) 提供正式 Fréchet 导数背景。

这些解析方向可以支持小参数块的敏感度计算。HCSN 的完整路径还包含 QVI root、有限体积离散、移动网格 remap、reset、写入及跨 Cell 消息。局部矩阵导数正确并不自动给出整条参数链；网格结点的非光滑性和离散计划切换必须另行处理。

详见 [主推导](reward_uniformization/THEORY.zh-CN.md)、[多子步推导](reward_uniformization/GLOBAL_SUBSTEP_THEORY.zh-CN.md) 和 [首轮云产物](validation/cloud_affine_reward/README.zh-CN.md)。主核返回的是精确算术截断界的浮点评估，不能把比较余量称为机器误差的严格包围；独立机器包围增量另行记录，不回改冻结云源。

新增全局协议的实际 Colab 结果也已读回并独立复核：96 个固定高精度问题和 1 个非交换分段问题，另含其中 24 个标量尖锐检查；最大 raw excess 约 $1.044\times10^{-90}$，低于预先冻结的 $10^{-75}$ 高精度比较余量。非交换例的有序传播与平均生成元近似相差约 0.08480，与颠倒次序相差约 0.18155。数据、协议、manifest 和日志共六件原产物均通过原字节/SHA 校验。不过原七件收集合同中的 `global_tail_check.py` 先报内容不符、后返回 404，原请求仍未 `COLLECTED`，原因尚未确定。科学结果的可复核性与这一运行生命周期缺口均完整记录在 [独立复核](reward_uniformization/global_cloud_readback_review.json) 和 [部分回收证据](validation/cloud_global_tail/PARTIAL_ARTIFACT_VERIFICATION.json)。

### 严格舍入增量

独立的 [区间参考](interval_oracle/THEORY.zh-CN.md) 把每个 binary64 输入按实际位模式解释为精确有理数，使用有理 Taylor 级数与几何余项形成指数上下界，再从 Poisson CDF 下界形成全局截断尾上界。有限增广多项式与方向递推采用向外区间；原 NumPy 核的实际输出与多项式区间的精确有理距离，加上截断尾，给出真实矩阵作用的总误差上界。

在文档明确的 IEEE 基本运算/相邻浮点语义下，这个计算包含舍入误差。独立入口检查 gradual underflow，并拒绝所检出的 FTZ/DAZ 行为；守卫不替代对整个硬件的形式证明。当前域是最多 12 状态、2 个 reward 通道和固定有限计划的小规模参考。

七个固定问题、40 个区间四则和 6 个有理指数细化检查通过；完整 Fraction 多项式是严格独立对照，140 位矩阵指数只作额外诊断。名义 10 状态 HCSN 问题的本地总上界分别为：状态 $\ell_1$ $4.620\times10^{-15}$ 以下、状态方向 $9.194\times10^{-16}$ 以下、reward $\ell_\infty$ $1.388\times10^{-15}$ 以下、reward 方向 $9.507\times10^{-17}$ 以下。精确输出值及十六进制浮点表示保留在原结果中。

同一冻结科学源码已在另一可用 Colab 资源上执行并正式 `COLLECTED`；88,833 B ZIP 的 16 个成员全部通过原字节/SHA 校验。九项原 criteria 均通过，25 项独立读回检查用返回的精确 Fraction 记录重算了基本四则、有限多项式距离和标量舍入关系。云端 HCSN 总上界依次为 $4.64690753195\times10^{-15}$、$9.19217615499\times10^{-16}$、$1.38790365715\times10^{-15}$、$9.50620363670\times10^{-17}$。NumPy 版本造成两个输出 word 的末位变化，相应界也如实变化，没有要求跨环境逐位相同。[独立读回](interval_oracle/cloud_readback_review.json)

原科学请求未产生 provider 执行，等待中到期为 `EXPIRED`；恢复控制操作曾被其他工作持有的账户锁挡住，未干预该工作。后续采用新的明确 fallback 身份执行同一源码，保留原到期请求和全部控制记录。成功 fallback 的资源已确认释放；核心资格 wall 1.8083 s、外层 worker 2.4650 s 与控制面时长分别记录。[运行和回收](validation/cloud_interval/CURRENT_STATE.zh-CN.md)

另一个标量问题直接观察到纯截断界漏掉机器误差：截断尾已经很小，实际状态误差仍为 $1/4503599627370496$。首次六例中“必然出现舍入误差”的额外预期失败也保留，新增不可精确表示的目标后才得到七例协议。参考核更慢，不把这个结果作为训练加速；完整 HCSN 离散化、QVI、reset 和参数到生成元映射的误差仍需各自建立。

## 7. 从静态候选到带记忆的参数路径

对真实已知的有限线性耦合动态

\[
z_{k+1}=A_kz_k+\sum_jB_{k,j}u_{k,j},\qquad y=Cz_H,
\]

完整传播给出 $K_{k,j}=C\Phi(H,k+1)B_{k,j}$。定义
$G=\sum K_{k,j}R_{k,j}^{-1}K_{k,j}^T$。硬目标 b 可达当且仅当 $b\in\operatorname{range}G$；可达时，唯一最小能量控制是

\[
u_*=R^{-1}K^TG^\dagger b.
\]

软终端误差权重的逆为 $\Sigma\succ0$ 时，唯一解是

\[
u_*=R^{-1}K^T(G+\Sigma)^{-1}b.
\]

这给出 Cell 控制槽的可加 Gramian 分解和恢复公式，保留 optimizer memory、不可写坐标和耦合顺序。它是经典方法的项目化推导与核验，已有 PFT/LQ 结果继续保留原归属。

六个固定有理数问题中，四个硬目标可达、两个硬目标不可达，六个软问题均精确满足原始方程。它们以实际逐步递推、完整 KKT、原始 Hessian 与后向协态独立核对；测试成本 R 为每槽正标量组成的对角矩阵，终端 Σ 含非对角例。两虚拟 Cell 的 12 种合并次序中，8 种有两个非空分片，4 种是零通道下的加零恒等。故意遗漏下游传播产生精确非零终端残差，不能把本地参数贡献直接当全局终端贡献。

这六个问题已通过 HeptaRuntime 在 Colab 独立执行并达到 `COLLECTED`。22,663 B 原始 ZIP 的 11 个成员逐一校验，外层运输 worker、内层 worker、资格源码和协议均与冻结身份一致；云与本地完整结果仅 execution 字段不同。核心计算 CPU 0.0201 s、wall 0.0211 s，外层 worker 约 0.1512 s，这些是有限核验成本。[云回收记录](validation/cloud_reachability/ARTIFACT_VERIFICATION.json) 和 [独立审阅](reachability/CLOUD_REVIEW.json) 保留了完整依据。

随机系统还要指定允许的终端分布和能量。有限相对熵路径律不能把参考分布的零测连续终点变成概率一事件；标准 Brownian bridge 的精确点终端控制能量有对数发散。离散答案的正概率事件可以有有限 KL 的条件路径律，但仍需证明给定参数化与通道能实现它。完整条件、证明及数值范围见 [可达性推导](CONTROL_REACHABILITY.zh-CN.md) 与 [核验协议](reachability/PROTOCOL.zh-CN.md)。

### 近似系数如何影响真正的边界解

本轮继续补齐了 [从逐段算子误差到参数边界解误差](reachability_perturbation/THEORY.zh-CN.md) 的条件链。给定每段真实 A/B 与近似系数的有效算子界，先按有序乘积递推下游误差，再求白化后的整体控制设计 $F=KR^{-1/2}$ 误差 $\varepsilon$ 和自由终端误差 $\eta$。初态传播产生的 $\eta$ 被显式保留。

对 soft 目标，令实际候选为 $\widetilde w$，近似 normal residual 的上界为 $\rho$，$f\ge\|\widehat F\|_2$、$s\ge\|\Sigma^{-1}\|_2$。定义

\[
\gamma=\rho+s\left[\varepsilon\|\widehat F\widetilde w-\widehat b\|_2+
(f+\varepsilon)(\varepsilon\|\widetilde w\|_2+\eta)\right].
\]

真实目标在白化控制坐标中的强凸性给出

\[
\|\widetilde w-w_*\|_2\le\gamma,
\qquad 0\le J(\widetilde w)-J(w_*)\le\gamma^2/2.
\]

再通过真实参数选择矩阵，把控制误差传到实际参数终端。hard 目标需要满行秩的最小奇异值下界超过扰动界；仅有某些非零奇异值的间隙，甚至保持 rank，都不足以保证同一个目标继续可达。两个有理反例分别保留 rank 增加和目标值域旋转。

四个固定有理问题首次执行全部通过，并完成 root 对完整证明/源码的独立审阅。含误差问题中 soft 实际参数差约 0.01427，上界约 0.04821；hard 实际差约 0.004014，上界约 0.29981，保守性如实保留。本补充使用本地精确有理核验，没有额外云重跑。一个单方向 JVP 的误差仍不能替代所有方向的算子界；完整非线性网络还需要有效轨迹区域和非线性余项。[独立审阅](reachability_perturbation/ROOT_REVIEW.zh-CN.md)

### 非二次终端目标与最优参数路径律

进一步给出一种不依赖二次终端损失的明确可解结构。已知参数编辑的参考路径律 P、初始 checkpoint 和终端损失 Φ，设 $g=\exp(-\Phi/\beta)$ 且 $0<\varepsilon\le g\le1$。在同初态的路径律上，

\[
\mathcal J(Q)=E_Q\Phi(\Theta_T)+\beta D_{\rm KL}(Q\|P),\quad
\frac{dQ_*}{dP}=\frac{g(\Theta_T)}{E_Pg(\Theta_T)},\quad
\mathcal J(Q)-\mathcal J(Q_*)=\beta D_{\rm KL}(Q\|Q_*).
\]

它选出唯一最优路径律和终端参数分布。这个经典 Gibbs/KL 控制结果以及旧仓库的 Cole–Hopf、Gaussian bridge 工作，在 [新补充的理论来源](finite_boundary_control/THEORY.zh-CN.md) 中分别标明。数据端点指定的是 Φ，已知参考动力学与初态提供另外的结构。

有限参数状态图上的反向势满足 $\partial_t h+Ah=0,h(T)=g$，最优跳率为 $A^*_{ij}=A_{ij}h_j/h_i$。若参考 Cell 独立，且 g 有已知 R 项 product 分解，则每个 Cell 的局部半群作用后仍可按相同分解合成 h。共同 snapshot 下发送局部势值、计算排己 product，即可恢复实际联合控制速率。O(KR) 是此分解下的标量计数；R、数值精度、状态数和消息一致性仍须计入。

本轮实现的参数值是每 Cell 的 {-1,0,1}，终端输出为非线性 AND/OR，参考为三状态连续时间链。在间隔 log2 上用真实谱投影得到精确有理 semigroup。六例首跑中，**27,810 条观察路径、1,677 个消息包、2,236 条瞬时有向边、175 个含零 factor 包**全部满足规定的精确恒等式；十种非法或陈旧消息输入均拒绝。随后独立读回的 13 个总检查、每例 14 项检查全部通过。[实际结果和复核](finite_boundary_control/README.zh-CN.md)

三个关键推广条件也有具体结果。其一，同输入期望输出的提升精确为 $(1-\varepsilon)\operatorname{Var}(f)/Z$，但另一输入取决于协方差；六例的另一输入响应均下降。其二，加入固定跨 Cell 耦合后，独立参考下的旧公式产生真实非零势差和终端分布差。其三，两条最优向右跳率分别为 2 和 3/2 的例子无法由一个共享 birth 参数实现。它们分别定位了保留任务信息、参考独立性和可写控制族的要求。

该模型是参数编辑图；HCSN 的电位/相位状态图不能直接替代它。把解析神经元用于这条路径，需要具体构造可编辑参数状态及实际可写控制，再证明终端势表示和计算成本适合目标模型。

## 8. 当前真实模型与完整成本证据

旧结果属于原任务的重要证据，本轮保留其来源和科学含义。

**单输入真实大模型：** 最新 PFT 研究支线保存的 Pythia-70M/T4 实验有 70,426,624 个参数，并对 6,577 个新前缀、119,512 个 token 做过实际前向。条件 cone 的 rank 0/4/16 三臂均为训练 64/64、新改写 0/64；Q24 单输入臂新改写 9/64，并改变了 61/128 个负例初态。使用 cohort 的 64/64 额外使用了同批信息，不能当单输入成功。这表明“端点可拟合”尚未解决新任务泛化。[原 R1 结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/R1_RESULTS.zh-CN.md)

**真实两宿主读出：** 旧 n=268、d=512、q=46 分片 ridge 对中央解相对差约 $4.558\times10^{-13}$，真梯度残差约 $7.910\times10^{-12}$。它使用完整 hidden states 和 parent gaps，观测条件强于只有文本端点；两机持有完整训练 NPZ。包含控制与恢复的观测跨度约 1,853.852 s，不构成训练速度优势。本轮没有使用 Mac。[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6b6cb63eeefb81cce3a7f1e1be4f62664fca62d3/qualification/pft-single-input-20261213/distributed_ridge/RESULTS.zh-CN.md)

**完整成本已有负结果：** R18 的 sparse 与 tiered gate 两组实验在宽度 8/256 下，中位完整 CPU 基线/新方法比值分别为 0.949/0.957 和 0.971/0.959。它们数值一致，但这些冻结比较中新方法中位数更慢。R19 条件成本分析不新增模型质量样本。原始 JSON 与逐项口径见 [去中心化审计 §4](audit/DECENTRALIZATION_AUDIT.zh-CN.md)。

因此下一轮效率目标必须包含：特征产生、统计/敏感度计算、真实传输、求解、验证、失败重试、候选装载，以及达到相同下游质量所需的所有工作。一个毫秒级内核或一次成功云调度都不提供这个结论。

## 9. HIA 与 Chain 应放在哪个位置

HIA 已经完成过实际整数计算：同一个 17,952 B ELF 在 ROG/ai395 上有 600 次 partial MAC 和 300 次最终合并，900/900 成功；独立重算了 153,600 个整数乘积。wide finalizer 也有 2,837 个正常样例与 12 个越界 trap 的记录。这些是已有可复用成果。

同一记录中，ctypes 算术时间和为 5.329 ms，而部署到最终观察跨度约 794 s，两者口径不同，不能作为训练速度比。它提示需要常驻 worker、批量计算和完整成本计量。当前 256 项 partial MAC 也不能覆盖总 Gram 积累的所有 i128 数值范围。

对本轮目标，HIA 的直接用途是保持数值、布局、版本、溢出和拒绝行为一致，再选择已经支持的 profile 生成代码。它不提供缺失的观测，不消除参数不唯一性，不使任意非线性网络变成闭式可解。

Chain 适合在已有明确 owner/版本/结果语义下记录必要交接与采用。把每个高频训练更新都放进共识，需要另有成本依据。当前有限 Cell 工作复核还会重新算具体矩阵工作，不能假定验证成本很低；执行正确也不等于未来任务收益、经济工作量或开放网络独立性。

本轮没有修改新加的 HIA 分支、现有交易程序或模型当前运行状态。研究代码、数学核和运行产物通过独立研究分支保存。

## 10. 通信的明确成本条件

对原生 feature width 64、action width 16，附加 bias 后 d=65，dense i128 Gram/RHS 固定部分为

\[
16(d^2+dq)=84,240\text{ B}.
\]

精确去重还保留所有样本 ID：65,536 个 32 B ID 至少为 2,097,152 B，未计编码与容器。当前完整通信量不能称为与样本量无关。

若比较同为 i64 表示的 64 个特征和 16 个目标，原始数值行为每样本 640 B；仅比较数值 payload，dense moments 到每 worker 132 行后才较小。双方都须计入适用的 ID、协议、签名、故障和编码开销。这是结构计数，不是 WAN 测量。

可以研究 owner 预先分配且独立可验证的不相交 shard/epoch，减少显式 ID 传输。但必须证明新的分配语义，不能删除 ID 后继续宣称保留原去重保证。异步网络还需要重复、陈旧版本、掉线重入与一致采用的实际实验。

本轮随后完成了一个满足该前提的具体增量：双宿主共同契约已经从包外固定 epoch、role、offset、count，原验证器要求每个 ID 恰好属于这一确定分配。因此可在传输表示中省略重复的 ID 列表，在接收端从已固定字典完整重建，再检查原整包摘要并调用原验证器。对正确原包，完整字节的往返恒等式由字段相等直接证明。

| 真实输入包 | 原完整 JSON | 无损编码 JSON | 减少字节 |
|---|---:|---:|---:|
| ROG 的 384 行统计 | 27,804 B | 2,072 B | 25,732 B |
| Colab 的 384 行统计 | 27,830 B | 2,098 B | 25,732 B |

九个预定拒绝控制通过，两个真实包恢复后与原完整包逐字节一致，原验证器的规范矩也完全相同。这个 codec 只在审阅宿主资格执行，已冻结双宿主基线仍发送原包。恢复和检查仍需要 O(n) 的 ID 工作；单次 encode/decode 约 5.6–7.1 ms，未计输入加载、模块加载或写盘，也不是稳定吞吐或完整网络成本。共同契约分发、部署、归档和调度继续单列。[无损编码与结果](allocated_id_codec/README.zh-CN.md)、[独立核心审阅](allocated_id_codec/ROOT_REVIEW.zh-CN.md)

## 11. 剩余工作与实际关闭口径

| 问题 | 本轮达到的状态 | 原目标尚需的内容 |
|---|---|---|
| prompt/参数初态、答案/utility 变量混用 | 已按最新有效原稿纠正 | 后续算法沿同一变量类型建模 |
| 单对端点唯一恢复一般历史全权重 | 无条件命题不成立 | 选择可识别模型类、增加观测，或明确先验选择 |
| 已合并原生统计到 head 候选 | 行见证与受限 SDD 的无行输入均实际执行；同目标完整候选一致，全 crate 334 项通过 | 更一般 PSD、真实数据 owner 与下游任务 |
| 明确整数输入盒的全行输出范围 | 已实现并通过真实 consumer 测试 | owner 的真实服务域覆盖及任务评价 |
| 已知可逆仿射 Cell 的精确聚合 | 推导、参考实现、Colab 核验闭合 | 任意未知非线性 encoder 的对齐/信息充分性 |
| 非保守 reward/JVP 截断误差 | 单步、多步、有限分段推导与核验完成；严格机器包围在本地及 Colab 通过并独立读回 | 全 HCSN 参数链和离散化误差；另保留全局尾实验原收集缺件 |
| 带记忆线性控制通道的边界选择 | 明确可达判据和硬/软直接解；六例精确核对 | 非线性、随机、未知系数下的相应算法与质量 |
| 近似线性系数到实际边界误差 | 有序传播、soft 参数/目标误差与 hard 间隙条件已完整推导；四例精确核对 | 真实全模型系数误差、轨迹有效域和非线性余项 |
| 真实大模型新输入质量 | 沿用原 R1 证据，仍未解决 | 新冻结数据/参数范围与强基线，保留失败与全部成本 |
| 物理两宿主分片与一致求解 | 三阶段实际完成，两端候选与原始行 oracle 精确相同 | 独立组织、生产采用与物理故障恢复 |
| 真实去中心化效率和采用 | 局部数值等价和无损载荷编码已验证 | 同质量完整训练成本、真实网络成本、原子采用与故障处理 |
| 开放 Chain 的有用工作结算 | 既有有限工作复核与账本存在 | 当前 readiness 明示未完成的网络/经济/采用条件 |

历史 57 项清单当时只有 16 项局部关闭、41 项保持开放。本轮新增结果按自己的范围登记，不把三四个有限模块改写为旧 41 项全部解决。执行状态和机器可读阻塞项会随实际产物补充；未取得的真实收益或运行回执保持未取得。

研究方向的优先级是清楚的：继续建立**结构明确的参数块直接求解 + 解析 Cell 状态/敏感度 + 同目标可归并统计 + 真实消费评价**。提升表示与跨 Cell 机制的工作必须进入任务实验；反复求同一个已经精确的读出，不能修复表示丢失的信息。

## 12. 复现与运行证据

原生接口通过 `just test` 按仓库工具链验证，精确仿射、reward、全局尾与可达性各有固定协议、源哈希、原始输出和独立审阅。首轮 Colab 外层任务源 SHA256 为 `552c5d043fe1c1660a6b400e0b6ee3e6293b72200e437ba956bd5d7bc25fdaab`，原始 ZIP SHA256 为 `823e3d9ff2176429623111938ede97f8e3ec77ba21d6a96470301a8b039b6028`；root 独立核对 24 个归档成员以及四份科学源文件与冻结版本相同。

所有时长仅按实际测量范围报告。本轮执行持续进行源码审计、推导、实现、审阅和实验；没有创建按小时续研任务，也没有用一个长时间无人处理的实验代替研究。持续 20 小时是用户要求的工作长度，本报告不会把尚未发生的时间或尚未解决的完整目标写成已经完成。
