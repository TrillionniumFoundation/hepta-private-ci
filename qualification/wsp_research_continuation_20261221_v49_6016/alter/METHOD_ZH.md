# ALTER 官方最小算子：一次执行与 Hepta 迁移边界

## 本次目标

固定作者仓库 `lzrbit/ALTER` 提交 `770e482888011db216801645a3971f4627831254` 的九个完整原文件，保留 MIT 声明。执行未改数值源码的 `examples/minimal_ridge.py` 一次。捕获器只设置标准脚本命名空间、捕获原 `SystemExit`，并序列化程序已经得到的输入、矩阵、标量与判断；不额外调用 solve、eigen、梯度或优化器。全部 stdout/stderr、原结果与失败都保存。冻结本方法时尚未执行。

该例是随机小矩阵代数资格：输入维24、输出维16、因子宽4，新任务40行、guard200行、种子0。它不加载 VLA 或 Hepta 权重，不运行机器人任务，不训练模型。原程序会计算解析梯度残差来检验最优性，梯度更新步数为0。不要把“没有优化器训练”误写成“没有计算过任何梯度表达式”。

本次采用现有本地 CPU；矩阵只有24维，无需 GPU。原先状态未知的云请求及 Pocket4 不参与。解释器全字节固定；NumPy/SciPy 版本和实际加载前版本检查固定，但不声称整个系统依赖闭包均已逐文件固定，也不声称有操作系统网络隔离。

## 数学内容

对已给定的低秩更新 D=BA，令 Cn、Cg 为对称半正定二阶矩，s≥0、μ>0。定义

J_s(X)=tr[(X−D) Cn (X−D)^T]+s tr[X Cg X^T]+μ||X||_F²。

由于 M=Cn+sCg+μI 正定，任意 X 的目标差为

J_s(X)−J_s(X_s)=tr[(X−X_s) M (X−X_s)^T]，

其中 X_s=D Cn M⁻¹。因此解在所有稠密矩阵中唯一，并可写成 B·(A Cn M⁻¹)，无须更新 B 或梯度迭代。矩阵数值秩不增加；若 Cn 退化，可以降秩，不能把固定因子宽度误写成总是保秩。

设 F(X)=tr[(X−D) Cn (X−D)^T]+μ||X||_F²，G(X)=tr[X Cg X^T]。比较 s1<s2 两个最优性不等式可得 G(X_s2)≤G(X_s1)、F(X_s2)≥F(X_s1)。在可微且 G 的导数非零处 dF/dG=−s。这里的 F 包含 μ 正则项，结论并不是裸新任务误差对 s 必然单调。

官方例检验独立稠密求解的一致性、解析梯度残差、20次随机扰动、41个强度的单调性、三处有限差分斜率、一条广义特征路径、O4 的投影残差以及 RegMean 特例。AlphaEdit 的输出会打印代理指标，但并没有独立证明该输出的下游任务质量。本次只复现这些作者原有检查。

## 为什么不能直接把该算子认作 NDU 优化

这些二阶矩目标是输出扰动代理；Continuation Q 的 argmax、First-Passage/Reset 的分支、双 law 的尾部损失和 NDU 全局可行条件都不由代理目标自动决定。在 Hepta 中，固定隐藏表示后，可以用这种小矩阵解生成候选，但仍需实际策略、价值与全局准入检查。

如果要求更新 X 在整个 guard 隐藏矩阵 H 上严格为零，而 H 已有满列秩，则 XH^T=0 蕴含 X=0。这是条件性线性代数结论；本次没有对 Hepta 的 H 测量秩。保留动作或价值通常比逐个 logit 完全不变宽松，因此项目中的 Bellman 安全动作集合及参数区间方法仍有独立价值。

本次直接编辑与基线的七行表比较的是已给随机因子 S 的新任务保真度和 guard 能量。它不是同预算编辑与 BP 的模型质量比较，也不改变此前 177 个真实图上的负结果。完整 VLA 论文复现和真实 Hepta 方法对照应另行绑定训练预算、输入划分及最终全局指标。

## 执行封套

父进程 CPU 8/10秒、AS3GiB；子进程 CPU7/8秒、AS2GiB、wall25秒、单核0、nice15、所有 BLAS 线程变量1。父封套35秒 alarm；每次只有一个 Popen，完成后核对全部原文件和协议。输出原件全部保留，失败不重试。CPython preexec 的继承硬上限已显式检查为 child≤parent。

## 来源

- 作者论文：[Learn, Then Edit: LLM-Agent Weight-Space Programming for Continual VLA Learning](https://arxiv.org/abs/2612.16706)。
- [固定版本官方最小例](https://github.com/lzrbit/ALTER/blob/770e482888011db216801645a3971f4627831254/examples/minimal_ridge.py)。
- [固定版本算子](https://github.com/lzrbit/ALTER/blob/770e482888011db216801645a3971f4627831254/wsp_cl/operators.py)。
- 全部九文件的来源、Git blob 与 SHA256 见 `UPSTREAM_SOURCE_MANIFEST.json`。
