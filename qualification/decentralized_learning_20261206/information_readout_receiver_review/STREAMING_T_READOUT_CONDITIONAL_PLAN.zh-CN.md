# 将固定 T 读出编译为逐消息更新：条件推导、成本与 HIA 边界

状态：数学与编译计划；没有实现新的数值后端，没有执行新的拟合或留出实验。本文在接收端研究的拟合已经封存、独立留出尚未生成时形成，不改变该研究的任何候选、标准化、λ、选择规则或阈值。它讨论的是已冻结读出函数如何计算，不能充当新的模型效果证据。

## 1. 精确对象与信息边界

本推导仅针对接收端研究源码冻结 [35d9496f8ac5bf6a92db458d7eed7f0263a19159](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/35d9496f8ac5bf6a92db458d7eed7f0263a19159/qualification/decentralized_learning_20261206/information_readout_receiver) 的 T 视图。参考实现是 receiver.py 的 transcript_features/validate 与 trace_decoder.py 的 design/predict；不是任意 HCSN、任意到达顺序或任意线上消息格式的结论。

一次记录包含 40 个逻辑时步、2 个源端口、每包 3 个实际接收的 FP32 标量。T 的 320 个坐标为：

\[
j(t,s,c)=6t+3s+c,\quad j_m(t,s)=240+2t+s,
\]

其中 \(0\le t<40,\ s\in\{0,1\},\ c\in\{0,1,2\}\)。前 240 个坐标是 payload；后 80 个是实际 receipt 位。没有收到的 payload 槽必须是正零。一个收到但 payload 全零的包仍有 receipt=1，不能与未收到混同。

query 是接收端本地输入：t<30 时为 0；从 t=30 起固定为 -1 或 +1，直到终点。两个 query 分支各自已有训练后冻结的标准化与读出系数。终点输出可以使用此前实际接收的全部消息；它不允许提前获知 query，或使用源 marker、onset、width、事件种类、目标值、样本 ID。本文的逐消息形式不增加这些字段。

T 使用的 receipt 时序本身就是信息。稀疏策略的“144 B”最多是 12 个包的 3×FP32 payload 字节数，不是完整线上 wire 总量；端口、时步、代次、去重、任务边界和认证仍需表达。T 与 H/Z 的比较改变了接收端读出可访问的信息表示；即使没有目标泄漏，也不能把它描述成原来仅看 Z 的 8 参数头保持不变。

## 2. 先固定逐坐标数值语义，再做代数

对 query 分支 \(q\in\{-1,+1\}\)，令训练后冻结的 FP32 均值/尺度为 \(\mu_{qj},\sigma_{qj}\)，尺度由原实现下限 10^{-6} 得到。定义原参考实现的逐坐标映射：

\[
g_{qj}(v)=\operatorname{fl}_{32}
  \left(\operatorname{fl}_{32}(v-\mu_{qj})/\sigma_{qj}\right).
\]

这里 \(g_{qj}(v)\) 指实际产生的有限 FP32 数值，后面的代数先把这些数值作为实数处理。原标准化表、实际舍入方式与环境属于模型计算配置；不能在线重估它们。

定义
\[
d^0_{qj}=g_{qj}(+0),\qquad
\Delta_{qj}=g_{qj}(x_j)-d^0_{qj}.
\]
差值在本节是实数意义的差。若实现使用 FP64/定点相减，其舍入另外计入第 5 节。

不能直接把 \(\Delta\) 改成 \(x_j/\sigma_{qj}\) 后声称保持了原 FP32 函数。减法与除法的舍入使这个化简一般不成立。正负零的位表示也不由实数等式保存；若要求逐 bit 一致，必须另做该计算后端的确切守卫。

每次实际收包只改变其 3 个 payload 坐标和 1 个 receipt 坐标；未收槽保持 \(d^0\)。receipt 的 \(g(1)-g(0)\) 可以按 query/time/port 预先计算，payload 的 \(g(v)\) 在收到时计算。

