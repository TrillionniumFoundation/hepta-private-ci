# 从固定 critic 到真实 decoder 参数更新

当前实际拟合更新的是条件矩 critic；Qwen decoder 和 encoder 保持冻结。本节给出下一层参数训练应满足的概率与目标契约，不把拟合 critic 写成训练了大模型。以下推导属于 `NDU_SEMANTIC_BRIDGE_ZH.md` 的 B5 在有限受约束生成过程中的特化，固定 κ>0、外部任务评价和模型版本的一次参数更新。概率梯度采用既有 score-function/REINFORCE 原理 [1]；低秩更新采用既有 LoRA 参数化 [2]，本节的任务是明确本项目目标、分布与执行版本的连接。

## 1. 结构 mask 与采样截断需要分开

给定可见输入 x 和已生成 token 前缀 h，令 A(x,h) 为 FSA 准许且可以完成的 token 集合。A 由输入可见字节、固定 tokenizer 和结构规则决定，与训练参数 θ 无关。当前长度证明给出至多 n+1≤64 个 token，其中只有完整长度之后才允许 EOS。因此合法完整 token 路径构成一个有限集合；它很大，但采样和梯度推导不要求枚举这个集合。

若训练分布定义为固定温度 τ>0 下、在整个 A 上归一化的 softmax，

\[
\pi_\theta(k\mid x,h)=
\frac{\exp(\ell_\theta(k;x,h)/\tau)}
{\sum_{j\in A(x,h)}\exp(\ell_\theta(j;x,h)/\tau)},\qquad k\in A(x,h),
\]

且所有合法 logit 有限并对 θ 可微，则在每一个固定合法前缀上，支持与 θ 无关且概率严格为正。对合法终端路径 z，

\[
p_\theta(z\mid x)=\prod_t\pi_\theta(z_t\mid x,z_{<t}),\qquad
\nabla_\theta\log p_\theta(z\mid x)=\sum_t\nabla_\theta\log\pi_\theta(z_t\mid x,z_{<t}).
\tag{T1}
\]

有限合法路径使逐项求导有直接依据。浮点 softmax 下溢、非有限 logit、不同采样与回放实现仍需实际处理和记录；实数公式不证明某个 GPU kernel 的位级结果。

本轮推理实验使用固定 top-k=20、top-p=0.8。其截断集合可能随 θ 改变，不能直接把它称为上面参数无关支持的训练分布。在没有支持变化的局部参数区域可以计算相应分段梯度；跨截断边界的目标一般不再满足全局光滑条件。

最小例子：两个合法 token 的 logits 为 (θ,0)，top-k=1，总质量分别为 (1,0)。除 tie 点外，采样为确定性，CE 对 θ 是在 0/1 之间跳变的阶梯函数，局部 score 梯度为零。它不能靠该局部梯度从错误的一侧移动到正确一侧。改为整个合法集合的 softmax 后，正确 token 概率 \(p=\operatorname{sigmoid}(\theta/\tau)\)，指数目标

\[
Z=(1-p)+pe^{-\kappa},\qquad
Z'=\frac{e^{-\kappa}-1}{\tau}p(1-p)<0
\]

对所有有限 θ 均有明确定向梯度。这个解析例子说明为什么下一轮训练应单独冻结实际采样分布，而不是无说明地沿用截断推理的似然。

## 2. 优化全局指数目标，不用局部 token 奖励冒充终端质量

在固定有限训练集上的输入分布 \(\mu\) 上，终端联合任务质量为 Q(x,z)，真实路径费用为 C(x,z)。首次可执行版本可取已冻结的 token 价格乘实际已选输出 token 数；墙钟成本独立实测，不把它的参数依赖省略后仍称已优化墙钟目标。先假定 Q、C 作为离散终端函数均有限且不显式依赖 θ，令

\[
R(x,z)=Q(x,z)-C(x,z),\quad
w(x,z)=e^{-\kappa R(x,z)},\quad
Z(\theta)=E_{x\sim\mu,z\sim p_\theta}[w(x,z)].
\]

净 CE 为 \(V(\theta)=-\log Z(\theta)/\kappa\)。在正、有限 Z 的域上，最大化 V 与最小化 Z 的最优参数集合相同；二者梯度相差负的尺度因子，故最小化 Z 的下降方向也是最大化 V 的上升方向：

\[
\nabla Z=E[w\,\nabla\log p_\theta],\qquad
\nabla V=-\frac{\nabla Z}{\kappa Z}.
\tag{T2}
\]

Q 可以包含所有已要求模态的终端质量、最差模态、跨模态一致性和不可完成惩罚，只要事前固定并实际从输出评价。逐 token 局部 reward 不能未经回报等价证明替换这个联合终端函数。离散 byte/音频/图像质量不必本身对 θ 可微；其影响通过轨迹概率梯度传播。

