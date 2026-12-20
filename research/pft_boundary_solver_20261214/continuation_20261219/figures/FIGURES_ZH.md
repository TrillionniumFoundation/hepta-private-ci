# 两张证据图的来源、读法与复现

本目录的绘图脚本只读取两个已经取得的 JSON 记录，并按明确写出的解析公式画参考曲线。不重新运行模型、优化器或非线性验证实验。真实缓存与有限多项式例子分成两张图；两张图均使用英文坐标和标注，输出 300 dpi PNG 与可编辑文字的矢量 SVG。

## 数据身份

| 输入记录 | SHA256 |
|---|---|
| CE_RAY_REAL_CACHE_RESULT.json | d9973491917be4c25519be0db87f7565db82ec373d47eaf7153183e5ee638a57 |
| FIELD_INVERSE_VALIDATION.json | 88c43722d577f8601a303f3629d65db7a6cb757491f802ea2b65c593af6c7ca6 |

脚本首先核对这两个完整 SHA，其他内容会被拒绝。每次导出还生成 FIGURE_MANIFEST.json，记录原输入路径、字节数、SHA、绘图源码 SHA、Python/NumPy/Matplotlib 版本、图中实际采用的数值以及导出文件 SHA。未来如果增加真实 refinement 结果，需要明确修改协议与图例；当前图没有使用尚未观测的 refinement 结果。

## 图一：真实缓存中的目标值与完整可写子空间 gap

文件：

- ce_cache_objective_and_writable_gap.png：4320 × 2280 像素。
- ce_cache_objective_and_writable_gap.svg：矢量版本。

四个点都来自真实 RESULT 的 arms 字段：

| 图例 | 来源 | 正则化目标 F(E) | 完整可写子空间 gap 数值上界 |
|---|---|---:|---:|
| Parent | N_rho1e-06_beta16 / alpha0 | 4.501970105934924 | 4.934048599155361e-3 |
| Fixed Newton | N_rho1e-06_beta16 / alpha1 | 4.497059408189180 | 2.277866881070143e-18 |
| Q raw | Q_parent_gradient / alpha1 | 4.497059787287108 | 3.881825019248807e-7 |
| Q ray | Q_parent_gradient / constrained | 4.497059673385595 | 2.711113228989735e-7 |

A 面板上方给绝对正则化目标；下方仅把三个更新点相对固定 Newton 点的目标差放大，以便看见约 1e-7 的差异。该参照是已指定的历史 Newton 候选，不是按本图重新筛选出的新候选。B 面板使用对数横轴，画完整可写子空间的矩阵曲率 gap。该空间是固定特征下的 128 × 846 个可写坐标，softmax 分母仍包含全部 50,304 类，不是整个语言模型参数空间。

Q raw 的方向由原父梯度经过固定 Q 线性求解得到；Q ray 只沿该方向再选择标量。图中独立标明：

- Q ray 的 alpha = 0.995208740234375。
- 一维 ray gap = 1.663400732090909e-14。
- 完整可写子空间 gap = 2.711113228989735e-7。

这两个 gap 量化不同问题。图中没有把一维射线收敛替换成完整子空间收敛，也没有依据少数记录补画未观测的 alpha 曲线。右侧采用零约束乘子的无约束可写子空间 bound；这些点已在原保持区间内，但记录本身没有把它包装为一项新求得的受约束最优解。

本图只画 ideal F64 更新，不画最终 F32 artifact 的 gap；两者在原 JSON 中是独立诊断。所有极小 gap 都是浮点诊断，没有严格包住舍入误差。特别是 2.28e-18 不意味着已经得到同样精度的完整模型前向保证。

图下注明的 51.18 秒 wall / 61.00 秒 CPU 是该次缓存程序的实际总时间，包含两方向、重复分区标量求解、面板与落盘读回。它不包含历史 Newton 方向训练和原始缓存采集；原分区执行仍是本地顺序 owner 模拟，因此本图不支持去中心化并行加速结论。校准数据已暴露，且此次缓存记录没有真实模型前向；本图不提供新留出集效果或部署结果。

