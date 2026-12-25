# 保存图像中的像素消去与可识别误差分解

## 0. 固定范围与未执行状态

本包是 SOURCE ONLY。对象仅为已完成纯内点实验的 7103/k2、8207/k3、9301/k2，原 512 个训练输入、原 96 维双 bias 顺序、r=1/16、η=5、ε=1/512。读取原始保存值的程序尚未执行；本包没有新分解数值、物理端点、AD、LP、exp/log、候选或验收结论。另一个最多 14 槽的后继试验不被本包改动或代为执行。旧三点的五门接受与固定 ε 像素违约均保留。

INPUT_PLAN.json 绑定原完整 endpoint manifest、source freeze、父结果、driver、搜索、输入顺序、三组 proposal/summary/trial/decision、48 个 NPZ 卷、三个 E96 reference NPZ、原目标数据及 E96 原结果。声明 pin 来自已读元数据；作者没有解码这些 NPZ 的数值。执行必须另外满足真实来源和运行时准入。

本包的精确等式针对保存机器字对应的有理数。它不声称保存 AD 值是离散整数 q+ 程序的导数，也不声称两点可识别参数 Hessian。

## 1. 原实现给出的固定条件

令 Q=2^52，D=Q^4=2^208。原叶顺序是 STOP10、T100、TI100、I10、IT100。每个节点计数非负、合计 Q；actor_1 的已用 T 动作计数为零，actor_2 的已用 I 动作计数为零。

|条件|原固定实现与门|本后处理重新检查|
|---|---|---|
|只变两个 bias|e96_bias_edit 的两个完整 copy、其余19角色与 STEP600 全字节门；e96_backtrack_prototype 对接原96字和21角色|消费原闭合 parent/driver、proposal；独立从最终 proposed 字减 original 字核96个 actual_steps，不再次形成候选|
|上游及可见叶语义相同|staged_metrics.paired 对 h、draft logits、feature_0/1、p0/pt/actor0/actor1 的 probability/counts/相应logits及四个 leaf 数组逐字比较|同名单原始 payload 比较；独立固定叶索引、token、route、MAC表|
|初始图像相同|paired 对 images[0] 原字节比较|重新比较；STOP/T 的保存 pixel score 也必须相同|
|I 与其全部 IT 使用同一图像|endpoint_row.leaf 的 same_returned_prefix_image；I/IT 共用 image_index=1+i；row_ops 的 T 更新保留 image|重新检查完整 leaf_image_index 和 I/IT 的保存 pixel score 同字|
|TI 图像独立保存|TI 的 image_index=11+10i+j；共111个图像槽|保留10个 I 和100个 TI，不把它们按理想批处理代数压成10个F64图像|
|真实评分定义|score_row: weight=1+3 target，64像素加权平方误差，target 为原 f32 精确升 f64；逐叶 score 有限且在[0,1]|原 f32 target 位值精确解码；保存图像/score 的有限性与[0,1]；不重新调用 NumPy scorer|
|联合律完整|endpoint_law→exact_law.history_law 的五路乘积；320个整数分子合计 D|从两端全部6类计数各重建320分子，并与各自保存4-limb分子全相等|

这不是仅凭“I/IT”字符串认定 payoff 相同。原图像复用门、当前叶映射和保存分值同字三者都参与。真实 producer/模型语义仍依赖已经闭合的原来源链；本后处理不伪装为重新运行 producer。

## 2. 像素路径质量的精确消去

省略输入 x 下标。记初始计数 p_i，actor0 的计数 a_{i,S},a_{i,T},a_{i,I}；T 后 token 计数 t_ij、actor1 计数 b_{ij,S},b_{ij,I}；I 后 actor2 的 c_{i,S},c_{i,T} 和 token 计数 u_ij。

两端 p,a,t,b 相同。c,u 可以变化。定义保持不变的图像质量

\[
w_i={p_i a_{i,I}\over Q^2},\qquad
v_{ij}={p_i a_{i,T}t_{ij}b_{ij,I}\over Q^4}. \tag{1}
\]

Istop 与全部 IT 叶的联合质量为

\[
{p_i a_{i,I}\over Q^4}
\left(c_{i,S}Q+c_{i,T}\sum_j u_{ij}\right)
={p_i a_{i,I}\over Q^2}=w_i, \tag{2}
\]

因为 \(\sum_j u_{ij}=Q\)、\(c_{i,S}+c_{i,T}=Q\)。这对零质量分支也成立，不需要除以任何分支质量。

令 \(\widehat e_{I,i}^{\,a}\)、\(\widehat e_{TI,ij}^{\,a}\) 是角色 a 的保存 F64 像素分值。STOP/T 的固定初始图像贡献在配对相减后为零；因此

