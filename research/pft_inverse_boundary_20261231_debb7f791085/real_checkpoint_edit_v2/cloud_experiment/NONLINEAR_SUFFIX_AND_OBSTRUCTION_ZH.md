# 必要范数下界与可复用的实际非线性后缀

本推导对应固定 checkpoint、固定 tokenizer、七分类输入及 eval 模式。结论的范围由可编辑端口决定；一个端口失败不等于整个模型不可能。

## 1. 与优化器无关的必要条件

保存的选择特征为 $h_{ij}$，正确选项为 $y_i$，父行权重为 $w_0=W_{\rm base}+B_0A_0$。要求 margin 为 $\gamma$，预先固定数值容差 $\epsilon$，实数约束是

$$d_{ij}^{\top}\delta\ge b_{ij},\quad d_{ij}=h_{iy_i}-h_{ij},\quad b_{ij}=\gamma-\epsilon-d_{ij}^{\top}w_0.$$

若 $\|\delta\|_2\le\rho$，Cauchy–Schwarz 给出 $b_{ij}\le\rho\|d_{ij}\|_2$。因此任一 $b_{ij}>0$ 且 $b_{ij}^2>\rho^2d_{ij}^{\top}d_{ij}$ 排除这一行空间内全部允许改动；加入保护约束只会缩小可行域。

实现先用浮点数挑选一个约束，再将其中储存的 FP32 数值转换为精确二进制有理数，重算父 adapter 乘积、特征差、内积和平方不等式。严格不等式由整数运算确定，与 SVD 秩阈值和 SLSQP 终止状态无关。未找到该不等式不证明可行。

这里的范数是实数有效行增量的范数。FP32 两次 adapter 乘法、加法与合并权重范数另由原始 Torch 路径复核。未纳入完整舍入界时，该不等式不证明 FP32 程序无可接受输出。

## 2. 一次完整前向支持后续非线性端口研究

实际 scorer 为 LayerNorm、第一线性层、GELU、末行线性层。固定 encoder 和 LayerNorm，记第一层输入为 $u$，父 preactivation 为 $a$，末行输入为 $h=\operatorname{GELU}(a)$。第一层 adapter 只改变前四行，记为 $S$。其实数表达为

$$a'_S=a_S+(B'_1A'_1-B_1A_1)u,\quad h'_S=\operatorname{GELU}(a'_S),\quad h'_{S^c}=h_{S^c}.$$

保存完整 $u$、四维 $a_S$、完整 $h$，以及第一层前四行的 base weight/bias 和 adapter，就保留这一组端口研究所需信息。实际运行仍使用 base linear 加两次 adapter linear；合并矩阵乘法不能冒充 FP32 原路径。复算先与实际完整 forward 的储存输出比较。

PRICE logits 改变后，top-1、top-1/top-2 差和归一化熵也变，并进入 action head。每个候选因此还需复算 action 后缀，检查保护样本的 logit 漂移与 PRICE/ACT argmax 翻转。

每个父模型新增 $49\times7\times768$ FP32 输入张量和 $49\times7\times4$ preactivation 张量；后者只有 5,488 字节。其余 764 维由已有完整 post-GELU 特征保留。逐文件和总字节仍须通过原私有云输入合同。

## 3. 联合编辑的输出变化上界

精确 GELU 为 $g(x)=x\Phi(x)$，$g'(x)=\Phi(x)+x\phi(x)$，$g''(x)=(2-x^2)\phi(x)$。全局 Lipschitz 常数可取 $L=\Phi(\sqrt2)+\sqrt2\phi(\sqrt2)$。第一层有效矩阵改变 $E$、末行改变 $v$ 时，单个选项满足

$$|s'-s|\le\|v\|\|h\|+L(\|w_{0,S}\|+\|v\|)\|E\|_F\|u\|.$$

证明：将差分写成 $v^\top h+(w_{0,S}+v_S)^\top(h'_S-h_S)$，使用 Lipschitz 性和 Frobenius 范数界。两个竞争选项可以相加取得必要变化上界。近似 GELU、FP32 运行或 encoder 改动须增加对应项。联合 rank-two 因子和非线性端口仍需独立求解，不能由末行凸规划直接推出。

## 4. 参数场、Hepta Neuron 与 HIA

输入与期望输出给出端口约束；父权重、隐藏状态、编辑空间、保护条件和预算共同确定逆问题。它们没有单独唯一确定整个未知大模型的 parameter field。

Hepta Neuron 节点可分担约束、矩阵统计和候选复核，但父权重、特征版本、保护空间与全局预算必须一致。局部候选相加不自动保留其他节点的保护条件。物理多节点运行、通信量、重试、验证成本和质量都需实测。

HIA 可承载确定性布局、受限端口操作、成本记录和原矩阵复核。语言和运行时有助于执行与组合，不能补出缺少的可辨识信息，不能把数值失败或编译通过改写为研究目标成立。