## 3. T-affine 的逐消息恒等式

设已冻结的 FP32 head 系数为 \(a_{qj}\) 和 intercept \(b_q\)。定义其理想实数求和版本：
\[
F_q(x)=b_q+\sum_{j=0}^{319}a_{qj}g_{qj}(x_j).
\]
预计算
\[
c_q=b_q+\sum_j a_{qj}d^0_{qj}.
\]
若 \(\mathcal R\) 是本条记录的实际收到槽集合，则
\[
F_q(x)=c_q+
 \sum_{(t,s)\in\mathcal R}
 \left[
 \sum_{c=0}^2a_{q,j(t,s,c)}\Delta_{q,j(t,s,c)}
 +a_{q,j_m(t,s)}\Delta_{q,j_m(t,s)}
 \right].
\]

证明只需对每个坐标写 \(g(x)=d^0+\Delta\)，再利用未收槽的 \(\Delta=0\)。这是固定函数的稀疏展开；没有重新求权重、优化目标或训练隐状态。

它要求按实际 time/port 取系数，不能把所有包无区别相加。一般 \(a_{q,j(t,s,c)}\) 随 t/s 变化；丢掉这些轴会计算另一个函数。

在 query 尚未知时可并行维护两个累加器。只有实际收到 t=30 的本地 query，且合同保证以后不变，才能丢弃另一分支；否则保留两条直到终点。在原合同中无需保存整个 320 维 T，数学动态状态是两个实数累加器，外加协议状态。初始常数、全部系数和标准化表仍然存在，不能把动态状态变小计成模型参数消失。

## 4. 固定 RFF64 也可以展开，但 cos 和初始化不免费

原函数使用固定 FP64 投影 \(P\in\mathbb R^{320\times64}\)、phase \(\beta\)，以及固定生成规则。原实现先将已标准化的 FP32 z 转 FP64，做矩阵乘加与 cos，然后把 64 个特征转回 FP32，最后用 FP32 head 做预测。它是混合精度实现。

令 \(\alpha\) 为该实现计算 \(\sqrt{2/64}\) 得到的常量。在理想实数版本中：
\[
\theta_{qk}(x)=\beta_k+\sum_jP_{jk}g_{qj}(x_j),\qquad
\theta^0_{qk}=\beta_k+\sum_jP_{jk}d^0_{qj},
\]
\[
\theta_{qk}(x)=\theta^0_{qk}+
 \sum_{(t,s)\in\mathcal R}\sum_{j\in J(t,s)}P_{jk}\Delta_{qj},
\]
其中 \(J(t,s)\) 是该槽的四个坐标。若 raw-T 系数为 a、RFF 系数为 r，则
\[
F_q(x)=c_q+
 \sum_{(t,s)\in\mathcal R}\sum_{j\in J(t,s)}a_{qj}\Delta_{qj}
 +\sum_{k=1}^{64}r_{qk}\alpha\cos(\theta_{qk}(x)).
\]

所以每个 query 分支可维护 64 个 phase 累加器和 1 个 affine 累加器。终点只需计算选中分支的 64 次 cos，再做最终加权求和。这个实数恒等式不证明改写后与原 FP64 矩阵乘或 FP32 dot 逐 bit 相同；也没有消除 cos、模型初始化、标准化和最终 head 成本。

令 K 为该条记录实际收到的包数：

| 项目 | T-affine | T-affine+RFF64 |
|---|---:|---:|
| query 未知时的数值累加器 | 2 | 130 |
| query 已知后的累加器 | 1 | 65 |
| 两分支均更新的保守项数 | 8K | 520K |
| 终点 cos | 0 | 64 |
| 代次初始化的主要求和项 | 2×320 | 2×320×65 |

这些是标量项数量，不是指令数或 wall-time 测量。乘法、查表、舍入、事件分派、内存访问和校验还要计入。固定归一化的 receipt 差可以预计算；其余 payload 标准化仍需执行。

