# 固定 B 的第一层非线性编辑：独立审查

日期：2026-12-31，America/New_York。审查范围是一个受限的第一层候选构造，不是完整模型训练。本分支没有修改 root 模块，没有把本方法加入当前六模块云 runner，没有导入 Torch 或运行真实 checkpoint。只执行一个人为设定的 768 维稀疏解析构造，并在保护门修复后原样重跑同一构造；环境恢复后仅核对文件身份和静态源码，没有重复科学计算。

## 1. 结论与三个版本的证据范围

**固定 B、沿共同方向做 GELU 标量求根，再对 A 做外积更新的构造成立。发现的“预激活容差不能直接推出同容差 PRICE logit 保护”问题已经修复，并由同一反例确认新门拒绝。** 父因子 dtype、返回 B 的复制及 root_method 标识问题也已由 root 修复，并完成静态复核。

| 版本 | 模块 SHA-256 | 本轮证据 |
|---|---|---|
| 初审 | `7d68dfd3c5e690571e177922625712104eafd534755625bbd293581981271ecd` | 一个解析构造；发现输出保护预算缺口 |
| 增加保护输出界 | `c0afe8eaea3210397492870a51bb04eae10760852949b9c900826acd49f2d0cc` | 同一构造原样重跑；新门拒绝 |
| 当前版本，6,942 B | `836f67c41a736d22f3e45e52e997f8d77ccd16a3d2312f371275a7eef0aaa329` | 静态确认父 A/B 必须 F32、Bcopy 返回、两种根来源明确区分；未另行数值重跑 |

修复前后数值重跑的保存 A 逐位相同，接受结果变化来自新增保护输出条件，不是换了样本、因子或阈值。当前版本仍要求真实 FP32/action/profile 验证；这些实模型条件没有由本审查关闭。

初审原 JSON 和固定源码已经从经校验的归档恢复。原同例回归 JSON 不在归档内，配套 `SAME_FIXTURE_RERUN_MESSAGE_SUMMARY.json` 只根据此前成功返回的工具结果重建摘要，明确不是 original JSON，不声称原始文件 hash。恢复后的初审 fixture hash 与回归消息中记录的 hash 已重新核对一致；该操作只是身份校验。

## 2. rank-two 可实现性与有效权重预算

记可编辑四行父 adapter 为 B A，其中 B 为 4×2，A 为 2×768；输入列为 u。冻结其他坐标与第二层输出行 w，只编辑 A。

代码先用 B 的截断 SVD，将 w 前四个系数投影到保留列空间并归一化为 v，再令 c=B⁺v。所选方向非零时，精确算术下有

\[
B c=v,\qquad \|v\|_2=1.
\]

用一行 z 更新

\[
A_{\rm new}=A_{\rm parent}+c z
\]

就得到

\[
E=B(A_{\rm new}-A_{\rm parent})=v z.
\]

该增量在精确算术下至多 rank one；完整新 adapter 始终是 B 乘一个 2×768 矩阵，至多 rank two。即使逐元素 F32 舍入使增量不再严格 rank one，固定 4×2 B 仍限制最终有效 adapter 的 rank≤2。因此这是 rank-two 可表示的一条受限路径，不是任意四行矩阵的自由编辑。

单位方向使 `||E||_F=||z||_2`，所以用有效权重预算 rho 约束 z 的线性插值是正确的。SVD 中 `right[:rank].T` 及除以保留奇异值的次序对应 B 的伪逆。浮点下 Bc 不必逐位等于 v；最终从原 B 与保存后的 A 重算 E、范数和原矩阵残差的检查必须保留。

## 3. 标量方程与受保护插值

每个训练选项的 a 是冻结四维父预激活，t=z u。要求的标量方程为

\[
f_a(t)=\sum_{r=1}^{4}w_r[G(a_r+v_r t)-G(a_r)]
=\Delta\ell,\qquad G(x)=x\Phi(x).
\]

设 K_u 是原保护输入矩阵，Q 是其数值左零空间的正交基。若 z K_u=0 且 `||z||≤rho`，则