\[
\Delta P^{q+}
=\sum_i w_i(\widehat e_{I,i}^{\,1}-\widehat e_{I,i}^{\,0})
+\sum_{ij}v_{ij}(\widehat e_{TI,ij}^{\,1}-\widehat e_{TI,ij}^{\,0}). \tag{3}
\]

程序独立比较完整320叶计算与(3)，要求整数残差精确为零。actor2/pit 的新 q+ 路径分流对这个像素期望的直接影响在(3)中精确消去；不能再把它单独归为三次像素失败的原因。

这不意味着候选联合律、输出总变差、quality、correctness、MAC或root CE不变。IT的最终 token 和额外 MAC 不同，quality 包含正确 token 指示，reward/CE 又依赖这些量，所以相关贡献不能采用(2)删去。TI和I的参数化图像也确实可以变化。

若将固定 q+ 权重替换为返回概率的精确归一化权重，所得差是固定系数映射差；它与 actor2/pit 的端点离散分流不同。本包不将该差置零，不新增 Pstar 分母大求和。

## 3. 输出空间中的精确线性项与非负平方项

对输入 x 的固定目标 t，定义实数/有理数函数

\[
\omega_j=1+3t_j,\quad \Omega=\sum_{j=1}^{64}\omega_j>0,\qquad
e(y)={\sum_j\omega_j(y_j-t_j)^2\over\Omega}. \tag{4}
\]

t 是保存 f32 的精确值；y 是保存 F64 的精确值。式(4)不是声称机器 scorer 完全没有舍入。

对每个 I/TI 图像槽 b，令 \(\delta y_b=y_{1b}-y_{0b}\)，定义

\[
L_b={2\sum_j\omega_j(y_{0b,j}-t_j)\delta y_{b,j}\over\Omega},
\qquad Q_b={\sum_j\omega_j\delta y_{b,j}^2\over\Omega}\ge0. \tag{5}
\]
\[
e(y_{1b})-e(y_{0b})=L_b+Q_b. \tag{6}
\]

证明只需逐坐标展开 \((a+d)^2-a^2=2ad+d^2\)，再以同一正分母求和。非负性使用 \(\omega_j\ge0\)。

以(1)的固定质量加权，得 \(L_x=\sum_b w_bL_b\)、\(Q_x=\sum_bw_bQ_b\ge0\)。直接定义并从保存值精确计算

\[
R_{{score},x}=\Delta P^{q+}_x-L_x-Q_x,\qquad
\Delta P^{q+}_x=L_x+Q_x+R_{{score},x}. \tag{7}
\]

R_score 包括 scorer 中 weight、减法、平方、乘法、归约、除法的全部机器舍入相对(4)的净差。它不包括已保存图像与某个“真实实数神经网络”的区别；后者已进入这些端点图像自身。无需新增模型、AD或重算 scorer。

## 4. 与原逐输入96维参考梯度和实际写入步对接

令 \(\widehat a_x\) 为 E96_REFERENCE_VALUES 的 gradients[x,2,:] 原96个 F64字（第三项为 pixel_error，非负号翻转）。令 s 为原最终 proposed_bias_hex 减 original_bias_hex 的精确差，而不是第一次 RN 的 rounded_bias_hex。必须和原 actual_steps 的96个有理数逐项相等，且 \(\|s\|_\infty\le 2^{-4-k}\)。

原 vertex_rows 给像素约束系数
\[
\widehat a^{(i)}={511\over512}\overline{\widehat a}+{1\over512}\widehat a_i. \tag{8}
\]
后处理独立计算每个 \(\widehat a_xs\)，再以同一权重求512个顶点，要求精确点积落在原 slot.hard_bounds[512+i] 的保存外包内。不存在新的LP、AD或word formation。

逐输入可观察恒等式为

\[
\Delta P_x^{q+}-\widehat a_xs
=\underbrace{(L_x-\widehat a_xs)}_{X_x}
+Q_x+R_{{score},x}. \tag{9}
\]

其中 X 不被擅自命名为 AD error 或 curvature。它可同时包含参数到图像有限位移对初始切线的偏离、参考 law/归一化映射、reference batched 与实际 rowwise 算子差异、以及保存 AD 相对所选连续参考导数的误差。

原两端像素与一个参考斜率不足分离这些原因。例如 \(0<\epsilon\le1/4\)，
\(f_A(t)=1/2-\epsilon t+2\epsilon t^2\) 与 \(f_B(t)=1/2+\epsilon t\)，t∈[0,1]。
它们同有端点 \(1/2,1/2+\epsilon\)。若提供同一参考斜率 \(-\epsilon\)，A的初始导数正确而有二阶项；B为仿射但参考导数差 \(2\epsilon\)。所有值均在[0,1]。这反例说明两端数据本身不能唯一归因；不是说读取完整模型后永远无法进一步证明。