在本研究的 dense 策略中 K=80，不能使用 K≤12 的稀疏成本。对原 periodic8/rise1，每源最多 5 个周期包与 1 个额外事件包，重复时步按原策略合并，因此 K≤12；上表保守项数分别最多 96 与 6240。dense 的 RFF 项数上界是 41600。query 后可少更新一个分支，但实际节省应按每条记录发生时刻计数。

以 FP64 累加器计，130 个标量为 1040 B；这不含协议状态。固定 P 本身是 320×64×8=163840 B，phase 为 512 B。两分支 FP32 center/scale 为 5120 B；两分支 head 参数分别是 642 或 770 个 FP32 数值。公共 P 可共享或由固定种子重建，但分发、存储、生成和模型版本绑定不能在总成本中消失。初始化应在模型代次改变时重做；如果只处理少数 episode，摊销可能不划算。

## 5. 浮点与定点的误差预算

### 5.1 同一个理想函数，不等于同一计算顺序

将第 3/4 节的函数记为 \(F^\ast\)。原参考后端与新流式后端分别得到 \(F_{\rm ref}\)、\(F_{\rm stream}\)。一种可审计的方法是分别给出
\[
|F_{\rm ref}-F^\ast|\le B_{\rm ref},\qquad
|F_{\rm stream}-F^\ast|\le B_{\rm stream},
\]
于是
\[
|F_{\rm stream}-F_{\rm ref}|\le B_{\rm ref}+B_{\rm stream}.
\]

该方法必须纳入：标准化/差值误差、初始常数预计算、乘加顺序、P/β/权重的量化、cos 近似、FP32 特征转换和最终读出。将初始常数高精度算好可以缩小误差，却仍改变了参考程序的浮点路径；不能因为它“更精确”就冒充逐 bit 原函数。

### 5.2 一个明确的 RFF 上界模板

先假设使用同一组已冻结的系数，且所有量有限。令：

- \(e_A\)：流式 affine 部分相对于理想 affine 部分的总绝对误差，已含初始常数与坐标差值的误差。
- \(e_{\theta k}\)：第 k 个 phase 相对理想 phase 的总误差。
- \(e_{\cos k}\)：所用 cos 实现相对于精确 cos、在实际近似 phase 上的绝对误差界。
- \(e_{\phi k}\)：乘以 α 与 feature 转换的其余绝对误差。
- \(e_{\rm out}\)：最终 64 项组合与输出转换的其余误差。

由 cos 的全局 1-Lipschitz 性与三角不等式，
\[
|F_{\rm stream}-F^\ast|
 \le e_A+\sum_k|r_{qk}|
 [|\alpha|e_{\theta k}+|\alpha|e_{\cos k}+e_{\phi k}]
 +e_{\rm out}.
\]

若坐标差值误差界为 \(e_{\Delta j}\)，则 phase 误差可以再分成
\[
e_{\theta k}\le e_{\theta^0k}
 +\sum_{j\ {\rm updated}}|P_{jk}|e_{\Delta j}
 +e_{{\rm reduce},k}.
\]
如果 P、β、a、r、b 也换了表示，还必须追加各自的系数量化项；例如 phase 增加 \(\sum_j|\delta P_{jk}|\,|d_j|+|\delta\beta_k|\)，输出增加 \(|\delta b|+\sum_j|\delta a_j|\,|d_j|\) 等。不能只计算 payload 量化误差。

采用通常的有限数、无溢出、指定舍入与受控下溢模型时，可用
\[
\gamma_n=\frac{nu}{1-nu},\quad nu<1
\]
乘以相关绝对项和，约束串行乘加归约；保守地为 p 次乘法加法留 \(\gamma_{2p}\) 一类预算，并单列初值误差。具体界应对应实际实现，而非只看到 dtype 就假定其归约顺序。NumPy/BLAS 的归约、FMA、FTZ/subnormal 和 libm 的 cos 误差没有因为“FP32/FP64”标签自动获得统一证明。现有 T→H/Z 逐 bit 守卫也不认证尚不存在的流式 head 后端。