若质量、价格、偏好状态或形成费用显式依赖 θ，则需要恢复
\(-\kappa E[w\nabla R]\) 这一项：\(\nabla Z=E[w(\nabla\log p_\theta-\kappa\nabla R)]\)。冻结外部评价可以避免训练过程中通过改变评价函数本身来增加分数，但它不替代原始 NDU 的独立偏好形成实验。

## 3. Monte Carlo 梯度的无偏边界

按声明的输入分布独立采样 x，再按当前同一个 θ 采样轨迹 z，\(w\nabla\log p_\theta\) 是 Z 梯度的无偏估计。这里无偏指精确采样及实数算术的条件期望，不能声称每一步都会提高真实 V。

用同一小批次的平均梯度除以其平均 w，得到的是随机比值；它通常不是 V 梯度的有限样本无偏估计。实现可以明确选择直接最小化 Z，或明确记录自归一化梯度的偏差，不把二者混称为同一无偏算法。

任何在当前动作前可见、并在求导时固定的 baseline \(b_t(x,h_t)\) 满足

\[
E[b_t\nabla\log\pi_\theta(z_t\mid x,h_t)\mid x,h_t]=0.
\]

因此从终端权重 w 中减去该 baseline 不改变梯度估计的期望；适当选择可以降低方差，任意 baseline 未必降低方差。若 baseline 使用当前采样动作或当前整条轨迹的结果重新拟合，再直接把它当作独立 baseline，需要另外证明相应条件；`detach` 只阻止自动微分，并不自动消除统计依赖。

对每个 x，在冻结的同一个 θ 下独立采样两条完整轨迹。记 \(s_i=\nabla\log p_\theta(z_i\mid x)\)，则

\[
\widehat g(x)=\tfrac12(w_1-w_2)(s_1-s_2)
\tag{T3}
\]

是 \(\nabla E[w\mid x]\) 的无偏估计。证明只需展开四项，利用两条轨迹条件独立和 \(E[s_i\mid x]=0\)。两条完全相同的 token 路径给出零梯度样本，可以如实保留；相同解码文本可能对应不同 token 分解、费用和 score，不能据文本相同断言样本梯度为零。配对轨迹若共享影响输出的随机数，则条件独立证明不再适用；不能把“相同 seed 便于比较”的评估习惯直接用于 T3 的两条训练轨迹。

## 4. 可执行训练的最小版本边界

下一次 decoder 训练需要保存以下同一更新的完整关系：更新前参数身份、独立采样种子、固定 tokenizer/FSA、合法 token 集合、实际完整 token 路径、终端质量/费用、回放的路径 log probability、梯度与更新后参数身份。采样与概率回放必须采用同一参数版本、温度、完整合法支持和模型行为；不能用更新后的 θ 回放后仍声称是 on-policy 梯度。

可先在冻结基础权重上训练一组明确的低秩参数，降低 checkpoint 与优化器状态成本。对固定线性层 \(Wx\)，使用 \(Wx+(\alpha/r)BAx\)；训练 A、B，固定 W。用固定种子非零初始化 A，一开始令 B=0 保持原函数，避免 A、B 同时置零导致两边梯度都为零。此参数化可用于更新 decoder 的条件分布；实际有效更新是否非零、分布是否变化仍须验证，非零 A 只解除两个因子同时为零的代数停滞。此训练范围是低秩输出参数，encoder 保持冻结。原生矩阵乘和定长形状可成为 HIA 后续实现对象；实际速度与数值一致性仍需要同版本测试。

采用已有 adapter 库时也要核对其 train/eval 行为。原始 loralib 的默认 eval 会将低秩增量并入基底，train 又撤销合并 [2]；若要保持基底张量身份不变并避免采样/回放版本混淆，应显式关闭这种自动合并，或将每一次合并后的有效参数身份纳入同一版本契约。

监督 warm start、继续监督、T3 全局指数目标及不更新控制应分别固定。超参数与停止规则用训练/校准数据决定，独立评估集只作最终比较。名义更新次数相同不代表 FLOPs 或时长相同；实际采样、回放、反向、优化器和 checkpoint 成本必须全部报告。

原始模型、外部质量、合法输出规则和完整失败结果都保留，才能区分“生成动作变好了”“策略更会停止了”和“统计口径改变了”。本文件是训练方法的解析接口；本轮尚未执行以上 decoder 参数更新，不把该推导记为模型训练完成。

## 已核对的原始来源

- [1] Ronald J. Williams (1992), *Simple statistical gradient-following algorithms for connectionist reinforcement learning*, Machine Learning 8, 229–256，[出版社 DOI 与摘要](https://doi.org/10.1007/BF00992696)。本文的有限生成推导在上文完整给出，不声称已读受限全文。
- [2] Edward J. Hu et al. (ICLR 2022), *LoRA: Low-Rank Adaptation of Large Language Models*，[作者官方实现与发表书目](https://github.com/microsoft/LoRA)。本节仅采用其低秩分解、冻结基底及显式 merge 行为，不把该仓的基准性能直接用于当前 Qwen/Hepta 任务。
