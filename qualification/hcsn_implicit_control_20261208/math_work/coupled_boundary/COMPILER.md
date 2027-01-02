# 同一 QVI 层的条件式内部权重编译

`compiler.py` 将已给定的完整 law、外部输入与目标 controls 写成内部
controller/coupling 权重。它改写 Call/risk feedback 与 boundary links，
没有只拟合 terminal readout。目标生成、线性编译和自主回放分开记录。

## 1. 24 个 compact 内部参数

严格两层、每层两细胞，每个 cell 只保存六个允许坐标：

| 接收细胞 | 六个参数 |
|---|---|
| 下层 0、1 | bias、两个 raw-input drive 系数、own C gain、own R gain、self-boundary link |
| 上层 2、3 | bias、own C gain、own R gain、self-boundary link、来自 lower 0/1 的 boundary links |

上层没有 raw-input 参数，没有跨细胞 C/R 或概率 law 入口。`Program`
只存 \(4\times6\) 紧凑坐标；展开时其余路径为精确零。

给定当前完整 law \(\rho_i\) 和目标 \(u^*\)，真实局部 QVI 价值与边界
已经确定。对每一行收集

\[
D_i\theta_i=t_i,\qquad
t_i=U_i\operatorname{atanh}(u_i^*/U_i).
\]

下层 design columns 为
\([1,x_1,x_2,\rho_iC_i(u_i^*),\rho_iR_i(u_i^*),b_i(u_i^*)]\)；
上层为
\([1,\rho_iC_i,\rho_iR_i,b_i,b_0,b_1]\)。这对未知的内部权重是线性的。

保持某些旧 context 的行为，只须把原程序在这些 input/law 上产生的
**完整 control vector** 作为 retention rows。每行满足目标后，全向量
满足联立方程；通过 contraction 域检查后，它就是唯一自主解。

## 2. 编译、收缩域与拒绝含义

从已有 \(\theta_{0,i}\) 出发，程序计算

\[
\Delta\theta_i=D_i^+(t_i-D_i\theta_{0,i}),
\qquad \theta_i=\theta_{0,i}+\Delta\theta_i.
\]

在相容的等式系统中，这是普通 Euclidean 参数距离的最小改动。四行
各解一次线性系统。源码检查每条原始 preactivation 等式的绝对残差，
然后验收给定正权重 \(v\) 下的每行预算

\[
|w_{C,i}|H_{C,i}+|w_{R,i}|H_{R,i}
+\sum_j|L_{ij}|B_jv_j/v_i\leq\kappa_*<1.
\]

还要通过执行 API 的完整 domain guard 与指定 edit-size budget。
本模块采用 `TightLayer` 的新旧解析导数界最小值，primal 方程保持不变。

这里是“先做最小等式改动，再验收”的条件式编译。若该最小等式候选
超出 gain 域，程序拒绝它；这不证明另一个更大、受约束的改动不存在。
它也没有将一个一般带不等式的最优投影问题伪称为已经全局求解。

## 3. 本轮真实来源与保持条件

为检验该数学接口，先从两个完整 input/law contexts 建立 retention
design，每行 rank 为二，六维参数空间仍有四维 nullspace。在该
nullspace 中构造一个已知 admissible 源程序，再由它给八个新的
contexts 产生目标 controls。于是存在保持两个旧 contexts 的可行改动。
这是显式的 **conditional source program**，不是从任务标签自动发现
控制目标。

联合十个 context 后，每行 design rank 为六。本次编译将全部 24 个
允许内部标量写入新程序：下层六个输入/bias、四个 C/R gains、两个
self links；上层两个 bias、四个 C/R gains、六个 boundary links。
程序保存为 `COMPILED_QVI_PROGRAM.npz`，可由同目录 fixture 和固定合同
加载复现。它是该研究合同的 compact controller artifact。

验证重新自主计算 C/R、内生 b 和联立控制，而不把 target controls
直接馈入前向。独立 oracle 使用数值 threshold root、单周期势函数与
真实 first-hit renewal。除两个保持 context、八个目标 context，还
使用十二个新随机输入与新完整 law。