\[
|z u|\le\rho\,\|Q^T u\|_2.
\]

代码用此逐点半径搜索 t，再用 protected_solve 寻找共同 z，并按原始 K/H 检查。半径只是必要的点态界：每点都找到根，仍不保证所有根可由同一个受保护、有限范数的 z 同时插值。选择每点最小绝对值的已发现根，也未必得到整体最小范数的可插值根组。

因此，一次标量搜索或线性插值失败不能升级成四行编辑、所有 rank-two 编辑或完整模型不可行的证明。

## 4. 保护输出预算的发现、修复与同例复核

若 E K_u 恰为零，四个可编辑预激活完全不变，逐元素 GELU 不变；其余坐标和第二层权重冻结，理想 PRICE logit 也不变。这个精确逻辑正确。

有限误差时，GELU 的导数为

\[
G'(x)=\Phi(x)+x\phi(x),\qquad
G''(x)=\phi(x)(2-x^2).
\]

全局 Lipschitz 常数可取

\[
L_G=\Phi(\sqrt2)+\sqrt2\phi(\sqrt2)
\approx1.128904145185155.
\]

对保护列 j，有

\[
|\Delta\ell_j|
\le L_G\sum_{r=1}^{4}|w_r|\,|(E K_u)_{rj}|.
\]

所以预激活最大漂移小于 1e-5，并不自动意味着最终 logit 也小于 1e-5。初审版只检查前者，没有保护样本预激活输入来直接复算非线性输出。

root 修复版用略保守的 1.13 替代 L_G，将逐列加权绝对漂移最大值作为数值理想输出界，并要求该界≤1e-5。修正不需要保护标签或新 encoder forward。代码正确限定这是 numerical ideal-model bound，不能把它当作整个 FP32 执行的严格区间证明；真实 F32/action 门仍须独立执行。

### 唯一解析构造

全部量均为人为设定：B 前两行是 2×2 单位阵，其余两行为零；父 A 全零；一个训练输入为 e₀；一个保护输入为 `e₀+float32(.3)e₁`；其余输入列为零。所有父预激活为零，w₀=15000，其余输出系数为零。请求唯一非零训练变化 `15000*GELU(.05)`，有效权重预算 .2。

独立核验从保存后的 A、原 B 和原始输入矩阵，用 `math.fsum` 重算 E、训练和保护变化，没有使用求解器的 Q、z 或 projected residual。参考 GELU 使用 `math.erf`，独立于模块的 SciPy ndtr。

| 独立核验量 | 实际返回值 |
|---|---:|
| E 的 rank | 1 |
| E 的 Frobenius 范数 | 0.17400509918078416 |
| 有效权重预算 | 0.2 |
| 保护预激活最大漂移 | 1.7384689243726825e-9 |
| 训练 logit 变化误差 | 6.033416866557673e-6 |
| 保护 logit 最大漂移 | 1.3038516950880814e-5 |
| 修复后保护 logit 上界 | 2.9467048268116965e-5 |
| 修复前接受 | true |
| 修复后接受 | false |
| 两次保存候选逐位相同 | true |

fixture canonical SHA-256 为 `630bc40f036c766671e5afedf591595a0c0c890c3fa5a09b35752cff345fd033`，重跑复用完全相同的输入。独立重算的保护输出界等于模块值，并覆盖实际理想 logit 变化。初审的两个非零保存因子值是 `0.05000000074505806` 与 `-0.1666666567325592`，B 未改变；这些都是人工解析构造的数据，不是真实模型参数。

首次构造 CPU .096120503 秒、wall .097064234 秒；同例复核 CPU .039311597 秒、wall .039347649 秒。两次均未导入 Torch。人工较大输出系数用于显式揭示放大关系，不能据此推断真实 checkpoint 的系数或真实候选已发生同样失败。真实冻结输出行若满足更紧的界，可按实际数值通过对应条件。

## 5. 当前版两个接口修复的静态确认