如果没有 cos 与算术后端的可证明界，只能报告独立检查样本上的实际数值偏差；不能把有限经验误差宣布为全域证书。

### 5.3 Q24 会引入额外表示问题

若某个有界 payload 使用最近舍入 Q24 且没有饱和，其输入绝对误差至多 \(2^{-25}\)。仅除以 10^{-6} 的最小标准化尺度，误差就可能放大到约 0.0298；后续系数与 phase 仍可能进一步放大。这个例子说明“24 位很多”不是完整误差论证。饱和、截断、符号、范围、尺度和比较边界需要单独合同。

已有 Q24 alias 结果同样适用：量化碰撞损失的信息不能靠后续 RFF、更多相同数据或闭式 head 恢复。用整数传输 FP32 位模式可以保存输入编码，但不等于 HIA 已具备 IEEE 浮点运算。

### 5.4 下游指标的精确有限样本关系

对同一组真实目标和同一批样本，令 \(d_i=\hat y_{{\rm stream},i}-\hat y_{{\rm ref},i}\)，\(\delta_{\rm rms}^2=n^{-1}\sum_i d_i^2\)。由 Cauchy–Schwarz，
\[
|\operatorname{MSE}_{\rm stream}-\operatorname{MSE}_{\rm ref}|
 \le 2\sqrt{\operatorname{MSE}_{\rm ref}}\,\delta_{\rm rms}
 +\delta_{\rm rms}^2.
\]
这不要求误差独立，但要求相同配对目标、有限误差和 n>0。它是计算误差传递界，不是未知分布的泛化保证。

若将来输出是多动作分数向量，且逐坐标误差≤ε，则原 top-1 与次高分数的间隔严格大于 2ε 时可保持 argmax。当前研究输出是标量回归；不能将此分类条件当作已经测得的结果。平局、近边界与原宿主安全门仍需原合同处理。

## 6. 可部署的 receiver transcript 需要版本化合同

线上实现至少要固定：

1. 数值 profile 与模型代次：payload 的含义/顺序/范围/单位，center/scale/P/phase/head 的完整版本承诺，以及本次 episode 不能跨代次切换。
2. 时间与端口：40 步逻辑 horizon、两个固定 port、消息属于哪一步；逻辑 tick 不能未经定义映成墙钟时间。
3. receipt 语义：只有实际交付的消息可以置位；一次槽至多消费一次。重复、未知端口、越界、旧 epoch、错误 profile 和不符合顺序的消息必须按预定规则拒绝或由已定义的接收层正规化，不能任意双计。
4. query 语义：t<30 未知；从 t=30 才可选分支；变化、缺失或提前注入均不能偷用标签补齐。
5. episode 完结：在规定 cutoff 后输出；不能回看下一条记录或使用未来源状态。若线上允许迟到/乱序，其 time/port 正规化和截止行为是新合同的一部分。
6. 认证与授权：profile digest 只承诺语义，不是独立 provenance、用户同意、训练 grant 或真实 usefulness。原 SourceSet、Memory current-cut、ModelUpdate、保留集与 FinalUse 边界不能用数值等价替代。

这些字段不会自动出现在目前实验的 payload 字节统计中。若接收端原来只公开 H/Z，把 T 或流式统计暴露给新 head 需要新 profile 与来源/授权绑定；不能复用 14 维 CalibratedDecision encoder 的 digest 来掩盖不同输入语义。

## 7. 当前 HIA 可以承担什么

