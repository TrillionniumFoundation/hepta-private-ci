# CD=0 数值门：事前推导、条件和失败含义

本文件在首次数值执行前编写。协议、seed、12个 case、原函数调用表和下列门不使用新的模型输出选择。它是受控机制检查；独立确认样本量为0。

## 1. 两种实数问题必须区分

主推导把十进制 Adam 系数看成理想实数，并利用 `0.1=1−0.9`、`0.001=1−0.999`。Python 源码分别保存这些常量的二进制近似，首步分母还执行一次浮点减法。因此，保存的浮点数当作精确实数时，首步系数实际为

\[
R_m=\frac{\mathrm{Float64}(0.1)}{\mathrm{Float64}(1-\mathrm{Float64}(0.9))},\qquad
R_v=\frac{\mathrm{Float64}(0.001)}{\mathrm{Float64}(1-\mathrm{Float64}(0.999))}.
\]

忽略本步算术舍入、但保留这些实际常量的冷 Adam 映射是

\[
F_c(g)=-\eta\frac{R_m c g}{\sqrt{R_v}\,|cg|+\epsilon}.
\]

这里 c 是**原 fit_step 实际计算的全参数 clip 比例**，通过 Python profile 的原函数返回帧只读取得。没有重新定义优化器，没有将外部计算的梯度交给源 fit_step。独立验证器用80位 Decimal 分别重建保存的每个 m/v/p 坐标，并核对原 norm/clip；读取原件的数学重算不计为新的物理 Adam。

## 2. 事前算术预算

取二进制64的 u=2⁻⁵³、γₙ=nu/(1−nu)。本 fixture 最多3个样本、8个 head 单元、3个类别、一条训练事件。固定比较预算采用：

| 用途 | 事前预算 |
| --- | --- |
| elementary composite 检查 | 64u 为基础单位；独立读档时结合参与该表达式的绝对乘积和及运算数扩大 |
| 全部零输入梯度 | G=γ₅₁₂(1+N)(1+κ)(1+maxᵢΣⱼ\|Whᵢⱼ\|)，κ=1/8，Wh仅state块 |
| 每坐标冷 Adam 重建 | P=γ₂₅₆(1+η+max\|p_before\|) |
| 三事件初始函数比较 | γ₄₀₉₆×(1+参数最大绝对值+输入/action绝对值总和)×(1+矩阵最大绝对列和)⁴ |

512按一次加权 coarsened loss、最多8项的 head/state 点积、门乘法与最多3项的 batch 合并预留；256按首步 norm/clip以外的 bias-corrected更新及所核单个方程预留；4096为固定三事件加共享 head 的保守比较预算。条件尺度使用源构造参数，不使用已观察的误差最大值。本轮没有根据已有 JE 或 widening 的误差分布收紧/放宽这些数。尤其三步GRU含门导数和多矩阵链，简单的 `(1+col)^4` **并不自动推出严谨的全局传播上界**；该项只作冻结的probe验收容差，必须与独立高精度归档方程核验并用。

**这些是预先声明的保守数值比较预算，不是对任意 BLAS、NumPy/libm、编译器或未来输入的普遍误差定理。** 标准 γₙ 模型要求有限的正常浮点运算；非线性函数还涉及环境实现。独立验证器对归档的源 operands/cache/result 做高精度复核，可以否定本次记录是否满足预算，不能由少量复核证明某平台的所有 elementary 调用均正确舍入。出现非有限值、异常形状、超预算或无法分离阳性/阴性时，本轮失败；不得把“库通常很准确”当作覆盖失败的理由。

源参数映射另以独立 gather/scatter 和文件哈希校验。初始前向的 all-embedded-input 实数等式来自推导；有限的probe仅检查实际实现。数值相等和 dtype/shape/C-order bytes 相同分别报告，不将 `array_equal` 标成逐位等价。

## 3. 为什么相消负控不能要求逐位零

固定 c，F_c 的实数导数绝对值满足

\[
|F'_c(g)|\le\eta R_m c/\epsilon.
\]

两个克隆具有相同的理想梯度，若各自的保存梯度与该值差不超过 G，且各自浮点 Adam 后态与上述映射差不超过 P，则

