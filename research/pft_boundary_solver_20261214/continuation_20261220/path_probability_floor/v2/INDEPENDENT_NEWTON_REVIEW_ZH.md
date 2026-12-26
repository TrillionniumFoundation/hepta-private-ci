# V2 驻点精修的独立数学、源码和合成审阅

2026-12-20（America/New_York）。结论：下列指定源码完成了本次独立审查；已发现的两个数值拒绝/追踪缺口已修复。未发现需要阻塞这份候选源码冻结的剩余数学或实现问题。本文没有读取真实 case_01/02/03 数组、没有加载模型、没有执行真实科学 worker；不构成同一 case03 的独立模型确认，也不证明新真实运行一定成功。

## 1. 审查对象与方法

| 文件 | 最终被审源码 SHA256 |
|---|---|
| path_probability_floor.py | 72c4bb488b8c97ad37066ebcac65f7a9de2331fcd8f9712cca54f7663fc02ab5 |
| newton_cg_refinement.py | 4c87485836b7639d0b24a218e398afd980c055f6228021e2955931e4ae6fde5e |
| PROTOCOL_V2.json | a117872732af8975cc1a71b43238051bb1bc4c86ba2d24d0ea3c52224bb9fe7d |
| THEORY_V2_ZH.md | 547c7c0426acf10db99fb25ead83147a18645e5d4c6adc9fa79814b3e2e2a7e1 |
| test_newton_cg_refinement.py | 1df516f15f7d2229ff76bd641d745968cd02319a7eaabccdbcecad158ae2ab64 |
| 实现代理生成的 SYNTHETIC_REVIEW.json | cefb851ceaf5b6c86c721e48f294bd0c4a1244480264a00c97b6f016c764e7d8 |

先逐项对比冻结 V1（SHA256 22c3bd99789fe503bb687e6a42cecd43c1cb499cef6b2be5d0867bd527ceca57）与 V2，再读 helper、协议、数学说明和测试。随后运行独立的完整词表曲率 oracle、PCG 方向反例、极小概率和数值失败控制检查。没有改动实现代理的源码；所有修复由实现代理完成。

V1 的七个旧测试与五项既有独立检查仍为原来源；实现代理的报告记载 V1 控制 7 项及最终 V2 26 项通过。这里不把它们全部冒充审阅者亲自重复执行。审阅者实际执行的检查在 independent_newton_review.py 与 INDEPENDENT_NEWTON_REVIEW_RESULTS.json 中完整保存。

## 2. Hessian、归一化和目标一致

内目标仍为 f_mu(V)=||V||²/2+mu ell(A V)。若 p 为完整词表分母下的可写概率，B=A D，则

\[
g=V+\mu A^T(p-Y),\qquad
\mathcal H[D]=D+\mu A^T[p\odot B-p\odot\operatorname{rowsum}(p\odot B)].
\]

冻结组的概率没有被删除或重新分配。每行 diag(p)−p p^T 是完整 softmax 协方差的主子矩阵，精确实数算术下 PSD 且谱范数至多 1/2，故

\[
I\preceq\mathcal H\preceq[1+\tfrac12\mu\|A\|_2^2]I.
\]

Jacobi 对角为 1+mu(A⊙A)^T[p⊙(1−p)]。源码使用同一个 A、mu 与稳定 logits，按此公式直接作用，不构建密集 Hessian、不加 jitter、不重归一化 p。

它没有用 shift_gradient+onehot 重建 p。独立极小 target 检查得到 p≈9.024256939227059e−36，而从已经做过减 1 的梯度加回 1 会得到 0；当前实现保留了该概率。

以上强凸结论是实数定理。F64 中的 simplex 资格有明确舍入容差，不能将这一资格门或普通 eigvalsh 检查称为机器级强凸证明。非正/非有限曲率会拒绝精修方向；原最终门仍必须通过。

## 3. Gradient merit 的步长准入正确

令 m(V)=||g(V)||²/2。其方向导数是 <g,Hd>，不是原目标的 <g,d>。精确 Newton 方向使导数等于 −||g||²。近似方向若实际、未预条件残差 r=Hd+g 满足 ||r||≤eta||g||、eta<1，则

\[
\langle g,Hd\rangle\le-(1-\eta)\|g\|^2<0.
\]

源码同时检查实际欧氏残差与真实 slope<0；递推 PCG 残差只是停止提示。不存在未经该门的预条件梯度 fallback。

这是必要区别：取 H=102[[1,10],[10,101]]，最小特征值大于 1；取 M=diag(H)、g=(1,−1)，−M^-1 g 虽降低 f，却使 m 的方向导数为正。独立检查中，一步 PCG 的实际相对残差约 8.624、归一化 slope 约 +5.037，正确拒绝；两步解的相对残差约 4.94e−14、slope约−1，正确接受。

代码的范数比条件

\[
(\|g_{\rm trial}\|/\|g\|)^2
\le1+2c\alpha\,\langle g,Hd\rangle/\|g\|^2
\]

正是对 m 的 Armijo 条件除以 ||g||²/2。只接受通过该门的试点；未接受试点不覆盖当前点。函数值未下降并非自动拒绝，但这不更换原优化目标：H SPD 时，m 的驻点恰为原 f 的唯一极小点。有限预算下仍可停止而未达要求。