本节只依据已读的外部 Hepta 固定版本
[0de5657a80f96b138525ac7ee9ce11712a83a10d](https://github.com/TrillionniumFoundation/Hepta/tree/0de5657a80f96b138525ac7ee9ce11712a83a10d)，不推断未检查的新版本或尚未调用的后端。

- [hia_opcodes.py](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/hepta/hia_opcodes.py) 的 scalar 集合是整数、bool、unit；资源包括 buffer/readbuf/mutbuf/chain。没有 f32/f64、tensor 或 cos 原语。
- [hia_program_native.py](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/hepta/hia_program_native.py) 的封闭类型/opcode/import 集也没有任意 libm 浮点调用。其 direct-linux-x86_64 profile 支持整数/布尔操作与 buffer 控制；源代码还含选定的同步 borrowed-byte foreign ABI。这属于源级能力，本文不据此宣称某一 live 部署开放该 ABI。
- [hia_program_runtime.py](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/hepta/hia_program_runtime.py) 确实执行 CFG jump/branch，因此不能说 HIA“没有循环”。
- 但是 [hia_static_budget.py](https://github.com/TrillionniumFoundation/Hepta/blob/0de5657a80f96b138525ac7ee9ce11712a83a10d/hepta/hia_static_budget.py) 的全资源/VM tick 静态界对 CFG cycle 拒绝为 unbounded；允许 CFG loop 的另一检查只证明 call-frame 深度，不证明 ticks、CPU、allocation 或 native stack。源码的 native qualification 字段也没有宣告 refinement、全语言 soundness、self-hosting 或 native quotas 已闭合。

因此现成 HIA 可以表达检查后的整数/布尔控制与带边界检查的 buffer 操作，适合描述端口/时步/receipt/代次合同。它不能被宣称已经原生执行本研究的 FP32 标准化、FP64 RFF/cos、FP32 dot 或 Ridge/SVD。

可能的后续路径是：固定 40×2 horizon 展开成有限 DAG；对系数和输入做明示范围证明后用 checked 整数算术；或者实现经过资格验证的软件浮点/定点和 cos。前者需要证明每个中间乘积/累加器都在实际整数范围内，不能用 wrap 算术冒充实数求和。后者需要舍入、范围规约、近似误差、异常值与成本证明，不能因为整数位运算足以模拟某种运算就声称现成软件内核或速度优势。

## 8. 最小编译与验证次序

这些是将来的具体工作边界，本次没有执行：

1. 只从封存的选中 head、固定标准化与 RFF 参数导出 data-only coefficient/time/port 表。保留完整输入 hash 与 source commit；不得读取新的 holdout 来改变函数。
2. 生成两类明确不同的数值 profile：保留参考稠密归约顺序的 parity profile，或允许重排且带误差预算的 streaming profile。前者可能仍需物化网格，后者不能冒称 bitwise。
3. 为 streaming profile 计算常数、phase 初值、实际最坏项数/数值范围与误差界；cos 未认证时标注经验资格的边界。静态范围不满足即拒绝，不能用无记录的截断恢复。
4. 在新 profile 冻结后检查零包、零 payload 但 receipt=1、两端口同一步、最早/最晚合法包、query 到达前后、重复/错误代次，以及与 reference 的确切数值差。此工作不修改当前已冻结的研究或其验收门槛。
5. 单独计量模型初始化、每消息更新、最终 cos、wire framing、模型表存储与实际机器 wall time。只有确认相同函数或已声明误差、相同任务质量与完整成本后，才能讨论计算优势。
6. 数值资格之后，仍需真实来源接入、训练/使用授权与保留/效用评估。计算函数的流式化不证明多个 cell 自动形成有效 circuit，也不证明更多用户必然改善模型。

本文提供了可被实现和否证的计算路径：若原 T 读出确有可迁移信号，可以在不增加目标信息的条件下尝试减少每条记录的物化与重复稠密计算；若 T 本身不能满足独立质量门槛，编译优化不会补回缺失的信息或函数能力。它不替代正在封存的独立留出评价，也不将闭式固定基底读出提升为“零 BP 的完整 foundation model 训练”结论。