\[
|b_i^+-b_{i'}^+|\le 2\eta R_m c G/\epsilon+2P.
\]

η/ε约为300,000，因而把 batch 相消余量直接按 u 判断会误报；反过来只看参数不完全相等，也不能证明 release。独立验证器对 zero/null/balanced 的**理想目标梯度确实 clone 相等**再作检查，然后验证每个真实梯度和 Adam 坐标，最后应用这一传播界。CfC 两个 bias 分支各自校验。

fresh-zero state 由同样的门和 tanh 计算，各核对 bias 是至多1-Lipschitz，故用上述 bias 界再加固定 elementary 余量作为阴性状态门。不会把初始 Wh 中刻意加入的 D 自身计为学习产生的 recurrent 差异。

## 4. 阳性下界及与阴性余量分离

实数推导给每对梯度的异号余量 νᵢS，S=1/6；ν为GRU的σ(−1)、diag的1−αᵢ，或每个CfC branch的1/2。实际 `rho=1+max|U|` 的加法也会舍入。先把保存的rho与L=max|U|视为精确dyadic，用Fraction核ρ−L；再取保守余量 `r_*=(ρ−L)−γ₄(1+ρ+L)>0`，同时覆盖实际U+D加法的rounding和余量表示。考虑预先预算后，取

\[
g_*=(\nu_i-64u)r_*S-G,\quad t=cg_*,\quad
b_* =\eta\frac{R_m t}{\sqrt{R_v}t+\epsilon}-P.
\]

要求g_*、b_*严格为正，保存的两个梯度分别满足≥g_*、≤−g_*，保存的两个bias符号相反且差≥2b_*。随后对**更新后模型重新从零开始、再输入同一个零事件**检查状态差。不是继续沿用训练历史的 hidden。

三核的实数下界分别为2z tanh(b_*)、2(1−αᵢ)tanh(b_*)、2tanh(b_*)；CfC两个分支bias都更新，不能再次把后一式误乘1/2。实际门再扣固定 elementary 余量。还必须超过基于最坏预定 control 行范数、N=3、c≤1算出的阴性噪声上界，防止仅用“数值大于零”作阳性。

所有门是条件性的：高精度读档公式/源数组/真实调用绑定均需通过，worker 单方输出 passed 不足以闭合该机制。本轮冷 m/v=0、step=0；不能把符号证明扩展到温热动量或多步继续学习。worker中另存的 `ideal_real_formula_float64_bias_lower` 只是用binary64计算理想公式的对照值，并非Decimal证明或主验收下界。

## 5. 四臂为何都有实际更新成本

zero、active、null均使用label0，其初始损失为log3。null的D非零、CD=0且DJᵀ=0；无效性来自 cotangent 零空间，不是关闭学习。

balanced复制同一零输入3次，labels[0,0,2]。三样本第2类logit cotangent相加为0，因此理想recurrent梯度相消；平均by梯度仍为(−1/3,1/3,0)，损失仍为log3。四臂都必须调用一次未经修改的fit_step、增加一次原step、记录完整m/v。未知标签或零norm的无操作不是合格负控。

## 6. 物理调用与读取原件的数学核验

每核parent和wide各构造一次。parent以及4臂的前/后，共9个snapshot，各运行一次3事件forward；parent和4臂前态再各运行一次embedded-state predict。每臂一次显式BPTT存档，原fit_step内部再实际BPTT一次，最后一次fresh-zero observe。

三核总计6次constructor、51次forward、24次BPTT、12次fit/Adam、15次predict、12次observe、66次_head、117次_step、75次initial_state与24次coarsened loss。batch维展开后为78次head样本评估、129次step样本评估、36个BPTT样本。这些是实际工作量，不是独立科学样本。

profile只观测登记的原数值入口code对象，不修改方法或返回值。完整calls/exits/phase和batch记录归档；原fit内部梯度也只读存档并要求与先前显式梯度字节一致。NumPy内部操作、constructor内部matrix/bias助手和parameter_count getter不冒充额外forward/BPTT；它们的CPU由完整进程计时覆盖，本文不报告总FLOPs。

worker、launcher、reaped child和最终tar计时分层保留。provider排队/分配、传输、后续HTML渲染与本地只读验证独立披露。超时使用原hepta_ci_exec的POSIX进程组清理并reap直系child；不声称可清理逃逸session。本worker不创建子进程、外部session或网络请求。