| 结果 | 本次记录 |
|---|---:|
| 内部编译参数 | 24，全部改变 |
| 保持 / 新目标 / fresh contexts | 2 / 8 / 12 |
| 最大 preactivation residual | 9.85878e−14 |
| compact source 权重最大恢复误差 | 2.74029e−9 |
| 独立 control 回放最大误差 | 1.33893e−13 |
| 独立 boundary 回放最大误差 | 3.90799e−14 |
| 固定 norm weights | `[1,1,1.4,1.4]` |
| 最大 weighted row bound | .483101772，预算 .75 |

较小的 forward residual 不表示参数识别永远良态。四行 design 的
条件数约为 `683.5, 194.2, 1.2835e6, 1.2876e5`。尤其上层的近相关列
会放大 target 噪声；伪逆误差受 \(\|D_i^+\|\) 控制。本次目标来自
高精度模型求值，不能把这些精确回放结果扩展为对带噪任务监督的保证。

## 4. 反例和拒绝均保留

`COMPILER_RESULTS.json` 保存三类拒绝：

1. 用十二个旧 contexts 使每行 retention design 满 rank，再追加与它
   冲突的新目标，等式无法同时满足，编译器拒绝。
2. 当 edit-size budget 小于所得最小等式改动时拒绝。
3. 当等式候选的 own-value gain 超出 weighted contraction 域时拒绝。

第一种情形有明确线性代数原因：满列秩 retention rows 要求
\(D_{\mathrm{old}}\Delta\theta=0\)，从而 \(\Delta\theta=0\)。严格保留
所有旧行为与任意新编辑并不总能同时实现。

独立代码审查还实际重现了一个 generic projection 数值缺口：对有限
的 \(10^{200}\) bias edits，直接平方求 Euclidean norm 会溢出。现实现
使用稳定 hypot 累计，并对线性求解、residual 与最终 norm 做有限性检查。
`LARGE_EDIT_VERIFICATION.json` 记录正确的总 norm \(2\times10^{200}\)、
合法预算接收及不可表示总 norm 的拒绝。首次源码、结果及参数文件完整
保留于 `history/initial_compiler/`；修复后重新运行原协议，下面引用当前
记录。这项 arithmetic case 不属于物理 target-control 实验。

## 5. 完整成本口径

| 阶段 | 单次 CPU wall time |
|---|---:|
| 旧 retention targets 取得 | .02906 s |
| admissible conditional source 构造 | .00441 s |
| 八个新 target controls 取得 | .10821 s |
| 目标局部值与 design 构建 | .01915 s |
| 四次线性投影与 domain 检查 | .001054 s |
| 独立回放与参考前向 | .34162 s |
| 包含拒绝实例及较紧界实例的完整脚本 | .70729 s |

线性解只占整个工作的一部分。表中保留了 source/target 求价成本；这项
研究没有 BP 对照任务，也没有同质量训练加速结论。

## 6. 更紧全域界的具体效果

`TIGHT_BOUND.md` 新证出

\[
|R_c|\leq\min\left\{
\frac{\kappa r}{2q(1-\delta)^3},
\frac{2\kappa r}{q(1-\delta)^2}\right\}.
\]

本轮另外检查四个 \(\tau=.05\) 合同：旧 risk-control bounds 约为
`[37937,27438,42867,47160]`，新界约为
`[2259,2173,2130,3272]`。按新界声明的 own-risk gains 被旧充分域
拒绝，按新界的 contraction 为 `.4`，独立 primal 误差 `1.17212e−13`。
这证明充分域扩大且方程一致，不声称该 gain 增大会改善下游任务。

## 7. 与完整网络研究的边界

编译结果已经改变内部 C/R feedback 和跨层边界耦合，满足已给定
contexts 的请求与保持约束。它仍须从某处取得目标 controls 与完整
current law；该实验提供这些监督量而没有学习它们。当前层也没有推进
moving-boundary physical law，不能将 fresh input/law 的静态回放解释
为整段动态轨迹已经验证。

源码、协议、完整 results 和 compact program 均随目录保存；复现
入口是 `python qualify_compiler.py`。现有文件有防覆盖检查。
