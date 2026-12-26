# 同一 SwiGLU 单元三切片修改：精确局部交互与九臂实验的解释边界

## 结论与证据身份

三处修改作用于同一中间单元的 gate 行、up 行及 down 列，因此可以在固定输入下写出完整的七项交互展开。这给出可审查的结构解释；八子集实验则测量这些结构经过剩余网络、逐 token 解码和固定评分器后的实际结果。局部恒等式本身不证明任务改善，也不构成全局最优权重规划。

本文不增加 forward、backward、激活抓取、搜索或目标选择，不修改已冻结 V3 协议。实际结果只能由 V3 已冻结的九臂执行产生。

架构依据为 Hugging Face 的 [Qwen2 实现 v4.57.3](https://github.com/huggingface/transformers/blob/v4.57.3/src/transformers/models/qwen2/modeling_qwen2.py)。经 GitHub 原文件接口读取，该文件为 21,623 B，Git blob 为 `262e03cb1568dad0c9b2d027fa8ebdc36301b88b`，SHA-256 为 `08742a7c82a8713bc22f632f01c97b7eca3ef0e947180e7d6c9beec4897c4ff8`，与 V2 云端 `MODULES_BEFORE.json` 记录的实际导入文件一致。原件及接口回执保存在 [source_pins](source_pins/)。具体修改支持、臂顺序和评分器以 [冻结协议](../PROTOCOL_FROZEN.json)、[worker](../source/icl_replay_worker.py) 及 [稀疏参数实现](../source/sparse_support.py) 为准；科学源码身份已由源审查包固定。

## 1. 固定输入下的七项恒等式

令同一单元的输入为 $h\in\mathbb R^{896}$，原 gate/up 行为 $g^\top,u^\top$，原 down 列为 $d$。设 $a=g^\top h$、$b=u^\top h$、$\phi=\operatorname{SiLU}$。该单元对 MLP 输出的贡献为

$$q(h)=d\,\phi(a)b.$$

冻结补丁对三切片的增量分别为 $\delta g,\delta u,\delta d$。定义

$$\delta a=\delta g^\top h,\qquad \delta b=\delta u^\top h,\qquad A=\phi(a+\delta a)-\phi(a).$$

全补丁的局部输出差满足精确的实数代数恒等式

$$\begin{aligned}
q'(h)-q(h)={}&dAb+d\phi(a)\delta b+\delta d\phi(a)b\\
&+dA\delta b+\delta dAb+\delta d\phi(a)\delta b\\
&+\delta dA\delta b.
\end{aligned}$$

按 V3 的 gate/up/down 位序，七项分别对应 $G,U,D,GU,GD,UD,GUD$。该式完整保留了 SiLU 非线性，$A$ 没有用一阶导数近似。若只报告三个单独修改而省略四项交互，就无法由单独结果推出全补丁结果。

在固定 token 序列的 teacher forcing 下，本次修改全部位于第 14 层 MLP，前置计算不依赖这些切片，所以同一位置进入该 MLP 的 $h$ 在这些候选间保持相同。自由生成一旦产生不同 token，后续位置的输入序列与 $h$ 会随之不同，不能把整段生成差异当作单个固定 $h$ 的上述展开。即使输入相同，后续网络和离散解码也不保留局部输出的加法分解。

上述等式讨论实数运算。FP32 的求和顺序、舍入及近似 kernel 需要按实际机器输出核对；本文不把实数恒等式称为逐字相等证明。V3 的支持外参数保护和每臂回滚另有原字哈希与保存切片验证。

## 2. 稀疏梯度臂实际优化的量

令 $z=\partial L/\partial q$ 为真实 teacher-forced 损失通过全部后续网络回传到该局部贡献的梯度，则该单元的局部链式法则为

$$\begin{aligned}
\nabla_g L&=(z^\top d)\,b\,\phi'(a)h,\\
\nabla_u L&=(z^\top d)\,\phi(a)h,\\
\nabla_d L&=z\,\phi(a)b.
\end{aligned}$$

这些公式说明三个切片相互影响：例如 down 列改变了传向 gate/up 的系数。但 $z$ 本身依赖当前权重、所有监督 token 和后续网络，不能从三个局部向量单独求出。V3 使用实际 Qwen 全网络反向传播，并没有用此局部公式替代真实训练。

冻结实现只有三个各 896 元素的 FP32 叶参数；通过 `index_copy` 构造有效矩阵，再由 `functional_call` 计算真实模型。这样优化支持确为同一组 2,688 个标量，基座参数冻结且无 `.grad`。实际密集有效矩阵、激活、中间梯度与完整反向传播仍消耗内存和计算，不能把成本写成“仅 2,688 参数的计算”。固定 32 步 Adam、学习率 0.01 只是一条预注册梯度基线，不能代表所有传统训练方法的最优结果。

监督目标仍为相同 train16 的首个规范答案。实现先确认完整输入 token 序列具有完全相同的 prompt token 前缀，然后仅对真实答案 token 计算交叉熵；字符长度不能代替这一边界检查。

## 3. 八子集端到端差分到底证明什么

对某个固定样本和格式，令 $y(S)\in\{0,1\}$ 为只施加切片集合 $S\subseteq\{G,U,D\}$ 后，按原冻结作者评分器得到的正确性。对每个非空集合定义基线处的有限差分

$$c(S)=\sum_{T\subseteq S}(-1)^{|S|-|T|}y(T).$$

有限集合上的求和消去给出

$$y(T)=y(\varnothing)+\sum_{\varnothing\ne S\subseteq T}c(S).$$

因此保存全部八点后，七项差分与任意子集的重建都无需新增 forward。对相同 114 个样本逐行计算后再求和，仍保持精确整数关系。实现已经用全部 256 种八点布尔函数作独立离线代数核对；这项资格没有运行模型，也不替代真实消融。

这里的 $c(S)$ 是相对空补丁锚定的离散结果差分，并非在所有其他切片背景上平均的主效应；它也不是上述连续局部输出的七项向量。符号相同只表示因素集合相同。正确性可因前缀评分接受条件或解码阈值而跳变；原生成必须与差分一同保留，才可区分内容改变与评分边界改变。

本次 114 条样本已在 V2 曝光，全部格式及全部九臂预先固定。结果用于同一暴露样本集上的描述性对照；不能拿观察到的最优子集再称作未经选择的测试成绩。V3 不以这些结果选学习率、步数、支持位置或新的补丁。

## 4. 可用于约束规划的上界及其限度

对 $\phi(x)=x\sigma(x)$，有

$$|\phi'(x)|\le 1+1/e=:L,\qquad |\phi(x)|\le |x|.$$

理由是 $|x|\sigma(x)(1-\sigma(x))\le |x|e^{-|x|}\le 1/e$。因此

$$|A|\le L\|\delta g\|_2\|h\|_2,\qquad |\delta b|\le\|\delta u\|_2\|h\|_2.$$

令 $B=|b|$、$F=|\phi(a)|$、$E=|A|$、$U=|\delta b|$，三角不等式给出

$$\|q'-q\|_2\le \|d\|_2(EB+FU+EU)+\|\delta d\|_2(F+E)(B+U).$$

若 $h=\operatorname{RMSNorm}(v)$ 且缩放向量为 $\gamma$、维数为 $H$、$\epsilon>0$，则实数范数满足 $\|h\|_2\le\sqrt H\|\gamma\|_\infty$。这些界可用于筛除明显超出局部扰动预算的候选；界通常较松，而且单独控制该层扰动不能保证下一 token 不变、PPL 改善或任务准确率提升。

对应 Hepta 的原生权重编辑规划，可以把解析结构先转成明确约束，再要求最终浮点执行验证状态、Reset、双通道、Belief 与风险一致价值控制的实际不变量。低方差方向本身不能代替严格保护约束；局部扰动界不能代替 NDU 全局收益验收。本次九臂实验提供的是一个真实模型、同参数支持、可回滚的测量实例，不把单元定位或穷举八点包装成 AI 已自主理解完整内部电路。
