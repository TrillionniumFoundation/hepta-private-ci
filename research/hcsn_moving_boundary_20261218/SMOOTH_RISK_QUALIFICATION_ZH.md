# C¹ 首达风险通道：实现与数值资格

## 本轮完成的对象

`SmoothRiskChannel` 对固定确定性连续折线边界构造

\[
P=(F-kG_q)/(1-k),\quad
k=A_T/B_q,
\quad A_t=\partial_x\Pr(\tau_x>t)|_{x=0+}.
\]

其精确模型的 C¹ 拼接、全局值域及单调性证明见
[MOVING_BOUNDARY_C1_CHANNEL_THEORY.md](MOVING_BOUNDARY_C1_CHANNEL_THEORY.md)。
本文件记录独立的数值实现和经验资格；理论与数值范围分别认定。

实现使用首区间的正入口密度 `partial_x K(0,y)`，之后传播正通量。首段时间积分
采用 t=u² 去除 t^(-1/2) 奇性，后续时间段采用 Gauss–Legendre 求积。定义

\[
C_q=\int_0^T e^{-qt}(A_t-A_T)dt,
\quad B_q=A_T+qC_q,
\quad 1-k=qC_q/B_q.
\]

它避免直接用 B_q-A_T 计算小的归一化间距，并与另一条正量积分公式
`B_q=exp(-qT)A_T+q int exp(-qt)A_t dt` 核对。

当前 P 的求值为 `F+A_T(F-G_q)/(q C_q)`，同时检查原始 `(F-kG_q)/(1-k)`。
由于仍从 F-G_q 求值，**当前通用接口只支持 q>0，不宣称 q=0 数值支持**。
默认要求 `1-k>=1e-6`，质量一致性门槛为 1e-8；条件不满足时明确拒绝，没有
给分母加 epsilon，也没有裁剪输出概率。空间节点限定 16–512，时间节点
8–128，路径 1–64 段；这些接口上限本身不是整个域的精度保证。

已停止 margin<=0 返回 1；对正 margin，采用已有连续监控首达 F/G 后端。
边界路径和时间网格在对象建立后保持固定；换一条路径应重新建立归一化。
这属于首达风险通道，不自动对应某个可行 debt-loss 合约或 equity Call。

## 冻结协议与原始结果

源码和协议在正式资格执行前分别发布于 `bdd5cc15eb9bdd8b8cac99cb08ac00e37a8c896a`
和 `ae075260237d38642f127cb9d6d174f2d5f83777`。执行依据
[smooth_risk_protocol.json](smooth_risk_protocol.json)，完整结果为
[results/smooth_risk_v1.json](results/smooth_risk_v1.json)。

- 五条新固定路径：level、ramp_up、ramp_down、hump、alternating；没有把它们重命名为旧分支的历史试验。
- 空间/时间节点组合分别为 192/32、384/64，cutoff=4，q=.7。
- 每次保留 11 个 margin 值和 5 个正 margin 接触值，两个分辨率全部保存。
- 五个独立 120 位仿射边界入口导数参照，包括大负漂移的正尾矩极小值。
- 额外检查三个正 q 对独立 flat q=0 解析极限的趋势；通用 q=0 接口仍拒绝。
- 源文件在运行开始与结束完全相同，JSON 记录的 SHA-256 与当前源文件一致。

本轮首次正式执行 exit=0，全部资格条件通过。执行时间记录为 3.790858981 秒；
它只是本次资格脚本的运行时长，不是训练速度优势或完整系统性能基准。

## 结果

| 检查 | 结果 |
|---|---:|
| 两网格成功的路径 | 5/5 |
| P 的最大网格变化 | 4.9719228734e-11 |
| 入口/归一化量最大网格变化 | 8.4170981296e-10 |
| 120 位仿射参考最大相对误差 | 1.7208456882e-14 |
| x=.00125 时二阶接触系数最大相对偏差 | 0.003648970854（0.3649%） |
| 六个单元测试 | 全部通过，6.083 秒 |

最小的高精度参照入口斜率约为 `2.7400249895e-90`，对应 a=-20、sigma=1、T=1。
该案例检验了入口尾矩的稳定计算，不能据此宣称所有极端参数都已资格通过。

对 flat boundary、drift=0、sigma=.3、T=1 的独立零贴现极限，三个正 q 的最大误差为：

| q | 对 q=0 解析极限的最大差 |
|---:|---:|
| .001 | 2.5110395422e-5 |
| .0001 | 2.5112988421e-6 |
| .00001 | 2.5114542646e-7 |

这里比较的是三个固定 margin（.1、.3、.6）。观察到随 q 缩小的趋势，
没有将它写成整个参数域的统一误差界。

## 二阶接触参照为什么成立

先固定初始归一化 k，并让起始日历时间 s 变化。对第一段内的 backward operator
`L=partial_s+a(s)partial_x+(sigma²/2)partial_xx`，有 LF=0、LG=qG。
边界 F(s,0)=G(s,0)=1 不随 s 改变。在初始 s=0，P_x(0+)=0，因而

\[
\frac{\sigma^2}{2}P_{xx}(0+)=-\frac{qk}{1-k},
\qquad
\frac{1-P(x)}{x^2}\longrightarrow
\frac{qk}{\sigma^2(1-k)}=\frac{A_T}{\sigma^2C_q}.
\]

资格实验保留 x=.02、.01、.005、.0025、.00125 的比值及解析预测，
不是仅检查人为写入的停止分支返回值。

另外，固定时间节点直接积分 L_q(x) 在 x 很小时会遇到 t≈x²/sigma² 的边界层。
当前没有用未经自适应或解析首段处理的 L_q 求积来宣布接触阶正确。将来消除 q 的
数值奇性时必须连同这项近边界时间分辨率一起验证。

## 可复现调用与限制

```python
from smooth_risk import SmoothRiskChannel

model = SmoothRiskChannel(
    [0, .25, .6, 1.1, 1.6],
    [0, .04, .075, .025, -.02],
    .03, .28, discount=.7, nodes=384, time_nodes=64,
)
result = model.evaluate(.2)
# result.value: 0.7477101152910645
```

运行新的完整资格应采用新的输出路径以保留已有记录：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python qualify_smooth_risk.py --output results/smooth_risk_new.json
```

代码接受数值质量范围内的未裁剪结果，保留范围残差、代数残差、入口质量跳变
与已有首达截断诊断。有限上界截断和浮点求积不自动继承精确半轴模型的 TP2 保证。
两网格一致、概率质量接近闭合和有限样本单调检查都不能替代全域数值误差定理。

本轮尚未增加 Torch 对 k 的完整反向、HIA 原生执行、reset 数值求解、随机内生边界，
也没有在真实多模态任务上训练这一新增 P 通道。