当前 6,942 B 版本在 F64 转换前显式拒绝 complex，并要求 `np.asarray(parent_a).dtype` 与 `np.asarray(parent_b).dtype` 都为 `np.float32`。返回 B 使用 `np.array(parent_b, dtype=np.float32, copy=True)`。这关闭了将 F64/list 父因子冒称为 F32 以及直接返回调用者可变 B 对象的具体接口缺口。目标变化仍可按理想算法需要使用高精度；真实特征的来源、dtype、行序和父版本仍由实际接入协议绑定。

求根结果现在区分 `GRID_RESIDUAL` 与 `SIGN_CHANGE_BRENTQ`，状态统一为 `APPROXIMATE_REAL_ROOT`；因此网格点残差满足容差时，不再假称一定执行过 brentq。小变化分支仍明确是 `ZERO_CHANGE`。这些是读取当前源码确认的修改，没有另行运行 dtype 或求根实验。

## 6. 零方向、非有限值与不完备性

B=0 时，固定 B 确实不能通过 A 改变有效权重。但 w 在 B 列空间的投影为零，不一般意味着 GELU 后不能改变输出。例如可达方向 `(1,1)` 与输出系数 `(1,-1)` 正交，在不同预激活 `(0,1)` 上，其方向导数却是 `G'(0)-G'(1)`，并不为零。局部梯度包含 `diag(G'(a))w`。现有 `NO_SELECTED_DIRECTION` 与 `selection_complete=false` 的措辞正确，不能改写为一般非线性无可行方向的证明。

65 点网格可能漏掉切触根、同一格子内成对出现的根或其他方向上的根。`NO_BRACKET_FOUND_NOT_INFEASIBLE` 与 `SOME_SCALAR_TARGETS_UNBRACKETED` 正确保留搜索不完备的范围。

输入有限性、求根网格中间值检查、保存后的 candidate/E/write error/保护输出界检查能够阻止相应非有限路径被标为 accepted。极端有限输入仍可能在 SVD、投影、半径或 F32 保存时溢出；调用者应保留失败终态，不把数值异常解释为数学不可行。实际接入协议还应固定非空样本数。本轮没有为这些边界新增测试或 benchmark。

## 7. F32 与真实 checkpoint 的作用域

当前 F64 GELU 是理想函数，a 是已舍入的冻结端口值，`a+E u` 是该端口的理想增量模型。它未复现原 F32 `base(u)+B(A(u))` 的全部舍入顺序，也未复现 PyTorch GELU/scorer.3/action 的实际路径。

extractor v3 捕获 **scorer.1.base 实际输出的前四行**，是后续重放需要的数值材料。未来应使用真实 base 输出，加上新保存因子的实际 F32 两层读出，复算选中坐标，再运行原非线性和完整 scorer/action suffix。将 base weight 切为四行再做小 GEMM，不保证与原完整 768 行 GEMM 逐位相同。是否已有该真实 forward 以独立执行回执为准，本审查没有执行或重跑它。

候选最终还须满足原 norm_report、保护 PRICE/action 漂移及行为门；不能将 `accepted_ideal_port_only` 升级为生产采用、独立效用或完整模型成功。该方法没有被加入当前六模块云实验，解析构造及同例回归也不是大模型训练结果。

## 8. 可公开证据材料

- `nonlinear_first_layer_review/NONLINEAR_FIRST_LAYER_REVIEW.json`：归档恢复的初审原件，包含完整人工 fixture、保存因子、原矩阵检查和成本。
- `nonlinear_first_layer_review/nonlinear_first_layer.reviewed.py`：归档恢复的初审固定源码。
- `nonlinear_first_layer_review/SAME_FIXTURE_RERUN_MESSAGE_SUMMARY.json`：明确标注 provenance 的消息衍生回归摘要，包含复核 source hash、相同 fixture 身份、新门拒绝及当前静态接口检查；不是遗失的原始回归 JSON。

本文件及上述解析材料不含账户、订单、私有主机路径、真实模型权重值或保护/开发标签。没有重打全任务私有 manifest，等待根流程统一完成。
