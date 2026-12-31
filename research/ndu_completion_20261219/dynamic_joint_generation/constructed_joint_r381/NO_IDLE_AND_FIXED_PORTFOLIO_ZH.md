# NDU 控制目标：无变化等待与固定模型组合

本稿承接 joint source 包 e046e35d6230be43972d13039ba6c589a25a9547、Bellman 包 56b6af50a93f109f1651d6ddb818d11a3da21da3，以及原 training_implicit_ndu.py（6473 B，SHA256 b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f）。以下是数学推导；没有改动已冻结实验的 H、费率、数据或结果。

## 1. 无变化等待条件

保留原算子
\[
H(x)=(1+\delta\rho)x+\delta\lambda\log\cosh x,\qquad
F_p(Y)=\mathbb E_pY-\beta\delta(\sqrt{1+\operatorname{Var}_p(Y)/\delta}-1).
\]
设 \(\delta>0\)，H 在相关区间严格递增。对不改变输出与快速状态的确定性等待，后续标量 x、该事件费用 \(c\ge0\)、继续率 r 给出
\[
I_c(x)=H^{-1}(x-c+\delta r).
\]
**命题 1。** 在 H 的定义域和像内，
\[
I_c(x)\le x \iff r\le\rho x+\lambda\log\cosh x+c/\delta.
\]
证明：两边作用严格递增 H，再移项；反向同理。等号条件也相同。

若 \(\rho\ge\lambda\ge0\)、\(x\in[-B,0]\)，则
\(f'(x)=\rho+\lambda\tanh x\ge0\)。因此所有 \(c\ge c_{\min}\) 的统一充分条件为
\[
r\le-\rho B+\lambda\log\cosh B+c_{\min}/\delta.
\]
当 −B 与最小费用均可取时，这也是统一必要条件。更保守且无需超越函数求值的充分条件是
\(r\le-\rho B+c_{\min}/\delta\)。
这是一项目标合同条件，不是自动修改现有费率的建议；物理时长、状态费用变化时须用真实对象重新应用条件。

## 2. 当前默认参数允许纸面上的等待增值

确定性 00 的默认 MAC 费用为零；它消耗 tick 却不推进输出。原参数
\(\delta=1,\rho=.02,\lambda=.005,r=-1/64\) 满足
\(\rho-\lambda/2>1/64\)，包括这些 Python binary64 常量的精确有理值。
由 \(\tanh t\le t\)（t≥0）积分得 \(\log\cosh1\le1/2\)，故
\[
H(-1)\le-1-\rho+\lambda/2<-1-1/64,\qquad I_0(-1)>-1.
\]
输出相同，递归值仍可提高。原因是负终值的时间偏好和继续成本的相对标度；它不是实际样本质量提升，也不直接证明实现错误。

新实验须分别保留终端 MSE、00/STOP/推进选择、费用和递归值。00 不能删除或称为 STOP：STOP 使用当前终值，00 经过继续 H 变换。mandatory encoder/setup 之外是否允许不启动编码器的 STOP，是独立动作合同。当前 11 状态、14 继续边的比较保持原 H/r；数值 H 仍是原 80 步 binary64 例程，严格向外 H 区间资格仍待完成。

## 3. Merton 类比的可求解部分

固定输入条件、theta、费用合同和外生同事件 law。设标量收益向量 \(R\in\mathbb R^M\)、随机费用 C，组合为
\[
Y_\alpha=\alpha^\top R-C,\quad
\mu=\mathbb ER,\ \Sigma=\operatorname{Cov}(R),\
\kappa=\operatorname{Cov}(R,C),\
v_\alpha=\alpha^\top\Sigma\alpha-2\alpha^\top\kappa+\operatorname{Var}C.
\]
此处组合同事件标量价值或合法同类输出暴露。不同形状的图像和波形不能直接相加；不同模态须进入明确联合终值效用。用户给定的模态重要性不能作为模型可自行调低的偏好，否则可改偏好而非改善输出。

令 \(\psi_\alpha=\sqrt{1+v_\alpha/\delta}\)、\(q_\alpha=\Sigma\alpha-\kappa\)，有
\[
F(\alpha)=\alpha^\top\mu-\mathbb EC-\beta\delta(\psi_\alpha-1),\quad
\nabla F=\mu-\beta q_\alpha/\psi_\alpha,
\]
\[
\nabla^2F=-\beta\Sigma/\psi_\alpha+
\beta q_\alpha q_\alpha^\top/(\delta\psi_\alpha^3).
\]
**命题 2。** 对 \(\beta\ge0,\delta>0\)，F 关于 alpha 凹。若 \(\beta>0\) 且 Sigma 在可行切空间上正定，则严格凹。

证明：Cauchy–Schwarz 给出
\((d^\top q_\alpha)^2=\operatorname{Cov}(d^\top R,Y_\alpha)^2
\le(d^\top\Sigma d)v_\alpha\)。
代入得
\[
d^\top\nabla^2F\,d\le-\beta(d^\top\Sigma d)/\psi_\alpha^3\le0.
\]
故非空紧凸可行集合上存在该固定模型子问题的全局最优；严格凹时唯一。在通常约束资格下可用 KKT 核对活动约束。后接同一严格递增 H 逆与共同继续率不改变 argmax。增加确定性凸费用 \(c(\alpha)\) 时，由 F 的现金平移性质，目标减 \(c(\alpha)\) 仍凹。

## 4. 与完整大模型的接合

凹性要求 action-conditional law、收益向量和成本关系固定。编码器、HCSN 状态、decoder、采样律、未来状态随 theta/控制变化时，一般不保留该凹性。固定模型组合子问题可全局求解，不等于整个非凸网络训练已经全局求解。

控制器随机选一个动作，与确定性持有多个有外生联合风险的暴露，是不同运算。当前所有 FixedMask 与共同单调 F/H 下，额外动作抽样本身没有最优值优势；真实生成/评价不确定性和协方差仍可产生内部最优组合。该 law 需要真实同事件证据，不能由 image64/speech64 混合自动恢复。

实现需要固定用户联合效用、完整生成状态、控制/预算、外生条件 law。当前新任务接入真实两模态状态和预算；自然语义配对、文本/视频生成器、无 target 的可部署价值估计、物理费用及跨分布质量仍需独立闭合。后续更改时间/费用合同须另行预先冻结，并保留原合同结果。

已通过的 HIA 16 事件整数风险核用于明确输入域中的执行与复核。原 H 逆、完整 decoder、梯度和动态策略尚未因此自动成为 HIA 原生实现。接合以真实输入/输出、数值域和费用合同为准。
