# 完整首层 Jacobian：冻结数组上的单次有界诊断

## 范围与基点

本目录只研究两个真实父 checkpoint 的连续实数 GELU 一阶近似。输入是 v3 原始两份 features、head bundle 与后来从同一基础快照提取的完整 scorer.1 weight/bias。先验证四份 NPZ 的 SHA、父 adapter、基础身份、源码、原准入 receipt、样本顺序和原范数分母；不加载模型或执行 encoder，不读取 protection/development 标签。

原件完整首层为768×768，旧 LoRA 只覆盖输出行0..3，rank=2。新文件前四行 weight/bias 必须与 v3 head bundle 逐字节相同。原实际98次 forward 与本次解析计算分别计数。

令 u 为已捕获的 scorer.1 输入，W₀、b₀ 为完整基础 tensor，A、B 为父 checkpoint 的旧四行 LoRA，B̃ 为 B 嵌入768行：

\[
a=W_0u+b_0+\widetilde B A u,\quad
z=w^T\operatorname{GELU}(a)+b_3,\quad
c=w\odot\operatorname{GELU}'(a).
\]

w 为基础 scorer.3 weight 加原父 B₃A₃ 的实数解释；不将 F32 合并舍入误认作精确等价。固定 w 与 bias，只改首层物理矩阵 D：

\[
Dz[u]=c^TDu=\langle c u^T,D\rangle_F,\qquad J_j=c_j u_j^T.
\]

代码用 F64 和标准库 erfc 计算完整768行 a 与导数，分别比较前四行基础预激活、前四行含旧 adapter 预激活、全部原 post-GELU features、全部原 price logits。固定绝对门1e-5、rtol=0；失败保留返回计数，停止该父子空间分析，不扩大门。通过也不证明实数后缀与 F32 全程序完全相同。

每父用32 construction×7=224与16 protection×7=112个观察。development 只经原输入合约的结构/身份核验，不进入 Jacobian、目标或求解。

## 三个空间

| 空间 | 正交物理坐标 | 与 rank-two 的关系 |
|---|---|---|
| 旧四行矩阵放松 | D∈R⁴ˣ⁷⁶⁸ | 任意四行矩阵放松，不保证新 adapter rank≤2 |
| 完整768行矩阵放松 | D∈R⁷⁶⁸ˣ⁷⁶⁸ | 信息性放松，未获扩展部署 profile |
| 固定原 B 可实现空间 | D₄=QX，B=QΣVᵀ | δA=VΣ⁻¹X，D₄=BδA；其余764行仍零 |

固定 B 的 Q 是 image 的正交基；度量是 ||BδA||F=||X||F，不是 ||δA||F。SVD 数值秩按冻结阈值报告，用 BδA 重构后核对物理效果与 QX 差；不声称已检查 F32 新 factors。

无约束矩阵解一般不能装进 rank-two LoRA。若同时改两个 factors，D=BδA+δBA+δBδA；只留前两项是参数化切空间，也不等价于任意矩阵放松。固定原 B 不支持完整768行。

## Hadamard Gram 与保护投影

对任一上述正交物理坐标，对应 c 投影为 ĉ。完整观察 Gram 保留所有交叉块：

\[
G_{ij}=(\widehat c_i^T\widehat c_j)(u_i^Tu_j),\quad
S=G_{TT}-G_{TP}G_{PP}^{\dagger}G_{PT}.
\]
\[
\alpha=S^{\dagger}r,\quad
\eta=G_{PP}^{\dagger}G_{PT}\alpha,\quad
X=\sum_{i\in T}\alpha_i\widehat c_i u_i^T-
\sum_{p\in P}\eta_p\widehat c_pu_p^T.
\]

这是保护零导数空间内的固定等式目标诊断。理想精确算术中，若 r∈range(S)，给最小物理范数解；不一致时给投影目标解。本实现截断小特征值，报告保留空间秩、条件数、全部特征值、Schur 消去尺度及原观察数组上的重构误差，不宣称精确秩或区间保证。

## 目标、半径与未闭合的门

目标沿用原实验固定构造：每样本仅把正确类 logit 提高至 max(原值,最大错误类+.01)，其他六类不变，r 为目标与实际原 logits 之差。此等式目标失败不等于所有 margin inequalities 不可行。单 pair 保护后球增益另作普通 F64 诊断，不称严格不可达。

只改首层 D，其余层及全部 bias 固定。原两项约束的合取为

\[
\rho=\min\{.005\sqrt{N_1},\;.0025\sqrt{N_1+N_3+N_{act}}\}.
\]

N 来自原父 norm_reference，不是四行局部范数或 factor 范数；不向上扩大半径。直接重构后计算 ||D||F、224等式误差、112保护导数误差及192对 construction margins。范数≤半径且原固定1e-5数值门全过，才报告线性化等式目标数值通过。

该字段不是非线性接受。原 action / protection / 实际 F32 suffix / 泛化 / profile 门仍未检查。完整端口超过旧 rows 清单和4096有效坐标门；未修改或绕过。

## Taylor 余项

精确 GELU 满足 g″(x)=(2−x²)φ(x)，全局 |g″|≤2/√(2π)<.8。固定 w，每个 option 实数余项：

\[
|R_j(D)|\le .4\sum_\ell|w_\ell|(D_\ell^Tu_j)^2
\le .4\|w\|_\infty\|D\|_F^2\|u_j\|_2^2.
\]

限制输出行时只取对应 w 和 D。报告候选点及整个原半径球的 construction/protection 最大上界；margin 余项取两 option 上界之和。公式是解析上界，但 F64 求值不是有向舍入的浮点包络；基点相对实际 F32 的偏差另行记录。

## 执行预算与平台选择

最多两个父×三个空间；每父只计算一次完整基点。最多返回672个解析 option 基点、六次保护 Gram 求解及六次物理重构检查，不是新的模型 forward。attempted / returned / validated 分开记录；数值子空间失败保留 unresolved。

CPU≤60秒，内部 wall≤120秒，AS≤2GiB，一核 affinity；BLAS 线程环境为1，并在 NumPy 导入后核对实际 OS thread 数。输出≤1MiB；不保存候选矩阵或输出原私有数组。terminal I/O 失败有一次有界 stderr fallback；硬 kill 仍须由外部进程状态核验。

原冻结草案引用 ROG 的 NumPy2.4.1，但尚未运行诊断。主协调器随后明确允许在正常云端资格未闭合时于 /tmp 进行这一次小规模纯数学分析。执行前用标准库 metadata 确认本地 NumPy2.3.5、Python3.12.16，并在首次数值计算前更新、冻结 protocol 的版本字段。计算公式、数据、阈值及半径不变。实际运行版本写入结果。

本地 fallback 的原因：正常 Colab/Kaggle 入口尚无已确认可立即使用的资格；qiqian 旧 request 为 reconciliation required/science UNKNOWN，禁止重放；其他最近资格观察涉及已有 runtime 必须显式绑定、busy 或 Kaggle401。那些观察不是所有云端永久不可用的结论。本任务没有新增 cloud launch，也不修改或抢占未知归属 runtime。

四份 NPZ 为7,291,129B；三份源码与私有 protocol 合计后的具体输入预算见 PREEXECUTION_CHECKS.json，最大单文件2,365,954B。文件大小合规不授予云准入。

仅使用已经提取的冻结数组；模型加载、Torch module forward、encoder forward、实际 F32 suffix forward、非线性候选评估应均为零。结果只报告线性化可达性和数值退化；无新部署 profile、模型编辑接受或生产修改。