## 图二：非线性边界、度量选择与局部收缩

文件：

- nonlinear_boundary_metric_and_contraction.png：5160 × 2400 像素。
- nonlinear_boundary_metric_and_contraction.svg：矢量版本。

三个面板都明确标为合成的有限多项式例子：

\[
f(a,b;x)=ax+b^2x^2.
\]

### A：同一观测纤维和 Q 度量选择

固定观测 x=1、y=1，解析同输出曲线为 a=1-b²。实心大标记和空心样例点取自 JSON 的 metric_selection 与 observation_fibers；黑色连续曲线只按上述解析公式绘制。

虚线是给定对角 Q 与记录中的最小能量对应的解析等能量椭圆：

\[
q_a a^2+q_b b^2=2E_{\min}.
\]

三种度量选择的最优参数不同：

| Q | 精确匹配的最小能量参数 | 最小能量 |
|---|---|---:|
| diag(1,1) | (1/2, ±1/√2) | 0.375 |
| diag(1,4) | (1,0) | 0.5 |
| diag(4,1) | (1/8, ±√(7/8)) | 0.46875 |

这说明观测约束与所选能量度量分别提供不同信息。Q 选择一个最小能量解，不会恢复一个由观测唯一决定的历史参数。b 与 −b 的对称性在整个多项式模型中存在，不能把这两个参数点当作唯一性结果。

### B：软罚项趋向硬终端约束

图中只有 JSON 已记录的 rho=2、4、16、64 四个罚系数点，连线是读图引导。三条有标记线分别为输出残差 r_rho、rho*r_rho 和终端伴随的 b 分量。解析关系为：

\[
r_\rho=-\frac1{2\rho},\qquad
\rho r_\rho=-\frac12,\qquad
p_{T,b}=-\sqrt{\frac{1-1/\rho}{2}}.
\]

硬约束极限的乘子与伴随为：

\[
\lambda=-\frac12,\qquad
p_T=\left(-\frac12,-\frac1{\sqrt2}\right).
\]

绿色水平点线标明已声明的硬极限 p_{T,b}；这是一条解析参考线，不是额外实验。残差趋零时，罚系数乘残差保持非零。不能把精确匹配时软平方误差的零梯度直接替代硬约束问题的乘子条件。

### C：已记录的局部收缩轨迹

三种情况来自 local_inverse_cases：

- exact_full_jacobian：9 个已记录状态，q 上界约 0.125。
- bounded_jacobian_error：8 个已记录状态，q 上界约 0.18855。
- true_linear_constraint_delta_a_zero：15 个已记录状态，q 上界 0.25。

带标记实线为 actual_parameter_error；同色虚线为 posterior_parameter_error_bound。图中没有延长到未运行的迭代，也没有用 q 的理论几何序列伪造实际轨迹。这里的已知参考参数为 (0,1/2)，单个观测 x=1，目标输出增量为 1/16；这一定义来自现有 verify_nonlinear_boundary.py。

本地逆结果只针对给定参考点、右逆截面和误差条件下的有限模型。轨迹接近 F64 精度尺度时仍是数值观测，不是严格舍入界。它不证明一般完整语言模型的权重识别，也不代表真实训练速度。

## 复现命令

在已安装 NumPy 与 Matplotlib 的 Python 环境中执行；不需要 Torch，也不调用远端：

~~~sh
python3 -B research/pft_boundary_solver_20261214/continuation_20261219/figures/make_figures.py \
  --cache /workspace/scratch/53fa14228509/audit/CE_RAY_REAL_CACHE_RESULT.json \
  --field /workspace/scratch/53fa14228509/audit/FIELD_INVERSE_VALIDATION.json \
  --out /workspace/scratch/53fa14228509/deliverables/pft_evidence_figures
~~~

目标图或 manifest 已存在时脚本拒绝覆盖；复现时使用一个空输出目录。图片是 Matplotlib 科学绘图产物，不使用图像生成模型。SVG 保留文字，PNG 供直接查看。新代码与本说明保存在现有 Git 项目，最终图片暂存 scratch/deliverables，由 root 统一归档到 Library。

