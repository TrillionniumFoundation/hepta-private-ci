# 固定绝对 reset 的真实 QVI 群体动力学实现

本目录将 [连续群体模型](../theory_dynamic_v1/QVI_MEANFIELD_RESET_ZH.md) 的历史方程变成可执行的数值参考。它保留固定的 \(\mu,\sigma,H\)，活动轨迹为 Brownian 扩散，事件后等待固定实数 \(r\)，再从同一个绝对位置 \(H\) 释放。

## 实际计算链

\[
\dot c_i=L_i\tanh[\beta_i-w_{C,i}\mathsf C_i+w_{P,i}\mathsf P_i+
\sum_jW_{ij}b_j+u_i(t)],\qquad b_i=\mathcal B_i(c_i).
\]

\(c\) 是由连续、分段线性速度精确积分得到的控制状态；边界在每一个历史求积点重新通过同一个 stationary QVI 方程求根。源坐标是 \(H-b(t)+\mu\tau\)：没有将 reset 改成固定 margin，也没有加入 \(b(s+r)\) 的导数。

Call/Risk 读出对活动概率律求期望。程序保存完整 \(J\) 和 \(c\) 历史，使用自由 Gaussian、吸收源和固定绝对 reset 源的弱形式重建三个通道：活动质量、Call 和 Risk。Risk 对 Gaussian 均值的导数保留 \(\phi(m/v)/v\) 这一边界项。

[`meanfield.py`](meanfield.py) 使用 \(\text{age}=u^2\) 变换处理历史近对角核、固定 Gauss 求积和逐节点隐式求解。确定性延迟按真实时间截断，不取整成队列格数。每个节点显式验证残差、有限性、事件强度及速度域；没有对质量、事件强度或边界作 clipping 或归一化。

## 梯度

各个历史积分对全部 nodal \(J\)、\(\dot c\) 的 Jacobian 由解析公式计算。每个节点求解完成后，以该节点的隐函数线性系统传播 \(\beta,w_C,w_P,W\) 对前面全部历史的影响；初始控制速度的参数导数也计入。

这给出实际有限 collocation 方程的一阶参数 Jacobian，可用来组合任务损失梯度。QVI 根由浮点计算，解析斜率对应理想根函数在计算点的求值，而非每条浮点指令的导数。它也不是单条 Brownian 样本路径的普通导数，且不自动提供数值梯度到连续梯度的误差界。跨 cell 仍只传递 \(b_j\)，各 cell 的概率律和历史读出保持局部；不能沿用另一离散概率模型的两步因果延迟结论。

## 正间距与数值域

实现要求

\[
H_i-\mathcal B_i(c_{i,0}+L_iT)>0.
\]

这是整个候选速度盒的充分条件，独立于一次实际轨迹。它使边界留在正 reset-gap 分支，排除了释放时立即重新触发的原子事件源。两 regime 的一般 extension 仍需单独处理；不能只因 \(\mathcal B\) 本身为 C¹ 就声称所有事件统计跨接缝都光滑。

QVI 标量方程使用向量化单调括区间求根，其一阶斜率为解析值；普通 binary64 的所有舍入误差并没有在此模块封闭。Gaussian 尾部公式和求积误差也仍是数值工程任务。当前求解器是明确的研究参考，不代表 HIA、GPU 或产品 worker 已获得该能力。

## 验证层次

[`develop.py`](develop.py) 的首次开发检查在执行前保存源码与测试参数，含：

- QVI 边界及斜率与既有独立标量实现的比较；
- Gaussian 三通道及均值导数与独立积分的比较；
- 固定边界事件强度与精确有限 renewal 和的比较；
- 两 cell 非零耦合模型的全历史参数方向导数与中心有限差分。

固定边界的独立强度公式为

\[
J(t)=\sum_{k=0}^{\lfloor t/r\rfloor}
f\bigl(t-kr,\,Y_0-b+k(H-b)\bigr),
\]
\[
f(t,x)=\frac{x}{\sigma\sqrt{2\pi t^3}}
\exp\![-(x+\mu t)^2/(2\sigma^2t)],\qquad t>0.
\]

它来自固定漂移首达时间在间距参数上的卷积闭包。\(\mu>0\) 时首达分布可以有缺失质量，公式仍保留逃逸的 active 质量，不强行假设最终每条轨迹均发放。

新的 [`QUALIFICATION_PROTOCOL.json`](QUALIFICATION_PROTOCOL.json) 另行固定两组尚未执行的参数、16/32/64 网格、12/20 阶求积比较和梯度门。[`run_qualification.py`](run_qualification.py) 只在源码与已发布提交身份清单逐字节一致时执行，保存全部网格、两侧差分及失败结果。

首次 N=8 开发检查只说明实现与有限差分相容。后续网格差值下降是数值收敛证据，仍不等于证明了连续误差阶、全模态训练优势或全局控制最优性。