SciPy 的 ftol 与梯度停止为不同条件；函数变化停滞不保证梯度达到所需精度。官方说明见 [SciPy L-BFGS-B 文档](https://docs.scipy.org/doc/scipy-1.13.0/reference/optimize.minimize-lbfgsb.html)。V2 协议已明确：精修用 L2 相对阈值 1e−10 max(1,||V||)，它与 SciPy 的 infinity-norm 绝对 gtol 不同，只复用同一数值常量。原 L-BFGS 参数及外部最终门保持不变。

## 4. 实现审查中发现并修复的两项问题

初版 helper SHA256 为 b4b2ccfeffdf5151d13343881c4c5c31feda1e059fb18bcbded677425a1df6e3。

**内部概率失去数值资格时的异常类型。** 对纯合成 H=[[1]]、Z=zeros(1,4)、target=[0]、S=[0,1,2]、V=[[0,1e18,1e18]]，所有坐标有限，但 target-relative logsumexp 的普通 F64 消去使两个竞争者都计算成概率 1、总和 2。初版会由 Hessian 输入检查抛出未被精修捕获的 ValueError。最终版在生成 p 后拒绝失去 full-distribution 资格的结果，转为 FloatingPointError，并返回 numerical_refinement_rejection。它保留原 V 与已有诊断，没有归一化或裁剪 p，没有声称该点可接受。

**PCG 异常前的进度。** 初版 HVP 中断可能丢失此前 CG 迭代记录。最终版分别保存 attempted/completed iterations 与故障 phase，返回拒绝方向。独立故障检查在第二次 HVP 抛出数值异常，最终记录 attempted=2、completed=1、phase=CG_direction_HVP；没有把部分方向当成已获准方向。

最终独立复核确认这两项修复成立，完整输出保存在 JSON 中。它们没有修改 rho、外层概率或最优性阈值。

## 5. 原坐标验收和预算未被替换

V2 在原 L-BFGS 内解之后调用精修，然后走原 diagnose/ready/最终重建路径。源码对比及实现代理的 AST 检查均显示：prepare_problem、grouped_loss_gradient、full_loss_gradient、原数值秩规则、原默认控制值、ready、diagnose 及 accepted 表达式保持原值。

最终仍从原 H/Z/Q 重建 U、完整词表 loss 与梯度，再检查：

- L≤−log(.95)，无正的概率可行容差或 buffer；
- 原 P U、原能量与约化能量一致性、HU 与 AV 一致性；
- 原完整词表梯度投到完整 numerical-N 的驻点范数；
- 原 gap 上界及原有限负 gap 舍入额度、全部数值有限。

约化梯度、完整 numerical-N grouped 梯度及最终原坐标驻点分开记录。最终失败时 API 仍返回 None；retain_candidate 仅把有限终态候选放入审计字段，并保留 accepted=false，不形成安装许可。

这里的 N 仍是数值零空间。原坐标重算不自动把基于它的 F64 gap 升格为整个精确等式可行空间的机器证明。原 original_space_dual.py 的独立全空间诊断及其精度标签仍应保留。

预算是有限且显式的：最多 101 个内解；新增 Newton 每内解最多 8 步、PCG 每步最多 min(128,rk)、回溯最多 24 次。最多新增 HVP 104232、grouped 梯度 19493，含 V1 与每内解诊断后的 total grouped 上界为 423594。HVP 和概率/Jacobi 尝试均单列；新 grouped 调用作为总数子集，计数恒等式正确。内部零步预算仍计一次起始梯度诊断，独立检查确认未改变输入点。

## 6. 审阅者自己的数值结果与限制

独立 full-V oracle 使用非对角 Q、硬保护、两个可写 token 与冻结竞争者；显式构造密集协方差 Hessian，并分别用完整词表 softmax 计算梯度。

| 检查 | 实际观测 |
|---|---:|
| grouped 与原完整词表梯度最大绝对差 | 1.7763568394002505e−15 |
| helper p 与原完整词表 p 最大绝对差 | 1.1102230246251565e−16 |
| HVP 与密集 Hessian 作用最大绝对差 | 4.440892098500626e−16 |
| HVP 与完整词表梯度差分的相对误差 | 3.247132327309036e−11 |
| Jacobi 与密集 Hessian 对角最大绝对差 | 1.7763568394002505e−15 |
| 本合成点密集 Hessian 最小特征值 | 1.6754637230810396 |

运行前后两个核心源 SHA256 一致。真实数组/模型输入读取、模型 forward、Torch 导入均为零。上述结果支持指定有限实现及修复路径；它们不证明所有尺度都可表示、不保证预算内收敛、不保证安装后的 F32 路径概率、不证明速度或全模型去中心化训练收益。任何下一次 case03 都仍是保留 V1 失败的开发复核；不得变更门槛或作为新的独立模型确认样本。

## 7. 可复核交付

本审阅者脚本 independent_newton_review.py 的 SHA256 为 886db1a703b355c557774092c2291bd8b6dc3d07fa56f56eb8fc396cb8712012。脚本只接受被审源码目录，不接受真实输入数组路径；它自己构造全部合成输入，并在运行前后绑定两份算法源码。INDEPENDENT_NEWTON_REVIEW_RESULTS.json 是最终执行的完整 stdout JSON，未从摘要补写数值；INITIAL_INDEPENDENT_FINDINGS.json 保留修复前观察与最初正常曲率检查。

本文件不更新 Git ref，也不发起真实实验；根协调线程负责既有授权范围内的源发布与独立运行登记。