特别地，Q 是关于保存输出 y 的平方项，不是参数 θ 的 Hessian项。参数曲率还包括 y'' 乘基线误差。把 Q 直接叫“参数二阶余项”会漏掉这一项。

## 5. 固定污染集合中必须使用同一个顶点

\[
W_\epsilon=\{(1-\epsilon)u+\epsilon q:q\in\Delta_{512}\},\quad
u_i=1/512,\quad\epsilon=1/512.
\]
任意分量 c 的顶点值是 \(c^{(i)}=(511/512)\bar c+c_i/512\)。线性性给出
\[
\Delta P^{(i)}-\widehat a^{(i)}s=X^{(i)}+Q^{(i)}+R_{\rm score}^{(i)},\quad Q^{(i)}\ge0. \tag{10}
\]

不能以 max(X)+max(Q)+max(R) 之和冒充某个实际顶点的等式，也不能从 max(ΔP) 减另一个顶点的 max(预测) 来声称同点残差。输出保留所有512个共同顶点及其ID。actual_delta 和 reference_prediction 均为二进制有理数，可精确聚合；非二进制 Ω 分母的各分量在完整单输入分解后才以160位向外投影。顶点包含不丢失，正/负证明用相应上下端。像素支持另保留精确 dyadic 最大值和原 attaining index。

在同一违约顶点，可量化“非负输出平方项”“评分舍入净差”和剩余 X 对观察差额的分量区间。只有已计算的区间支持对应符号时才给归因结论；任何未知桥常数保持 unknown。

## 6. 可执行的后继修正规则与仍缺少的证据

### 6.1 原方向或新方向的保守约束

若另有经过证明的连续图像映射 y(θ)，基线 Jacobian J，以及全段
\(\|y(\theta+s)-y(\theta)-Js\|\le E_y(s)\)，可将输出范数中的平方项直接纳入像素信赖域约束。等价的保守逐顶点形式为

\[
\widehat a^{(i)}s+
\delta_i\|s\|+
\tfrac12 L_i\|s\|^2+
B_i^{machine}(s)+B_i^{law}(s)\le0. \tag{11}
\]

δ 使用与步范数对偶的导数误差界；L覆盖整个使用的线段和舍入邻域；B覆盖实际减参考的有限差，而非仅单端偏差。已经用最终实际 s 点积时，不再重复扣除相同 \(\widehat a\cdot e_{\rm round}\)。

求解仍最大化原 uniform-root 目标，保留 quality/MAC/root 约束、r、η、ε及原∞盒。可以用已证二次上界形成保守子问题，或在同一原约束下寻找更深内点；未知 δ/L/B 不能写零。现有一次失败点只提供某些残差的观测值/必要下界，不能校准成全段上界。

### 6.2 固定两 bias 的解析曲率界（条件式）

固定 image_refiner.2 的 W，在理想实数计算中，方向为输出 bias d 与隐层 bias u：
\(h(\tau)=\tanh(a+\tau u)\)，\(y_j(\tau)=\sigma(\ell_j+\tau d_j+\sum_kW_{jk}h_k(\tau))\)。
令 \(D_j=|d_j|+\sum_k|W_{jk}||u_k|\)、\(H_j=2\sum_k|W_{jk}|u_k^2\)。全段有
\[
|y'_j|\le D_j/4,\qquad |y''_j|\le(D_j^2+H_j)/4,
\]
\[
|e''|\le{\sum_j\omega_j((5/8)D_j^2+(1/2)H_j)\over\Omega}. \tag{12}
\]
这是 \(e''=2\sum\omega_j((y'_j)^2+(y_j-t_j)y''_j)/\Omega\) 以及 |y−t|≤1 的上界；Taylor余项为(12)乘 τ²/2，不是总像素成本界。它尚未认证实际机器 nonlinear 函数与该连续模型的桥，也没有用两个端点识别 J。

现有 E96 NPZ 只保存10个 I 隐层值；实际 endpoint111图像中100个 TI 的 rowwise 隐层张量没有在本次选取数组中保存。不能把 batched I 的 hidden 自动移作所有 TI 的真实 rowwise Jacobian来源。若后继需更紧、可证明的解析一阶接口，必须显式取得/认证其所需 hidden/weight/anchor 或使用有证全域界，并单列必要新计算费用；本后处理不重构或虚称该证据已存在。

有限8步只提供有限尝试集合。即使某个连续邻域内存在足够小的可行步，也不保证原8槽有一槽落入它；且目前14个未运行槽的结果仍未知。新的实验、方向和半径检验不能追认为历史试验通过。模型、输入、信息结构、物理律、target、成本或外层epoch变化均使上述绑定必须重新建立。
