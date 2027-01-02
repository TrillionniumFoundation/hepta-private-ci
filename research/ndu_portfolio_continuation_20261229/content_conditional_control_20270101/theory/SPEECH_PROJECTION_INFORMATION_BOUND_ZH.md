# 实际 speech 输入投影的信息边界与读出实验的解释

## 1. 对象、来源与去重

本文分析当前 `HCSNSpeech` 的实数计算模型：4096 点有界 PCM、64 点分帧、每帧 `64 → 32` 仿射输入投影、两层宽 32 的 HCSN，以及最后有效帧的 128 个 boundary/ready 状态。它给出固定编码器的信息边界，不是当前数据集存在碰撞的实测结果，也不否定整个 HCSN 模型族。

实际源码与本轮解析读出共同绑定 [SOURCE_FREEZE.json](../../analytic_speech_readout_20270101/SOURCE_FREEZE.json)，SHA-256 为 `9915839bf3ce1bb8ac491863471ef4de5962fa853928d27b72334f088e941474`。已完整读取的依赖为：

| 源路径 | 字节 | SHA-256 |
| --- | ---: | --- |
| `natural_inputs/speech_reconstruction/speech_models.py`（相对于 NDU continuation 研究目录） | 4981 | `704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344` |
| `tools/hcsn/direct_stem_20261227/upstream/model.py`（相对于仓库） | 13012 | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` |

源码先将有效长度外的样本归零，再逐帧调用 `stem.input_projection`。所有 block 的 normalize、drive、time、gate、out 和 renewal 状态只依赖投影后的序列及共同初态。speech decoder 只读取最后有效帧两层的 `b` 与 `ready`，没有 raw waveform skip，也不接收 lengths。`HCSNStem` 的调试 cache 仍保存 raw `inputs`；以下“轨迹相同”专指投影后的神经计算和状态，不声称 raw cache、输入文件、内容摘要或 owner 身份相同。

去重范围为本地已装配研究 Markdown 的关键词检索，以及 GitHub 仓库索引的 `核空间`、`nullspace`、`不可辨识`、`input_projection`、speech/bottleneck 组合检索；索引返回固定树 `ced150c0a4682253541e6557a59d66e485e83534`。未在这些命中中发现本 64→32 speech 投影、有效长度 mask 与 PCM MSE 的下述具体推导。这不是所有历史分支的不存在证明；本地全树 `git grep` 因未下载的 promisor blob 停止，未将其算作完成的全树文本审计。

已有相关结果的范围如下：

- [Cell 路由信息边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ced150c0a4682253541e6557a59d66e485e83534/qualification/cell_circuit_route_20261208/ROUTING_BOUND.zh-CN.md) 已证明仅看同一表示的路由不能取得完整任务信息 oracle，并明确未证明实际 Qwen 表示发生碰撞。
- [HCSN 主架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ced150c0a4682253541e6557a59d66e485e83534/research/hcsn_foundation_20261227/ARCHITECTURE.md) 已讨论 32 维输入列空间产生的参数不可辨识方向及浮点边界；那是另一形状的模型和另一种不可辨识对象。
- [既有编辑方法审阅](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ced150c0a4682253541e6557a59d66e485e83534/research/wsp_causal_scope_hcsn_20261220/study/literature_review.md) 已指出缺失状态信息不能靠头编辑制造。

本增量将一般信息边界落实到已冻结的 speech 输入路径，并给出约束下一读出实验解释的 MSE 分解；使用的是标准线性代数和条件期望恒等式，不宣称新的普遍数学定理。

## 2. 固定有效长度下的投影等价类

固定有效长度 \(L\in\{1,\ldots,4096\}\)，只讨论前 \(L\) 个有效样本，其余按 mask 归零。设 \(r=\lceil L/64\rceil\)，第 \(j\) 帧有 \(k_j\) 个有效样本，\(1\le k_j\le64\)、\(\sum_jk_j=L\)。实际固定投影为

\[
W\in\mathbb R^{32\times64},\qquad b\in\mathbb R^{32}.
\]

令 \(W_j\) 为 \(W\) 的前 \(k_j\) 列。对有效样本向量 \(x\in\mathbb R^L\)，有效帧 embedding 满足

\[
E_L(x)=P_Lx+b_L,\qquad
P_L=\operatorname{diag}(W_1,\ldots,W_r). \tag{1}
\]

有效帧以后只有共同 padding 所产生的 embedding。令 \(T_L(x)\) 为所有帧、所有层的 boundary/ready 状态轨迹，\(S_L(x)\) 为实际送往 decoder 的最后 128 个状态。固定参数和初态时，源码定义确定映射

\[
T_L(x)=\Psi_L(E_L(x)),\qquad
S_L(x)=\pi_L(T_L(x)). \tag{2}
\]

**命题 1。** 若 \(P_L(x-x')=0\)，则实数模型中

\[
E_L(x)=E_L(x'),\qquad T_L(x)=T_L(x'),\qquad
S_L(x)=S_L(x'). \tag{3}
\]

任意只读取 \(S_L\) 的确定 decoder 都对二者输出相同重建；只读取完整投影后轨迹的 decoder 也不能区分这对输入。

**证明。** 偏置抵消，式 (1) 给出 embedding 相等。第一层每帧的 normalized input、drive/time/gate 系数及共同初态相同，所以 scan 递推的每个 `b`、`ready` 相同，输出 residual 也相同。将相同输出传给下一层重复论证，得到全部层、全部帧的状态及输出相等。相同 \(L\) 选择同一最后有效帧，故 decoder 输入相同。即使批量程序算出了所有 padding 帧，这些帧的 embedding 与后缀初态也相同。证毕。

不必假定 \(W\) 满行秩。准确的核维数为

\[
\dim\ker P_L=\sum_{j=1}^{r}(k_j-\operatorname{rank}W_j)
\ge\sum_{j=1}^{r}\max(0,k_j-32). \tag{4}
\]

每个完整 64 点帧至少贡献 32 个连续核方向。\(L=4096\) 时维数至少为 2048；\(L>32\) 时至少有一个非零核方向。对于 \(L\le32\)，仅凭该形状不能断言存在非零核。

在连续 PCM 松弛中，若 \(x_0\) 位于有效幅度盒的内部，取任意非零 \(v\in\ker P_L\)，就有足够小的 \(a>0\)，使

\[
x_+=x_0+av,\qquad x_-=x_0-av \tag{5}
\]

都在幅度盒内、长度相同、输入不同，但满足式 (3)。核方向依赖当前 \(W\)；端到端编辑 \(W\) 会改变等价类，不能将旧 \(v\) 当作编辑后仍保留的方向。

## 3. 同表示的共同 MSE 下界

对式 (5) 的输入，任意上述 decoder 输出同一个 \(y\)。仅计算前 \(L\) 个有效样本，有精确恒等式

\[
\frac{\|y-x_+\|_2^2+\|y-x_-\|_2^2}{2L}
=\frac{\|y-x_0\|_2^2}{L}+\frac{a^2\|v\|_2^2}{L}
\ge\frac{\|x_+-x_-\|_2^2}{4L}. \tag{6}
\]

所以至少一个输入的 MSE 不小于右端。等概率抽取两输入时，任意只看该表示的 decoder 的期望 MSE 都不小于右端，输出中点 \(x_0\) 达到不受模型类限制的最小值。若两输入概率为 \(p,1-p\)，对应条件均值给出的最小风险是

\[
\frac{p(1-p)}{L}\|x_+-x_-\|_2^2. \tag{7}
\]

给 decoder 增加与真实输入身份条件独立的随机数也不会降低期望下界：条件于其随机数仍可应用平方误差分解，再取期望即可。若额外变量携带区分二者的信息，观测状态已经扩大，同表示前提不再成立。

这证明固定投影不能在整个连续幅度盒上无损重建；不证明当前语音分布的误差下界等于某个已知正数。分布层面的数值需要同一表示下实际目标的条件变异，不能用训练损失大、decoder 差或输入维数高代替。

## 4. 实数核不自动给出 int16 合法碰撞

实际输入是有限 int16 网格，式 (5) 的 \(v\) 和 \(a\) 则是实数。非零实数核不保证盒内存在足够小、所有坐标都是合法网格差的核向量。即使保存权重为有理数，某个整数核向量的最小尺度也可能超过两合法输入的最大差。

一个显式反例说明维数推理的限度。取

\[
W_*=[2^{-16}I_{32}\;I_{32}],\qquad
(q,q')\in\{-32768,\ldots,32767\}^{32}\times
\{-32768,\ldots,32767\}^{32}. \tag{8}
\]

它是秩 32 的 64→32 投影，有 32 维实数核。若两整数输入投影相同，每坐标都满足

\[
\Delta q_i+65536\,\Delta q'_i=0,
\qquad |\Delta q_i|\le65535.
\]

所以 \(\Delta q'_i=0\)，继而 \(\Delta q_i=0\)：该投影在整个有限 int16 盒上仍是单射。共同除以 32768 的 PCM 归一化不改变结论。这里两个系数还是精确二进有理数；该例说明逻辑边界，不是当前训练权重。

精确实数等式 \(Wv=0\) 也不自动给出 Torch GEMM 在目标 dtype、归约顺序和硬件上的逐位相等。近似 SVD 的小奇异值或近似零 residual 不等于精确代数核。实际 int16 碰撞、数值舍入和数据分布失真须分别验证；本文没有生成、搜索或执行当前模型的碰撞实验。

## 5. 最后输出层、末态、轨迹与 embedding

令固定 \(L\) 下的输入 \(X\) 有有限二阶矩。记 \(E=E_L(X)\)、\(T=T_L(X)\)、\(S=S_L(X)\)。当前 decoder 在最后输出层之前还计算一个 64 维特征

\[
Z=\tanh(A(2S-1)+d).
\]

9915839 的解析 ridge 固定该 \(Z\)，仅改最后一层矩阵/偏置。它没有优化所有读取 \(S\) 的 decoder，更没有编辑投影 \(W\)。原模型的表示关系是

\[
\sigma(Z)\subseteq\sigma(S)\subseteq\sigma(T)\subseteq\sigma(E).
\]

对任意表示 \(Q\)，不限制 decoder 函数类时的最佳 MSE 为

\[
R^*(Q)=\inf_D\mathbb E\frac{\|D(Q)-X\|^2}{L}
=\frac1L\mathbb E\operatorname{tr}\operatorname{Cov}(X\mid Q),
\]
\[
R^*(Z)\ge R^*(S)\ge R^*(T)\ge R^*(E). \tag{9}
\]

对其中相邻的任意 \(Q=f(Q')\)，差距精确为

\[
R^*(Q)-R^*(Q')=
\frac1L\mathbb E\|\mathbb E[X\mid Q']-\mathbb E[X\mid Q]\|^2. \tag{10}
\]

**证明。** 展开
\(X-D(Q)=(X-\mathbb E[X\mid Q])+(\mathbb E[X\mid Q]-D(Q))\)。条件期望令交叉项为零，得到最佳值。对嵌套 sigma 代数再用同一正交分解即得式 (10)。

因此，任一固定最后读出 \(D(Z)\) 的总体风险可精确拆为

\[
\begin{aligned}
R(D)={}&[R(D)-R^*(Z)]
+[R^*(Z)-R^*(S)]\\
&+[R^*(S)-R^*(T)]
+[R^*(T)-R^*(E)]+R^*(E). \tag{11}
\end{aligned}
\]

五项都非负，分别对应当前特征上的输出函数/拟合限制、固定 decoder 第一层的信息压缩、末态压缩、状态轨迹相对 embedding 的压缩、encoder 本身的条件失真。它们不是由当前有限实验已经估计出的五个数。

式 (9)–(11) 只针对固定 \(L\)、固定分布和无函数类/拟合预算限制的 oracle。混合长度时须显式条件于 \(L\)，或重新推导实际 mask 加权目标，不能用平均 \(L\) 替换。实际 decoder 不接收长度，允许条件于 \(L\) 的 oracle 至多提供更宽松的诊断下界。有限数据上若表示全不同，无约束函数还能记住所有样本，因此人口分布的条件失真不等于有限训练集上的可记忆误差。

这给出三种不同实验问题：

1. 固定 \(Z\) 改最后输出层，检验原头是否还有可取得改善。当前 atanhsurrogate ridge 属于该范围，其 surrogate 最优也不等于 \(R^*(Z)\) 或 NDU 全局最优。
2. 声明新状态、读出和预算后，分别读 \(S\) 或 \(T\)，检验固定第一层或末态压缩是否额外丢失有用信息。oracle 次序不保证有限样本、正则、tanh、验证选择下的实际拟合更好。
3. 若限制来自 \(E\)，只依赖 \(E\) 的更多深度、轨迹记录或计算时间仍无法区分式 (3) 的输入。需要更充分 encoder、合法内容通道或新观测，并重计状态、计算与后继条件律。

轨迹读出最多利用投影之后已存在的信息，不绕过式 (6)。一次头拟合不成功也不证明编码信息不足；目标、样本、正则、函数类和分布变化仍可能解释负结果。本文没有依据尚未读回的 9915839 科学结果选择下一实验。

## 6. 对初值架构与动态 NDU 的限定含义

将初始已知输入编码为完整 \(E\)、context、初始神经状态和读取指针，仍能形成扩充初值上的自主演化。以上只说明这个特定 \(E\) 忽略了哪些连续输入差；不否定扩充初态架构，也不证明固定短 latent 已是原任务充分统计量。

若后续控制仅观察相同的投影后历史、共同的时钟和资源状态，没有新的区分性内容输入，则耦合同一控制器随机数后，每步动作、状态和读出也相同。证明按时刻归纳：相同观测历史给相同动作，相同转移给相同后继。执行 checkpoint 的 PRNG 状态用于恢复实现，不能免费揭示真实输入身份或未来外部噪声。

若新控制器另读 raw 内容、文件身份、length、侧信道或新观测，必须把这些真实可见变量加入条件状态再判断。调试 cache 留有 raw `inputs` 不等于原 decoder 已使用它；新 decoder 若实际读取该通道，也不能继续称为同一个 128 状态读出合同。

NDU 可以在声明信息和动作集合内优化输出、计算与停止，却不会恢复已排除的观测信息。改 encoder、轨迹读出或逐模态质量门会改变模型类或可行域，需要新成本、训练和实际验证；本推导不能单独推出 validation/test、全模态语义质量或全局 NDU 上的收益。
